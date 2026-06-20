import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.session import get_db_session
from backend.auth.dependencies import get_current_user, UserContext
from backend.workers.celery_app import celery_app

router = APIRouter(prefix="/reports", tags=["Reports Export"])

@router.post("/export", status_code=status.HTTP_202_ACCEPTED)
async def export_report(
    payload: Dict[str, Any],
    current_user: UserContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Triggers an asynchronous PDF or CSV report export job.
    """
    report_type = payload.get("report_type", "nrw_summary")
    zone_ids = payload.get("zone_ids", [])
    from_date = payload.get("from")
    to_date = payload.get("to")
    file_format = payload.get("format", "pdf")
    
    if not from_date or not to_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parameters 'from' and 'to' dates are required"
        )
        
    job_id = str(uuid.uuid4())
    
    # Launch celery task (stub task for PDF generation)
    # In production, this task builds the report and uploads to S3/Object Storage
    celery_app.send_task(
        "backend.workers.tasks.generate_report_task",
        args=[job_id, str(current_user.tenant_id), report_type, zone_ids, from_date, to_date, file_format]
    )
    
    return {
        "job_id": job_id,
        "status": "queued"
    }


@router.get("/export/{job_id}")
async def get_report_status(
    job_id: str,
    current_user: UserContext = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Check the status of a queued report export job. Returns download URL when complete.
    """
    # Query celery task status using Celery AsyncResult
    from celery.result import AsyncResult
    res = AsyncResult(job_id, app=celery_app)
    
    if res.failed():
        return {"job_id": job_id, "status": "failed", "error": str(res.result)}
        
    if res.ready():
        # Mock download url (in production, points to S3 signed URL)
        download_url = f"https://aquasense-exports.s3.amazonaws.com/reports/{current_user.tenant_id}/{job_id}.pdf"
        return {
            "job_id": job_id,
            "status": "completed",
            "download_url": download_url
        }
        
    return {
        "job_id": job_id,
        "status": "queued"
    }
