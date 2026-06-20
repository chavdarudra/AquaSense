import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

class MeterCreate(BaseModel):
    """
    Schema to create a new flow/billing meter.
    """
    dma_zone_id: Optional[uuid.UUID] = None
    meter_type: str = Field(..., description="bulk, consumer, scada_node")
    external_ref: Optional[str] = None
    location_geojson: Optional[Dict[str, Any]] = Field(None, description="GeoJSON Point representation of meter location")

class MeterResponse(BaseModel):
    """
    Response schema for flow/billing meter.
    """
    id: uuid.UUID
    tenant_id: uuid.UUID
    dma_zone_id: Optional[uuid.UUID]
    meter_type: str
    external_ref: Optional[str]
    location_geojson: Optional[Dict[str, Any]]
    created_at: datetime

    class Config:
        from_attributes = True


class SensorCreate(BaseModel):
    """
    Schema to create a new IoT sensor node.
    """
    dma_zone_id: Optional[uuid.UUID] = None
    pipe_segment_id: Optional[uuid.UUID] = None
    sensor_type: str = Field(..., description="acoustic, pressure, combined")
    device_id: str
    location_geojson: Optional[Dict[str, Any]] = Field(None, description="GeoJSON Point representation of sensor location")
    status: str = "active"

class SensorResponse(BaseModel):
    """
    Response schema for IoT sensor details.
    """
    id: uuid.UUID
    tenant_id: uuid.UUID
    dma_zone_id: Optional[uuid.UUID]
    pipe_segment_id: Optional[uuid.UUID]
    sensor_type: str
    device_id: str
    location_geojson: Optional[Dict[str, Any]]
    status: str
    last_seen_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True
