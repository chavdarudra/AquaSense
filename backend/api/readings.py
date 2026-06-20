import uuid
from datetime import datetime, timezone, date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.models.session import get_db_session, current_tenant_id
from backend.models.database import Reading, Sensor, Meter
from backend.schemas.readings import ReadingCreate, ReadingResponse, IngestionAcceptResponse
from backend.services.ingestion import IngestionService
from backend.auth.dependencies import get_current_user, UserContext

router = APIRouter(tags=["Telemetry Ingestion"])

@router.post(
    "/ingest/sensor-reading", 
    response_model=IngestionAcceptResponse, 
    status_code=status.HTTP_202_ACCEPTED
)
async def ingest_sensor_reading(
    data: ReadingCreate,
    db: AsyncSession = Depends(get_db_session)
) -> IngestionAcceptResponse:
    """
    Server-side fallback endpoint for sensor telemetry ingestion.
    Resolves tenant context globally by device_id and persists reading idempotently.
    """
    # 1. Resolve device tenant_id globally by device_id
    sensor_query = select(Sensor.tenant_id).where(Sensor.device_id == data.device_id)
    res = await db.execute(sensor_query)
    tenant_id = res.scalars().first()
    
    if not tenant_id:
        # Check if it maps to a Meter external reference
        meter_query = select(Meter.tenant_id).where(Meter.external_ref == data.device_id)
        res = await db.execute(meter_query)
        tenant_id = res.scalars().first()
        
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Device or external reference ID '{data.device_id}' is not registered in the system"
        )
        
    # Bind the resolved tenant ID to current_tenant_id to bypass RLS restrictions on insertion
    token_reset_val = current_tenant_id.set(tenant_id)
    
    try:
        await IngestionService.ingest_sensor_reading(db, tenant_id, data)
        await db.commit()
    except ValueError as e:
        current_tenant_id.reset(token_reset_val)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        current_tenant_id.reset(token_reset_val)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(e)}"
        )
        
    current_tenant_id.reset(token_reset_val)
    
    return IngestionAcceptResponse(
        accepted=True,
        queued_at=datetime.now(timezone.utc)
    )


@router.get("/readings", response_model=List[ReadingResponse])
async def list_readings(
    source_id: uuid.UUID = Query(..., description="UUID of the source meter or sensor"),
    source_type: str = Query(..., description="meter or sensor"),
    from_time: datetime = Query(..., alias="from"),
    to_time: datetime = Query(..., alias="to"),
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> List[ReadingResponse]:
    """
    Retrieve historical time-series readings for a specific sensor or meter over a timeframe.
    """
    # Note: RLS automatically restricts queries to active tenant
    query = (
        select(Reading)
        .where(
            Reading.source_id == source_id,
            Reading.source_type == source_type,
            Reading.reading_time >= from_time,
            Reading.reading_time <= to_time
        )
        .order_by(Reading.reading_time.desc())
        .limit(1000) # protection constraint
    )
    res = await db.execute(query)
    readings = res.scalars().all()
    return readings
