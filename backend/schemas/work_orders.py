import uuid
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field, model_validator

class WorkOrderCreate(BaseModel):
    """
    Schema to create a new work order.
    """
    alert_id: Optional[uuid.UUID] = None
    dma_zone_id: uuid.UUID
    pipe_segment_id: Optional[uuid.UUID] = None
    assigned_to: Optional[uuid.UUID] = None
    priority: str = "medium"  # low, medium, high, critical
    target_date: Optional[date] = None

class WorkOrderUpdate(BaseModel):
    """
    Schema to update an existing work order.
    Requires outcome details when state resolves.
    """
    status: Optional[str] = None  # open, assigned, in_progress, resolved, verified_closed, cancelled
    assigned_to: Optional[uuid.UUID] = None
    priority: Optional[str] = None
    target_date: Optional[date] = None
    
    # Outcome feedback log (FR-042)
    leak_confirmed: Optional[bool] = None
    leak_type: Optional[str] = None  # joint_failure, crack, puncture, corrosion, etc.
    volume_recovered_est: Optional[float] = None
    
    @model_validator(mode="after")
    def validate_outcome_details(self) -> "WorkOrderUpdate":
        """
        Ensures outcome feedback details are logged when marking a work order resolved.
        """
        if self.status == "resolved" and self.leak_confirmed is None:
            raise ValueError(
                "When resolving a work order, 'leak_confirmed' (True/False) outcome feedback must be supplied."
            )
        return self

class WorkOrderResponse(BaseModel):
    """
    Response schema for work orders.
    """
    id: uuid.UUID
    tenant_id: uuid.UUID
    alert_id: Optional[uuid.UUID]
    dma_zone_id: uuid.UUID
    pipe_segment_id: Optional[uuid.UUID]
    assigned_to: Optional[uuid.UUID]
    priority: str
    status: str
    leak_confirmed: Optional[bool]
    leak_type: Optional[str]
    volume_recovered_est: Optional[float]
    target_date: Optional[date]
    resolved_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True
