import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.models.session import get_db_session
from backend.models.database import WorkOrder, Alert, AuditLog, User
from backend.schemas.work_orders import WorkOrderResponse, WorkOrderCreate, WorkOrderUpdate
from backend.auth.dependencies import get_current_user, UserContext, RoleChecker

router = APIRouter(prefix="/work-orders", tags=["Work Orders"])

@router.post(
    "/", 
    response_model=WorkOrderResponse, 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker(["SuperAdmin", "TenantAdmin", "Manager", "Operator"]))]
)
async def create_work_order(
    data: WorkOrderCreate,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> WorkOrderResponse:
    """
    Create a new field repair assignment (work order).
    Can optionally be linked to a triggering alert.
    """
    # Verify assignee if provided
    if data.assigned_to:
        user_query = select(User).where(User.id == data.assigned_to)
        res = await db.execute(user_query)
        if not res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Assigned User ID '{data.assigned_to}' not found in tenant"
            )
            
    # Verify alert if provided
    if data.alert_id:
        alert_query = select(Alert).where(Alert.id == data.alert_id)
        res = await db.execute(alert_query)
        alert = res.scalars().first()
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Alert ID '{data.alert_id}' not found"
            )
        # Automatically mark alert acknowledged if currently open
        if alert.status == "open":
            alert.status = "acknowledged"
            alert.acknowledged_by = current_user.user_id
            alert.acknowledged_at = datetime.now(timezone.utc)
            alert.reason = (alert.reason or "") + f"\n[Work Order {uuid.uuid4()} created]: Automatically acknowledged"
            
    new_wo = WorkOrder(
        tenant_id=current_user.tenant_id,
        alert_id=data.alert_id,
        dma_zone_id=data.dma_zone_id,
        pipe_segment_id=data.pipe_segment_id,
        assigned_to=data.assigned_to,
        priority=data.priority,
        status="open" if not data.assigned_to else "assigned",
        target_date=data.target_date
    )
    db.add(new_wo)
    
    # Audit trail
    audit = AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        action="CREATE",
        entity_type="WORK_ORDER",
        entity_id=new_wo.id,
        details={"priority": data.priority}
    )
    db.add(audit)
    
    await db.commit()
    await db.refresh(new_wo)
    return new_wo


@router.patch("/{wo_id}", response_model=WorkOrderResponse)
async def update_work_order(
    wo_id: uuid.UUID,
    data: WorkOrderUpdate,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> WorkOrderResponse:
    """
    Update work order status, reassign crew, or log final leak resolution outcome details.
    """
    query = select(WorkOrder).where(WorkOrder.id == wo_id)
    res = await db.execute(query)
    wo = res.scalars().first()
    
    if not wo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Work Order not found"
        )
        
    # Check assignee validation if changed
    if data.assigned_to and data.assigned_to != wo.assigned_to:
        user_query = select(User).where(User.id == data.assigned_to)
        res = await db.execute(user_query)
        if not res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Assigned User ID '{data.assigned_to}' not found"
            )
            
    # Apply updates
    if data.status:
        # Prevent invalid transitions if terminal
        if wo.status in ["verified_closed", "cancelled"] and data.status != wo.status:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot transition work order out of terminal status '{wo.status}'"
            )
        wo.status = data.status
        if data.status == "resolved":
            wo.resolved_at = datetime.now(timezone.utc)
            # Link back alert resolution if work order resolved
            if wo.alert_id:
                alert_query = select(Alert).where(Alert.id == wo.alert_id)
                res = await db.execute(alert_query)
                alert = res.scalars().first()
                if alert and alert.status not in ["resolved_manual", "resolved_auto"]:
                    alert.status = "resolved_manual"
                    alert.resolved_at = datetime.now(timezone.utc)
                    alert.reason = (alert.reason or "") + f"\n[Work Order {wo.id} resolved]: Alert resolved automatically"
            
    if data.assigned_to:
        wo.assigned_to = data.assigned_to
        if wo.status == "open":
            wo.status = "assigned"
            
    if data.priority:
        wo.priority = data.priority
        
    if data.target_date:
        wo.target_date = data.target_date
        
    # Log outcome data (FR-042)
    if data.leak_confirmed is not None:
        wo.leak_confirmed = data.leak_confirmed
    if data.leak_type:
        wo.leak_type = data.leak_type
    if data.volume_recovered_est is not None:
        wo.volume_recovered_est = data.volume_recovered_est
        
    # Save audit log entry
    audit = AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        action="UPDATE",
        entity_type="WORK_ORDER",
        entity_id=wo.id,
        details={
            "status": data.status,
            "leak_confirmed": data.leak_confirmed,
            "leak_type": data.leak_type,
            "volume_recovered_est": data.volume_recovered_est
        }
    )
    db.add(audit)
    
    await db.commit()
    await db.refresh(wo)
    return wo


@router.get("/", response_model=List[WorkOrderResponse])
async def list_work_orders(
    status: Optional[str] = Query(None, description="Filter: open, assigned, in_progress, resolved, verified_closed, cancelled"),
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> List[WorkOrderResponse]:
    """
    List all work orders in the active tenant scope.
    """
    query = select(WorkOrder)
    if status:
        query = query.where(WorkOrder.status == status)
    res = await db.execute(query)
    wos = res.scalars().all()
    return wos
