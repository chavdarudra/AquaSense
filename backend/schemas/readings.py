from datetime import datetime
import uuid
from typing import Optional
from pydantic import BaseModel, Field

class ReadingCreate(BaseModel):
    """
    Ingestion schema for sensor telemetry readings.
    Used for REST API fallback and MQTT payload validation.
    """
    device_id: str = Field(..., description="Unique hardware identifier of the reporting sensor/device")
    timestamp: datetime = Field(..., description="Event time from device")
    signal_type: str = Field(..., description="Type of signal, e.g. acoustic_rms, flow, pressure")
    value: float = Field(..., description="Measurement numeric value")
    unit: str = Field(..., description="Measurement unit, e.g. m3/h, L/s, bar, psi, db_ref")
    battery_level: Optional[int] = Field(None, ge=0, le=100, description="Optional battery charge percentage of device")

class ReadingResponse(BaseModel):
    """
    Response schema for reading details.
    """
    id: int
    tenant_id: uuid.UUID
    source_type: str
    source_id: uuid.UUID
    reading_time: datetime
    ingested_at: datetime
    value: float
    unit: str
    quality_flag: str

    class Config:
        from_attributes = True


class IngestionAcceptResponse(BaseModel):
    """
    Response acknowledging async telemetry ingestion queueing.
    """
    accepted: bool = True
    queued_at: datetime
