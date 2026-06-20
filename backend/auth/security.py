from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Union
from jose import jwt
import bcrypt
from backend.utils.config import settings

def hash_password(password: str) -> str:
    """
    Hashes a plaintext password using bcrypt directly.
    """
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(pwd_bytes, salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plaintext password against a bcrypt hash directly.
    """
    pwd_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    try:
        return bcrypt.checkpw(pwd_bytes, hashed_bytes)
    except Exception:
        return False

def create_access_token(
    subject: Union[str, Any], 
    tenant_id: str, 
    role: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Generates a JWT access token.
    
    Args:
        subject: The user's unique identifier (e.g. email or user ID).
        tenant_id: The user's tenant UUID.
        role: The user's role (SuperAdmin, TenantAdmin, etc.)
        expires_delta: Optional custom expiry duration.
        
    Returns:
        str: Encoded JWT string.
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "tenant_id": str(tenant_id),
        "role": role,
        "type": "access"
    }
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def create_refresh_token(
    subject: Union[str, Any], 
    tenant_id: str,
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Generates a JWT refresh token.
    
    Args:
        subject: The user's unique identifier.
        tenant_id: The user's tenant UUID.
        expires_delta: Optional custom expiry duration.
        
    Returns:
        str: Encoded JWT string.
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "tenant_id": str(tenant_id),
        "type": "refresh"
    }
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> Dict[str, Any]:
    """
    Decodes and validates a JWT token.
    
    Raises:
        JWTError: If the token is invalid or expired.
    """
    payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    return payload
