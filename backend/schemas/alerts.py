import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

class AlertResponse(BaseModel):
    """
    Response schema representing leak alerts.
    """
    id: uuid.UUID
    tenant_id: uuid.UUID
    dma_zone_id: uuid.UUID
    pipe_segment_id: Optional[uuid.UUID]
    severity: str
    status: str
    score_at_trigger: Optional[float]
    triggered_at: datetime
    acknowledged_by: Optional[uuid.UUID]
    acknowledged_at: Optional[datetime]
    resolved_at: Optional[datetime]
    reason: Optional[str]

    class Config:
        from_attributes = True

class AlertListResponse(BaseModel):
    """
    Paginated active alerts schema.
    """
    items: List[AlertResponse]
    total: int

class AlertActionRequest(BaseModel):
    """
    Request payload to modify alert state (acknowledge, snooze, dismiss).
    """
    note: str = Field(..., min_length=2, description="Explanation or audit log annotation for this action")
    snooze_hours: Optional[int] = Field(None, ge=1, le=168, description="Duration in hours to snooze the alert")
