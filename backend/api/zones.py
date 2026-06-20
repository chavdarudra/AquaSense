import uuid
from datetime import date, datetime
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from shapely.geometry import shape, mapping
from geoalchemy2.shape import from_shape, to_shape

from backend.models.session import get_db_session
from backend.models.database import DMAZone, PipeSegment, NrwDaily
from backend.schemas.zones import (
    DMAZoneCreate, DMAZoneResponse, PipeSegmentCreate, PipeSegmentResponse,
    ZoneNrwHistoryResponse, ZoneHistoryItem
)
from backend.auth.dependencies import get_current_user, RoleChecker, UserContext

router = APIRouter(tags=["DMA Zones & Pipe Segments"])

# 1. DMA Zones endpoints
@router.post(
    "/dma-zones", 
    response_model=DMAZoneResponse, 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker(["SuperAdmin", "TenantAdmin", "Manager"]))]
)
async def create_dma_zone(
    data: DMAZoneCreate,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> DMAZoneResponse:
    """
    Define a new DMA Zone by uploading its boundary GeoJSON Polygon.
    """
    try:
        # Validate and convert GeoJSON to Shapely shape, then to GeoAlchemy2 geometry
        boundary_shape = shape(data.boundary_geojson)
        if boundary_shape.geom_type != "Polygon":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Boundary must be a valid GeoJSON Polygon geometry"
            )
        boundary_geom = from_shape(boundary_shape, srid=4326)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid GeoJSON geometry: {str(e)}"
        )
        
    new_zone = DMAZone(
        tenant_id=current_user.tenant_id,
        name=data.name,
        boundary=boundary_geom,
        status="active"
    )
    db.add(new_zone)
    await db.commit()
    await db.refresh(new_zone)
    
    # Serialize boundary back to GeoJSON
    boundary_dict = mapping(to_shape(new_zone.boundary))
    
    return DMAZoneResponse(
        id=new_zone.id,
        tenant_id=new_zone.tenant_id,
        name=new_zone.name,
        boundary_geojson=boundary_dict,
        status=new_zone.status,
        created_at=new_zone.created_at,
        updated_at=new_zone.updated_at
    )


@router.get("/dma-zones", response_model=List[DMAZoneResponse])
async def list_dma_zones(
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> List[DMAZoneResponse]:
    """
    List all active DMA Zones in the tenant's network.
    """
    query = select(DMAZone).where(DMAZone.status == "active")
    res = await db.execute(query)
    zones = res.scalars().all()
    
    response = []
    for zone in zones:
        boundary_dict = mapping(to_shape(zone.boundary))
        response.append(
            DMAZoneResponse(
                id=zone.id,
                tenant_id=zone.tenant_id,
                name=zone.name,
                boundary_geojson=boundary_dict,
                status=zone.status,
                created_at=zone.created_at,
                updated_at=zone.updated_at
            )
        )
    return response


@router.get("/dma-zones/{zone_id}/nrw", response_model=ZoneNrwHistoryResponse)
async def get_zone_nrw_history(
    zone_id: uuid.UUID,
    from_date: date = Query(..., alias="from"),
    to_date: date = Query(..., alias="to"),
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> ZoneNrwHistoryResponse:
    """
    Retrieve daily water balance and leak probability metrics for a specific zone over a date range.
    """
    # Verify zone exists and is within RLS scope
    zone_query = select(DMAZone).where(DMAZone.id == zone_id)
    res = await db.execute(zone_query)
    zone = res.scalars().first()
    if not zone:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="DMA Zone not found"
        )
        
    query = (
        select(NrwDaily)
        .where(
            NrwDaily.dma_zone_id == zone_id,
            NrwDaily.calc_date >= from_date,
            NrwDaily.calc_date <= to_date
        )
        .order_by(NrwDaily.calc_date.asc())
    )
    res = await db.execute(query)
    records = res.scalars().all()
    
    series = [
        ZoneHistoryItem(
            date=rec.calc_date,
            system_input_volume=float(rec.system_input_volume) if rec.system_input_volume else None,
            billed_volume=float(rec.billed_volume) if rec.billed_volume else None,
            nrw_volume=float(rec.nrw_volume) if rec.nrw_volume else None,
            nrw_percent=float(rec.nrw_percent) if rec.nrw_percent else None,
            mnf_value=float(rec.mnf_value) if rec.mnf_value else None,
            mnf_baseline=float(rec.mnf_baseline) if rec.mnf_baseline else None,
            leak_probability=float(rec.leak_probability) if rec.leak_probability else None,
            confidence=rec.confidence
        )
        for rec in records
    ]
    
    return ZoneNrwHistoryResponse(zone_id=zone_id, series=series)


# 2. Pipe Segments endpoints
@router.post(
    "/pipe-segments", 
    response_model=PipeSegmentResponse, 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker(["SuperAdmin", "TenantAdmin", "Manager"]))]
)
async def create_pipe_segment(
    data: PipeSegmentCreate,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> PipeSegmentResponse:
    """
    Add a new georeferenced pipe segment to the water network.
    """
    try:
        geometry_shape = shape(data.geometry_geojson)
        if geometry_shape.geom_type != "LineString":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Geometry must be a valid GeoJSON LineString geometry"
            )
        geometry_geom = from_shape(geometry_shape, srid=4326)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid GeoJSON geometry: {str(e)}"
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
            
    new_segment = PipeSegment(
        tenant_id=current_user.tenant_id,
        dma_zone_id=data.dma_zone_id,
        geometry=geometry_geom,
        material=data.material,
        diameter_mm=data.diameter_mm,
        install_year=data.install_year,
        last_maint_date=data.last_maint_date
    )
    db.add(new_segment)
    await db.commit()
    await db.refresh(new_segment)
    
    geom_dict = mapping(to_shape(new_segment.geometry))
    
    return PipeSegmentResponse(
        id=new_segment.id,
        tenant_id=new_segment.tenant_id,
        dma_zone_id=new_segment.dma_zone_id,
        geometry_geojson=geom_dict,
        material=new_segment.material,
        diameter_mm=new_segment.diameter_mm,
        install_year=new_segment.install_year,
        last_maint_date=new_segment.last_maint_date,
        created_at=new_segment.created_at
    )


@router.get("/pipe-segments", response_model=List[PipeSegmentResponse])
async def list_pipe_segments(
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> List[PipeSegmentResponse]:
    """
    List all pipe segments in the tenant's network.
    """
    query = select(PipeSegment)
    res = await db.execute(query)
    segments = res.scalars().all()
    
    response = []
    for seg in segments:
        geom_dict = mapping(to_shape(seg.geometry))
        response.append(
            PipeSegmentResponse(
                id=seg.id,
                tenant_id=seg.tenant_id,
                dma_zone_id=seg.dma_zone_id,
                geometry_geojson=geom_dict,
                material=seg.material,
                diameter_mm=seg.diameter_mm,
                install_year=seg.install_year,
                last_maint_date=seg.last_maint_date,
                created_at=seg.created_at
            )
        )
    return response
