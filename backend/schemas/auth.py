import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field

class LoginRequest(BaseModel):
    """
    Login request model.
    """
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    """
    Authentication token response.
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 900  # 15 minutes in seconds

class RefreshTokenRequest(BaseModel):
    """
    Token refresh request.
    """
    refresh_token: str

class UserCreate(BaseModel):
    """
    User creation schema.
    """
    email: EmailStr
    password: str
    role: str = Field(..., description="super_admin, tenant_admin, manager, operator, viewer")
    is_active: bool = True

class UserResponse(BaseModel):
    """
    User details response schema.
    """
    id: uuid.UUID
    tenant_id: uuid.UUID
    email: EmailStr
    role: str
    is_active: bool
    mfa_enabled: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TenantCreate(BaseModel):
    """
    Tenant onboarding request schema.
    """
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=100, pattern=r"^[a-z0-9\-]+$")

class TenantResponse(BaseModel):
    """
    Tenant details response schema.
    """
    id: uuid.UUID
    name: str
    slug: str
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
