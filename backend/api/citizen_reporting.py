import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Form, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from shapely.geometry import Point
from geoalchemy2.shape import from_shape, to_shape

from backend.models.session import get_db_session, current_tenant_id
from backend.models.database import CitizenReport, Tenant, DMAZone
from backend.middleware.rate_limit import limit_public_citizen_report

router = APIRouter(prefix="/public/citizen-reports", tags=["Citizen Leak Reporting"])

@router.post(
    "", 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_public_citizen_report)]
)
async def submit_citizen_report(
    tenant_slug: str = Form(...),
    location: str = Form(..., description="JSON string representation of location coordinate: {'lat': float, 'lng': float}"),
    description: str = Form(...),
    contact_email: Optional[str] = Form(None),
    photo: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db_session)
) -> Dict[str, Any]:
    """
    Public unauthenticated endpoint for residents to report active leaks.
    Spatially geocodes reports into DMA boundaries and clusters duplicate reports.
    """
    # 1. Resolve tenant_slug globally
    tenant_query = select(Tenant).where(Tenant.slug == tenant_slug)
    res = await db.execute(tenant_query)
    tenant = res.scalars().first()
    
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tenant '{tenant_slug}' is not registered"
        )
        
    # Bind resolved tenant_id to contextvar (needed for subsequent RLS queries)
    token_reset_val = current_tenant_id.set(tenant.id)
    
    try:
        # Parse coordinate JSON
        coord = json.loads(location)
        lat = float(coord["lat"])
        lng = float(coord["lng"])
        report_point = Point(lng, lat)
        report_geom = from_shape(report_point, srid=4326)
    except Exception as e:
        current_tenant_id.reset(token_reset_val)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid location coordinate format: {str(e)}"
        )
        
    try:
        # 2. Spatially geocode the coordinate to find the containing DMAZone (FR-051)
        # Using PostGIS ST_Contains (ST_Within)
        zone_query = (
            select(DMAZone.id)
            .where(
                DMAZone.tenant_id == tenant.id,
                DMAZone.status == "active",
                func.ST_Contains(DMAZone.boundary, report_geom)
            )
            .limit(1)
        )
        res = await db.execute(zone_query)
        dma_zone_id = res.scalar() # will be None if coordinate is outside any zone
        
        # 3. Cluster duplicate reports within 100 meters and 24 hours (FR-052 / Clustering)
        # Using PostGIS geography ST_DWithin for exact metric distance
        time_limit = datetime.now(timezone.utc) - timedelta(hours=24)
        
        duplicate_query = (
            select(CitizenReport)
            .where(
                CitizenReport.tenant_id == tenant.id,
                CitizenReport.submitted_at >= time_limit,
                func.ST_DWithin(
                    func.cast(CitizenReport.location, Geography=True),
                    func.cast(report_geom, Geography=True),
                    100.0  # 100 meters proximity
                )
            )
            .order_by(CitizenReport.submitted_at.desc())
            .limit(1)
        )
        res = await db.execute(duplicate_query)
        existing_report = res.scalars().first()
        
        cluster_id = None
        if existing_report:
            # Cluster under the existing cluster_id or create a new one for both
            if existing_report.cluster_id:
                cluster_id = existing_report.cluster_id
            else:
                cluster_id = uuid.uuid4()
                existing_report.cluster_id = cluster_id
                
        # 4. Handle optional photo upload
        photo_url = None
        if photo:
            # In production, scan files for malware and upload to secure storage (NFR-015)
            # For MVP, we stub the photo upload path
            photo_url = f"https://aquasense-citizen-photos.s3.amazonaws.com/{tenant.id}/{uuid.uuid4()}_{photo.filename}"

        # 5. Persist citizen report
        ref_code = f"CR-{datetime.now().year}-{str(uuid.uuid4().fields[0])[:5]}"
        
        new_report = CitizenReport(
            tenant_id=tenant.id,
            dma_zone_id=dma_zone_id,
            location=report_geom,
            description=description,
            photo_url=photo_url,
            contact_info=contact_email,
            cluster_id=cluster_id,
            status="new",
            submitter_ip="127.0.0.1" # Mock client IP
        )
        db.add(new_report)
        await db.commit()
        
        return {
            "id": str(new_report.id),
            "status": "new",
            "reference_code": ref_code
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit citizen report: {str(e)}"
        )
    finally:
        current_tenant_id.reset(token_reset_val)
