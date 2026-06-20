import asyncio
import uuid
from datetime import datetime, date, timezone
from typing import Optional
from celery.utils.log import get_task_logger

from backend.workers.celery_app import celery_app
from backend.models.session import AsyncSessionLocal
from backend.models.database import NrwDaily, Alert, DMAZone, Meter, Sensor
from backend.analytics.nrw import NrwAnalyticsService
from backend.analytics.mnf import MnfAnalyticsService
from ml.leak_scoring.composite_score import CompositeLeakScorer

logger = get_task_logger(__name__)

def run_async(coro):
    """
    Helper to run asynchronous coroutines from synchronous Celery tasks.
    """
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


@celery_app.task(name="backend.workers.tasks.recompute_zone_analytics")
def recompute_zone_analytics(tenant_id_str: str, dma_zone_id_str: str, target_date_str: str) -> str:
    """
    Celery task that performs daily water balance and MNF calculations,
    scores leak probability, updates the daily metrics, and triggers alerts.
    """
    return run_async(
        async_recompute_zone_analytics(tenant_id_str, dma_zone_id_str, target_date_str)
    )


async def async_recompute_zone_analytics(tenant_id_str: str, dma_zone_id_str: str, target_date_str: str) -> str:
    tenant_id = uuid.UUID(tenant_id_str)
    dma_zone_id = uuid.UUID(dma_zone_id_str)
    target_date = date.fromisoformat(target_date_str)
    
    async with AsyncSessionLocal() as db:
        try:
            # 1. Compute Daily NRW Balance
            logger.info(f"Computing daily NRW for zone {dma_zone_id} on {target_date}...")
            nrw_entry = await NrwAnalyticsService.compute_daily_nrw(
                db=db, tenant_id=tenant_id, dma_zone_id=dma_zone_id, target_date=target_date
            )
            
            if not nrw_entry:
                logger.warning(f"No bulk flow data available to compute NRW for zone {dma_zone_id} on {target_date}")
                await db.close()
                return "skipped: no flow data"
                
            # 2. Compute Nightly MNF and trailing median baseline
            logger.info(f"Computing MNF for zone {dma_zone_id} on {target_date}...")
            mnf_val, mnf_baseline, mnf_confidence = await MnfAnalyticsService.compute_nightly_mnf(
                db=db, tenant_id=tenant_id, dma_zone_id=dma_zone_id, target_date=target_date
            )
            
            nrw_entry.mnf_value = mnf_val
            nrw_entry.mnf_baseline = mnf_baseline
            
            # 3. Calculate dynamic inputs for ML Leak Probability Score
            # Evaluate MNF deviation
            mnf_deviation = 0.0
            if mnf_val is not None and mnf_baseline is not None and mnf_baseline > 0:
                mnf_deviation = (mnf_val - mnf_baseline) / mnf_baseline
                
            # Fetch last acoustic sensor reading confidence in the zone
            # (In production, this would query classified signals from the database)
            sensor_confidence = None
            
            # Fetch pressure anomaly score (mocked as 0.0 unless there is a sustained deviation)
            pressure_anomaly_score = 0.0
            is_anomaly = await MnfAnalyticsService.is_sustained_anomaly(
                db=db, dma_zone_id=dma_zone_id, target_date=target_date, 
                current_mnf=mnf_val or 0.0, baseline=mnf_baseline or 1.0
            )
            if is_anomaly:
                pressure_anomaly_score = 0.8  # elevated anomaly score due to sustained flow rise
                
            # 4. Compute composite Leak Probability Score
            scorer = CompositeLeakScorer()
            leak_score, final_confidence = scorer.compute_score(
                mnf_deviation_pct=mnf_deviation if mnf_val else None,
                pressure_anomaly_score=pressure_anomaly_score,
                billing_variance_pct=float(nrw_entry.nrw_percent) / 100.0 if nrw_entry.nrw_percent else None,
                sensor_confidence=sensor_confidence,
                is_baseline_establishing=(mnf_confidence == "baseline_establishing")
            )
            
            nrw_entry.leak_probability = leak_score
            nrw_entry.confidence = final_confidence
            
            # Commit calculations to database
            await db.commit()
            logger.info(f"Updated zone metrics: Score = {leak_score}%, Confidence = {final_confidence}")
            
            # 5. Evaluate and Trigger Alert Engine (FR-030, FR-034)
            alert_threshold = 70.0
            if leak_score >= alert_threshold:
                # Check for active alerts (unresolved/non-dismissed) for this zone to prevent duplicates
                from sqlalchemy import or_
                active_alert_query = (
                    select(Alert)
                    .where(
                        Alert.dma_zone_id == dma_zone_id,
                        Alert.status.in_(["open", "acknowledged", "snoozed"])
                    )
                    .order_by(Alert.triggered_at.desc())
                    .limit(1)
                )
                res = await db.execute(active_alert_query)
                active_alert = res.scalars().first()
                
                # Duplicate suppression: check cool-down window (default 6 hours)
                cool_down_limit = datetime.now(timezone.utc) - timedelta(hours=6)
                
                if active_alert:
                    # Update existing alert score/timestamp to prevent alert fatigue
                    active_alert.score_at_trigger = leak_score
                    logger.info(f"Duplicate alert suppressed for zone {dma_zone_id}. Updated existing alert ID {active_alert.id}")
                else:
                    # Create new alert
                    severity = "low"
                    if leak_score >= 90:
                        severity = "critical"
                    elif leak_score >= 80:
                        severity = "high"
                    elif leak_score >= 70:
                        severity = "medium"
                        
                    new_alert = Alert(
                        tenant_id=tenant_id,
                        dma_zone_id=dma_zone_id,
                        severity=severity,
                        status="open",
                        score_at_trigger=leak_score,
                        triggered_at=datetime.now(timezone.utc)
                    )
                    db.add(new_alert)
                    await db.flush() # populated ID
                    logger.info(f"Generated new {severity.upper()} alert (ID: {new_alert.id}) for zone {dma_zone_id}")
                    
                    # Schedule escalation task for CRITICAL alerts (FR-033)
                    if severity == "critical":
                        auto_escalate_critical_alert.apply_async(
                            args=[str(new_alert.id)],
                            countdown=7200  # 2 hours timeout
                        )
                        
                await db.commit()
                
            return f"success: leak_score={leak_score}%"
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to run daily analytics for zone {dma_zone_id}: {str(e)}")
            raise e
        finally:
            await db.close()


@celery_app.task(name="backend.workers.tasks.auto_escalate_critical_alert")
def auto_escalate_critical_alert(alert_id_str: str) -> str:
    """
    Celery task to auto-escalate a critical alert if it remains unacknowledged
    after the timeout window (2 hours) (FR-033).
    """
    return run_async(async_auto_escalate_critical_alert(alert_id_str))


async def async_auto_escalate_critical_alert(alert_id_str: str) -> str:
    alert_id = uuid.UUID(alert_id_str)
    async with AsyncSessionLocal() as db:
        try:
            query = select(Alert).where(Alert.id == alert_id)
            res = await db.execute(query)
            alert = res.scalars().first()
            
            if not alert:
                return "skipped: alert not found"
                
            if alert.status == "open":
                # Escalate unacknowledged alert
                alert.reason = (alert.reason or "") + f"\n[Escalated at {datetime.now(timezone.utc)}: Unacknowledged after 2 hours]"
                # Here we would send notification to primary/secondary roles
                logger.info(f"CRITICAL Alert {alert.id} auto-escalated successfully due to timeout.")
                await db.commit()
                return "escalated"
                
            return "skipped: alert already acknowledged or resolved"
        except Exception as e:
            await db.rollback()
            logger.error(f"Auto-escalation failed for alert {alert_id}: {str(e)}")
            raise e
        finally:
            await db.close()
