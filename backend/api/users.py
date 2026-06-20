from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.models.session import get_db_session
from backend.models.database import User
from backend.schemas.auth import UserResponse
from backend.auth.dependencies import get_current_user, RoleChecker, UserContext

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> UserResponse:
    """
    Get profile information of the currently logged-in user.
    """
    query = select(User).where(User.id == current_user.user_id)
    result = await db.execute(query)
    user = result.scalars().first()
    return user


@router.get(
    "/", 
    response_model=List[UserResponse],
    dependencies=[Depends(RoleChecker(["SuperAdmin", "TenantAdmin", "Manager"]))]
)
async def list_users(
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> List[UserResponse]:
    """
    List all users belonging to the active tenant. Restricted to admins and managers.
    """
    # Note: RLS automatically handles mapping to the current active tenant
    query = select(User)
    result = await db.execute(query)
    users = result.scalars().all()
    return users
