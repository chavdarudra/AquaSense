import uuid
from datetime import datetime, date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class DMAZoneCreate(BaseModel):
    """
    Schema to create a new DMA Zone.
    """
    name: str = Field(..., min_length=2, max_length=255)
    # GeoJSON representation of boundary polygon
    boundary_geojson: Dict[str, Any] = Field(..., description="GeoJSON Polygon dictionary mapping boundary")

class DMAZoneResponse(BaseModel):
    """
    Response schema for DMA Zone details.
    """
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    boundary_geojson: Dict[str, Any]
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PipeSegmentCreate(BaseModel):
    """
    Schema to create a new Pipe Segment.
    """
    dma_zone_id: Optional[uuid.UUID] = None
    geometry_geojson: Dict[str, Any] = Field(..., description="GeoJSON LineString mapping route")
    material: Optional[str] = None
    diameter_mm: Optional[float] = None
    install_year: Optional[int] = None
    last_maint_date: Optional[date] = None

class PipeSegmentResponse(BaseModel):
    """
    Response schema for Pipe Segment details.
    """
    id: uuid.UUID
    tenant_id: uuid.UUID
    dma_zone_id: Optional[uuid.UUID]
    geometry_geojson: Dict[str, Any]
    material: Optional[str]
    diameter_mm: Optional[float]
    install_year: Optional[int]
    last_maint_date: Optional[date]
    created_at: datetime

    class Config:
        from_attributes = True


class ZoneHistoryItem(BaseModel):
    """
    Represents a single day's computed NRW metrics for a zone.
    """
    date: date
    system_input_volume: Optional[float]
    billed_volume: Optional[float]
    nrw_volume: Optional[float]
    nrw_percent: Optional[float]
    mnf_value: Optional[float]
    mnf_baseline: Optional[float]
    leak_probability: Optional[float]
    confidence: Optional[str]

class ZoneNrwHistoryResponse(BaseModel):
    """
    Response for zone daily analytics over a time series.
    """
    zone_id: uuid.UUID
    series: List[ZoneHistoryItem]
