import uuid
from typing import List, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.auth.security import decode_token
from backend.models.database import User, Tenant
from backend.models.session import get_db_session, current_tenant_id

# FastAPI OAuth2 scheme definition
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

class UserContext:
    """
    Object representing the authenticated user context within a request.
    """
    def __init__(self, user_id: uuid.UUID, tenant_id: uuid.UUID, email: str, role: str):
        self.user_id = user_id
        self.tenant_id = tenant_id
        self.email = email
        self.role = role

async def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db_session)
) -> UserContext:
    """
    FastAPI dependency that extracts and validates the JWT from the Authorization header.
    Sets the global current_tenant_id contextvar to enforce Row Level Security.
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials"
        )
        
    try:
        payload = decode_token(token)
        user_id_str: str = payload.get("sub")
        tenant_id_str: str = payload.get("tenant_id")
        role: str = payload.get("role")
        token_type: str = payload.get("type")
        
        if not user_id_str or not tenant_id_str or token_type != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload"
            )
            
        user_id = uuid.UUID(user_id_str)
        tenant_id = uuid.UUID(tenant_id_str)
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )
        
    # Bind the tenant ID to the contextvar immediately (needed for RLS-secured query below)
    token_reset_val = current_tenant_id.set(tenant_id)
    
    # Query database to ensure user is active and valid (RLS will automatically restrict this query to this tenant_id)
    query = select(User).where(User.id == user_id, User.is_active == True)
    result = await db.execute(query)
    user = result.scalars().first()
    
    if not user:
        current_tenant_id.reset(token_reset_val)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive or not found"
        )
        
    # Return user context
    return UserContext(
        user_id=user.id,
        tenant_id=user.tenant_id,
        email=user.email,
        role=user.role
    )


class RoleChecker:
    """
    FastAPI dependency factory to enforce Role-Based Access Control (RBAC).
    """
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: UserContext = Depends(get_current_user)) -> UserContext:
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required roles: {self.allowed_roles}"
            )
        return current_user
