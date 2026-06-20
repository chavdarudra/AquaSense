import uuid
from datetime import datetime, date, timedelta, timezone
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from backend.models.session import get_db_session
from backend.models.database import NrwDaily, Alert, WorkOrder, DMAZone
from backend.auth.dependencies import get_current_user, UserContext

router = APIRouter(prefix="/dashboard", tags=["Operations Dashboard"])

class DashboardSummaryResponse(Dict):
    """
    Dummy container class for schema documentation.
    """
    pass

@router.get("/summary")
async def get_dashboard_summary(
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> Dict[str, Any]:
    """
    Get aggregated platform statistics for the active tenant GIS operations dashboard.
    """
    # 1. Total active DMA zones count
    zone_count_query = select(func.count(DMAZone.id)).where(DMAZone.status == "active")
    res = await db.execute(zone_count_query)
    total_dma_zones = res.scalar() or 0
    
    # 2. Active alerts count (unresolved)
    alert_count_query = select(func.count(Alert.id)).where(Alert.status.in_(["open", "acknowledged", "snoozed"]))
    res = await db.execute(alert_count_query)
    active_alerts_count = res.scalar() or 0
    
    # 3. Anomalous zones (leak score >= 70) in the past 2 days
    cutoff_date = date.today() - timedelta(days=2)
    anomalous_query = (
        select(func.count(func.distinct(NrwDaily.dma_zone_id)))
        .where(
            NrwDaily.calc_date >= cutoff_date,
            NrwDaily.leak_probability >= 70.0
        )
    )
    res = await db.execute(anomalous_query)
    anomalous_dma_zones = res.scalar() or 0
    
    # 4. Total water loss in m3 (cumulative NRW volume over past 30 days)
    loss_cutoff_date = date.today() - timedelta(days=30)
    loss_query = select(func.sum(NrwDaily.nrw_volume)).where(NrwDaily.calc_date >= loss_cutoff_date)
    res = await db.execute(loss_query)
    total_water_loss_m3 = float(res.scalar() or 0.0)
    
    # 5. Financial savings: estimated recovered volume (m3) * average municipal water price ($1.50 per m3)
    recovery_query = select(func.sum(WorkOrder.volume_recovered_est)).where(WorkOrder.status == "resolved")
    res = await db.execute(recovery_query)
    recovered_m3 = float(res.scalar() or 0.0)
    total_cost_saved_usd = round(recovered_m3 * 1.50, 2)
    
    # 6. Fetch aggregate daily NRW trend (last 14 days)
    trend_cutoff_date = date.today() - timedelta(days=14)
    trend_query = (
        select(NrwDaily.calc_date, func.sum(NrwDaily.nrw_volume).label("daily_loss"))
        .where(NrwDaily.calc_date >= trend_cutoff_date)
        .group_by(NrwDaily.calc_date)
        .order_by(NrwDaily.calc_date.asc())
    )
    res = await db.execute(trend_query)
    trend_rows = res.all()
    
    leak_history = [
        {"date": row.calc_date.isoformat(), "loss_m3": float(row.daily_loss or 0.0)}
        for row in trend_rows
    ]
    
    return {
        "total_dma_zones": total_dma_zones,
        "anomalous_dma_zones": anomalous_dma_zones,
        "active_alerts_count": active_alerts_count,
        "total_water_loss_m3": round(total_water_loss_m3, 2),
        "total_cost_saved_usd": total_cost_saved_usd,
        "leak_history": leak_history
    }
