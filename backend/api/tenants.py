import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.models.session import get_db_session
from backend.models.database import Tenant
from backend.schemas.auth import TenantCreate, TenantResponse
from backend.auth.dependencies import get_current_user, RoleChecker, UserContext

router = APIRouter(prefix="/tenants", tags=["Tenants"])

@router.post(
    "/", 
    response_model=TenantResponse, 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker(["SuperAdmin"]))]
)
async def onboard_tenant(
    data: TenantCreate,
    db: AsyncSession = Depends(get_db_session)
) -> TenantResponse:
    """
    Onboard a new municipal corporation or smart-city tenant account. Restricted to SuperAdmin.
    """
    # Check if slug unique
    query = select(Tenant).where(Tenant.slug == data.slug)
    res = await db.execute(query)
    if res.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tenant with slug '{data.slug}' already exists."
        )
        
    new_tenant = Tenant(
        name=data.name,
        slug=data.slug,
        status="active"
    )
    db.add(new_tenant)
    await db.commit()
    await db.refresh(new_tenant)
    return new_tenant


@router.get(
    "/", 
    response_model=List[TenantResponse],
    dependencies=[Depends(RoleChecker(["SuperAdmin"]))]
)
async def list_tenants(
    db: AsyncSession = Depends(get_db_session)
) -> List[TenantResponse]:
    """
    Retrieve list of all active tenant corporations. Restricted to SuperAdmin.
    """
    query = select(Tenant)
    res = await db.execute(query)
    tenants = res.scalars().all()
    return tenants
