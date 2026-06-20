import uuid
import statistics
from datetime import datetime, date, time, timedelta, timezone
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy import select, and_, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.database import NrwDaily, Reading, Meter, Alert
from backend.services.ingestion import LPS_TO_M3H

class MnfAnalyticsService:
    """
    Service to compute nightly Minimum Night Flow (MNF) values,
    maintain a rolling median baseline, and check for sustained anomalies.
    """
    
    @classmethod
    async def compute_nightly_mnf(
        cls,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        dma_zone_id: uuid.UUID,
        target_date: date,
        start_hour: int = 2,
        end_hour: int = 4
    ) -> Tuple[Optional[float], Optional[float], str]:
        """
        Calculates the Minimum Night Flow (MNF) value for a zone on a target date.
        
        The MNF is the lowest total inflow rate (m3/h) observed during the low-consumption
        window (typically 02:00 to 04:00 AM) of that night.
        """
        # Low-consumption window for target night (target_date + 1 day, e.g. night between target_date and next day)
        # We look at the early morning hours of target_date (e.g. target_date 02:00 to 04:00)
        start_dt = datetime.combine(target_date, time(hour=start_hour)).replace(tzinfo=timezone.utc)
        end_dt = datetime.combine(target_date, time(hour=end_hour)).replace(tzinfo=timezone.utc)
        
        # 1. Fetch bulk meters for this zone
        bulk_query = select(Meter.id).where(
            Meter.tenant_id == tenant_id,
            Meter.dma_zone_id == dma_zone_id,
            Meter.meter_type == "bulk"
        )
        result = await db.execute(bulk_query)
        bulk_meter_ids = result.scalars().all()
        
        if not bulk_meter_ids:
            return None, None, "baseline_establishing"
            
        # 2. Query to sum flow rates across all bulk meters at each timestamp in the window
        # We look for the minimum of these sums
        flow_sum_query = (
            select(Reading.reading_time, func.sum(Reading.value).label("total_flow"))
            .where(
                Reading.tenant_id == tenant_id,
                Reading.source_id.in_(bulk_meter_ids),
                Reading.source_type == "meter",
                Reading.reading_time >= start_dt,
                Reading.reading_time <= end_dt,
                Reading.quality_flag != "rejected"
            )
            .group_by(Reading.reading_time)
            .order_by("total_flow")
            .limit(1)
        )
        res = await db.execute(flow_sum_query)
        row = res.first()
        
        if not row:
            return None, None, "baseline_establishing"
            
        current_mnf = float(row.total_flow)
        
        # 3. Retrieve historical MNF values for the zone to compute the rolling baseline
        # We need the previous 28 days of MNF values
        history_query = (
            select(NrwDaily.mnf_value)
            .where(
                NrwDaily.dma_zone_id == dma_zone_id,
                NrwDaily.calc_date < target_date,
                NrwDaily.mnf_value.isnot(None)
            )
            .order_by(NrwDaily.calc_date.desc())
            .limit(28)
        )
        res = await db.execute(history_query)
        historical_mnfs = [float(v) for v in res.scalars().all()]
        
        # Determine baseline and confidence status based on available history
        # SRS requirements:
        # - < 7 days: baseline is establishing (reduced confidence, provisional baseline = None or median of available)
        # - >= 7 and < 28 days: provisional baseline using available data, confidence = partial
        # - >= 28 days: full baseline, confidence = full
        num_days = len(historical_mnfs)
        
        if num_days < 7:
            baseline = None
            confidence = "baseline_establishing"
        elif num_days < 28:
            baseline = statistics.median(historical_mnfs)
            confidence = "partial"
        else:
            baseline = statistics.median(historical_mnfs)
            confidence = "full"
            
        return current_mnf, baseline, confidence

    @classmethod
    async def is_sustained_anomaly(
        cls,
        db: AsyncSession,
        dma_zone_id: uuid.UUID,
        target_date: date,
        current_mnf: float,
        baseline: float,
        threshold_pct: float = 0.20
    ) -> bool:
        """
        Checks if the MNF exceeds the baseline by >20% sustained over 3+ consecutive nights
        (including the current night).
        """
        # If current night doesn't exceed the threshold, it is not a sustained anomaly
        if current_mnf <= baseline * (1.0 + threshold_pct):
            return False
            
        # Retrieve the previous 2 days of NRW daily computed records
        prev_date_1 = target_date - timedelta(days=1)
        prev_date_2 = target_date - timedelta(days=2)
        
        history_query = select(NrwDaily).where(
            NrwDaily.dma_zone_id == dma_zone_id,
            NrwDaily.calc_date.in_([prev_date_1, prev_date_2])
        )
        res = await db.execute(history_query)
        records = res.scalars().all()
        
        # We need both previous records to verify a 3-night sustained deviation
        if len(records) < 2:
            return False
            
        for rec in records:
            if rec.mnf_value is None or rec.mnf_baseline is None:
                return False
            deviation = (rec.mnf_value - rec.mnf_baseline) / rec.mnf_baseline
            if deviation <= threshold_pct:
                # If any of the previous 2 nights was not anomalous, it is not sustained
                return False
                
        return True
