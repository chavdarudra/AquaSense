import uuid
from typing import Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from jose import JWTError

from backend.auth.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from backend.models.database import User, Tenant
from backend.schemas.auth import UserCreate, TokenResponse

class AuthService:
    """
    Service class managing user registration, logins, and token refreshes.
    """

    @staticmethod
    async def register_user(
        db: AsyncSession,
        tenant_id: uuid.UUID,
        data: UserCreate
    ) -> User:
        """
        Registers a new user under a specific tenant.
        """
        # Check if user already exists
        exist_query = select(User).where(User.tenant_id == tenant_id, User.email == data.email)
        res = await db.execute(exist_query)
        if res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"User with email '{data.email}' already exists in this tenant"
            )
            
        hashed_pw = hash_password(data.password)
        new_user = User(
            tenant_id=tenant_id,
            email=data.email,
            hashed_password=hashed_pw,
            role=data.role,
            is_active=data.is_active
        )
        db.add(new_user)
        # Flush to populate ID
        await db.flush()
        return new_user

    @staticmethod
    async def authenticate_user(
        db: AsyncSession,
        email: str,
        password: str
    ) -> TokenResponse:
        """
        Verifies credentials and returns access and refresh tokens.
        """
        # Query user globally by email (needed since tenant_id is unknown during initial login)
        # Note: At login, RLS is not yet bound to a tenant, or we check bypass if super_admin
        query = select(User).where(User.email == email, User.is_active == True)
        res = await db.execute(query)
        user = res.scalars().first()
        
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )
            
        # Generate tokens
        access_token = create_access_token(
            subject=user.id,
            tenant_id=user.tenant_id,
            role=user.role
        )
        refresh_token = create_refresh_token(
            subject=user.id,
            tenant_id=user.tenant_id
        )
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=900
        )

    @staticmethod
    async def refresh_token(
        db: AsyncSession,
        refresh_token_str: str
    ) -> TokenResponse:
        """
        Validates refresh token and issues a new access token + rotated refresh token (NFR-010).
        """
        try:
            payload = decode_token(refresh_token_str)
            user_id_str = payload.get("sub")
            tenant_id_str = payload.get("tenant_id")
            token_type = payload.get("type")
            
            if not user_id_str or not tenant_id_str or token_type != "refresh":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid refresh token payload"
                )
                
            user_id = uuid.UUID(user_id_str)
            tenant_id = uuid.UUID(tenant_id_str)
        except (JWTError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token"
            )
            
        # Query user in DB
        query = select(User).where(User.id == user_id, User.is_active == True)
        res = await db.execute(query)
        user = res.scalars().first()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive"
            )
            
        # Rotate refresh token and create new access token
        access_token = create_access_token(
            subject=user.id,
            tenant_id=user.tenant_id,
            role=user.role
        )
        new_refresh_token = create_refresh_token(
            subject=user.id,
            tenant_id=user.tenant_id
        )
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh_token,
            expires_in=900
        )
