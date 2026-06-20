import uuid
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from shapely.geometry import shape, mapping
from geoalchemy2.shape import from_shape, to_shape

from backend.models.session import get_db_session
from backend.models.database import Meter, Sensor, DMAZone, PipeSegment
from backend.schemas.meters_sensors import (
    MeterCreate, MeterResponse, SensorCreate, SensorResponse
)
from backend.auth.dependencies import get_current_user, RoleChecker, UserContext

router = APIRouter(tags=["Meters & Sensors"])

# 1. Meters Endpoints
@router.post(
    "/meters", 
    response_model=MeterResponse, 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker(["SuperAdmin", "TenantAdmin", "Manager"]))]
)
async def create_meter(
    data: MeterCreate,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> MeterResponse:
    """
    Register a new flow or billing meter in the network.
    """
    location_geom = None
    if data.location_geojson:
        try:
            loc_shape = shape(data.location_geojson)
            if loc_shape.geom_type != "Point":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Location must be a valid GeoJSON Point geometry"
                )
            location_geom = from_shape(loc_shape, srid=4326)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid location GeoJSON Point: {str(e)}"
            )
            
    # Check zone if provided
    if data.dma_zone_id:
        zone_query = select(DMAZone).where(DMAZone.id == data.dma_zone_id)
        res = await db.execute(zone_query)
        if not res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"DMA Zone ID '{data.dma_zone_id}' not found"
            )
            
    new_meter = Meter(
        tenant_id=current_user.tenant_id,
        dma_zone_id=data.dma_zone_id,
        meter_type=data.meter_type,
        external_ref=data.external_ref,
        location=location_geom
    )
    db.add(new_meter)
    await db.commit()
    await db.refresh(new_meter)
    
    loc_dict = mapping(to_shape(new_meter.location)) if new_meter.location else None
    
    return MeterResponse(
        id=new_meter.id,
        tenant_id=new_meter.tenant_id,
        dma_zone_id=new_meter.dma_zone_id,
        meter_type=new_meter.meter_type,
        external_ref=new_meter.external_ref,
        location_geojson=loc_dict,
        created_at=new_meter.created_at
    )


@router.get("/meters", response_model=List[MeterResponse])
async def list_meters(
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> List[MeterResponse]:
    """
    List all meters belonging to the active tenant.
    """
    query = select(Meter)
    res = await db.execute(query)
    meters = res.scalars().all()
    
    response = []
    for meter in meters:
        loc_dict = mapping(to_shape(meter.location)) if meter.location else None
        response.append(
            MeterResponse(
                id=meter.id,
                tenant_id=meter.tenant_id,
                dma_zone_id=meter.dma_zone_id,
                meter_type=meter.meter_type,
                external_ref=meter.external_ref,
                location_geojson=loc_dict,
                created_at=meter.created_at
            )
        )
    return response


# 2. Sensors Endpoints
@router.post(
    "/sensors", 
    response_model=SensorResponse, 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker(["SuperAdmin", "TenantAdmin", "Manager"]))]
)
async def create_sensor(
    data: SensorCreate,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> SensorResponse:
    """
    Register a new IoT acoustic/pressure sensor device.
    """
    # Check unique device_id first
    device_query = select(Sensor).where(Sensor.device_id == data.device_id)
    res = await db.execute(device_query)
    if res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Sensor device with ID '{data.device_id}' already registered"
        )
        
    location_geom = None
    if data.location_geojson:
        try:
            loc_shape = shape(data.location_geojson)
            if loc_shape.geom_type != "Point":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Location must be a valid GeoJSON Point geometry"
                )
            location_geom = from_shape(loc_shape, srid=4326)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid location GeoJSON Point: {str(e)}"
            )
            
    # Check zone/pipe mappings if provided
    if data.dma_zone_id:
        zone_query = select(DMAZone).where(DMAZone.id == data.dma_zone_id)
        res = await db.execute(zone_query)
        if not res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"DMA Zone ID '{data.dma_zone_id}' not found"
            )
            
    if data.pipe_segment_id:
        pipe_query = select(PipeSegment).where(PipeSegment.id == data.pipe_segment_id)
        res = await db.execute(pipe_query)
        if not res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Pipe Segment ID '{data.pipe_segment_id}' not found"
            )
            
    new_sensor = Sensor(
        tenant_id=current_user.tenant_id,
        dma_zone_id=data.dma_zone_id,
        pipe_segment_id=data.pipe_segment_id,
        sensor_type=data.sensor_type,
        device_id=data.device_id,
        location=location_geom,
        status=data.status
    )
    db.add(new_sensor)
    await db.commit()
    await db.refresh(new_sensor)
    
    loc_dict = mapping(to_shape(new_sensor.location)) if new_sensor.location else None
    
    return SensorResponse(
        id=new_sensor.id,
        tenant_id=new_sensor.tenant_id,
        dma_zone_id=new_sensor.dma_zone_id,
        pipe_segment_id=new_sensor.pipe_segment_id,
        sensor_type=new_sensor.sensor_type,
        device_id=new_sensor.device_id,
        location_geojson=loc_dict,
        status=new_sensor.status,
        last_seen_at=new_sensor.last_seen_at,
        created_at=new_sensor.created_at
    )


@router.get("/sensors", response_model=List[SensorResponse])
async def list_sensors(
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> List[SensorResponse]:
    """
    List all sensors belonging to the active tenant.
    """
    query = select(Sensor)
    res = await db.execute(query)
    sensors = res.scalars().all()
    
    response = []
    for sensor in sensors:
        loc_dict = mapping(to_shape(sensor.location)) if sensor.location else None
        response.append(
            SensorResponse(
                id=sensor.id,
                tenant_id=sensor.tenant_id,
                dma_zone_id=sensor.dma_zone_id,
                pipe_segment_id=sensor.pipe_segment_id,
                sensor_type=sensor.sensor_type,
                device_id=sensor.device_id,
                location_geojson=loc_dict,
                status=sensor.status,
                last_seen_at=sensor.last_seen_at,
                created_at=sensor.created_at
            )
        )
    return response
