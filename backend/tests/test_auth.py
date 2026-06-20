import pytest
import uuid
from datetime import timedelta
from jose import jwt

from backend.auth.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from backend.utils.config import settings

def test_password_hashing():
    """
    Tests that plaintext password hashing and verification works correctly.
    """
    password = "SuperSecretPassword123"
    hashed = hash_password(password)
    
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong_password", hashed) is False

def test_jwt_token_creation_and_decoding():
    """
    Tests JWT access and refresh token generation, payload mapping, and decoding.
    """
    subject = uuid.uuid4()
    tenant_id = uuid.uuid4()
    role = "Operator"
    
    # 1. Access Token
    access_token = create_access_token(
        subject=subject,
        tenant_id=tenant_id,
        role=role,
        expires_delta=timedelta(minutes=10)
    )
    
    payload = decode_token(access_token)
    assert payload["sub"] == str(subject)
    assert payload["tenant_id"] == str(tenant_id)
    assert payload["role"] == role
    assert payload["type"] == "access"
    
    # 2. Refresh Token
    refresh_token = create_refresh_token(
        subject=subject,
        tenant_id=tenant_id,
        expires_delta=timedelta(days=1)
    )
    
    payload_refresh = decode_token(refresh_token)
    assert payload_refresh["sub"] == str(subject)
    assert payload_refresh["tenant_id"] == str(tenant_id)
    assert payload_refresh["type"] == "refresh"
