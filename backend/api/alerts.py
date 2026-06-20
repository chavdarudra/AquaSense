import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from backend.models.session import get_db_session
from backend.models.database import Alert, AuditLog
from backend.schemas.alerts import AlertResponse, AlertListResponse, AlertActionRequest
from backend.auth.dependencies import get_current_user, UserContext

router = APIRouter(prefix="/alerts", tags=["Alert Engine"])

@router.get("/", response_model=AlertListResponse)
async def list_alerts(
    status: Optional[str] = Query(None, description="Filter: open, acknowledged, snoozed, resolved_manual, dismissed, resolved_auto"),
    severity: Optional[str] = Query(None, description="Filter comma-separated: low,medium,high,critical"),
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> AlertListResponse:
    """
    Query system alerts with status and severity filters. Bounded by tenant RLS context.
    """
    query = select(Alert)
    
    if status:
        query = query.where(Alert.status == status)
    else:
        # Default: list unresolved active alerts
        query = query.where(Alert.status.in_(["open", "acknowledged", "snoozed"]))
        
    if severity:
        severities = [s.strip().lower() for s in severity.split(",")]
        query = query.where(Alert.severity.in_(severities))
        
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    count_res = await db.execute(count_query)
    total = count_res.scalar() or 0
    
    # Get items
    query = query.order_by(Alert.triggered_at.desc())
    items_res = await db.execute(query)
    items = items_res.scalars().all()
    
    return AlertListResponse(items=items, total=total)


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse)
async def acknowledge_alert(
    alert_id: uuid.UUID,
    data: AlertActionRequest,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> AlertResponse:
    """
    Acknowledge a pending alert to claim ownership and halt auto-escalation routines.
    """
    query = select(Alert).where(Alert.id == alert_id)
    res = await db.execute(query)
    alert = res.scalars().first()
    
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found"
        )
        
    if alert.status in ["resolved_auto", "resolved_manual", "dismissed"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Alert has already been resolved or dismissed"
        )
        
    alert.status = "acknowledged"
    alert.acknowledged_by = current_user.user_id
    alert.acknowledged_at = datetime.now(timezone.utc)
    alert.reason = (alert.reason or "") + f"\n[Ack by {current_user.email}]: {data.note}"
    
    # Audit log entry
    audit = AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        action="ACKNOWLEDGE",
        entity_type="ALERT",
        entity_id=alert.id,
        details={"note": data.note}
    )
    db.add(audit)
    
    await db.commit()
    await db.refresh(alert)
    return alert


@router.post("/{alert_id}/snooze", response_model=AlertResponse)
async def snooze_alert(
    alert_id: uuid.UUID,
    data: AlertActionRequest,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> AlertResponse:
    """
    Snooze an alert for a specified timeframe to temporarily silence notifications.
    """
    query = select(Alert).where(Alert.id == alert_id)
    res = await db.execute(query)
    alert = res.scalars().first()
    
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found"
        )
        
    hours = data.snooze_hours or 24
    alert.status = "snoozed"
    alert.reason = (alert.reason or "") + f"\n[Snoozed by {current_user.email} for {hours}h]: {data.note}"
    
    audit = AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        action="SNOOZE",
        entity_type="ALERT",
        entity_id=alert.id,
        details={"hours": hours, "note": data.note}
    )
    db.add(audit)
    
    await db.commit()
    await db.refresh(alert)
    return alert


@router.post("/{alert_id}/dismiss", response_model=AlertResponse)
async def dismiss_alert(
    alert_id: uuid.UUID,
    data: AlertActionRequest,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> AlertResponse:
    """
    Dismiss a leak alert manually (marking it resolved / false positive). Requiring explanation note.
    """
    query = select(Alert).where(Alert.id == alert_id)
    res = await db.execute(query)
    alert = res.scalars().first()
    
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found"
        )
        
    alert.status = "dismissed"
    alert.resolved_at = datetime.now(timezone.utc)
    alert.reason = (alert.reason or "") + f"\n[Dismissed by {current_user.email}]: {data.note}"
    
    audit = AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        action="DISMISS",
        entity_type="ALERT",
        entity_id=alert.id,
        details={"note": data.note}
    )
    db.add(audit)
    
    await db.commit()
    await db.refresh(alert)
    return alert
