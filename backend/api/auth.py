from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.session import get_db_session
from backend.schemas.auth import LoginRequest, TokenResponse, RefreshTokenRequest, UserCreate, UserResponse
from backend.services.auth import AuthService
from backend.auth.dependencies import get_current_user, RoleChecker, UserContext

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    db: AsyncSession = Depends(get_db_session)
) -> TokenResponse:
    """
    Log in with email and password to receive JWT access and refresh tokens.
    """
    return await AuthService.authenticate_user(db, data.email, data.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db_session)
) -> TokenResponse:
    """
    Submit a valid refresh token to get a new access token and a rotated refresh token.
    """
    return await AuthService.refresh_token(db, data.refresh_token)


@router.post(
    "/register", 
    response_model=UserResponse, 
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker(["SuperAdmin", "TenantAdmin"]))]
)
async def register(
    data: UserCreate,
    current_user: UserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
) -> UserResponse:
    """
    Create a new user under the current active tenant. Restricted to SuperAdmin or TenantAdmin.
    """
    user = await AuthService.register_user(db, current_user.tenant_id, data)
    await db.commit()
    return user
