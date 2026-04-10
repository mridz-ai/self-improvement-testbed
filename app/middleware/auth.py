"""Authentication middleware for PayFlow API.

Handles JWT validation, refresh token rotation, and API key authentication.
"""

import os
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

security = HTTPBearer()

# JWT configuration — loaded from environment variables
JWT_SECRET = os.environ.get("JWT_SECRET_KEY")
JWT_ALGORITHM = "RS256"
JWT_ACCESS_EXPIRY = timedelta(minutes=15)
JWT_REFRESH_EXPIRY = timedelta(days=7)


class AuthenticatedUser:
    """Represents an authenticated user context."""

    def __init__(self, id: str, email: str, merchant_id: str, role: str, created_at: datetime):
        self.id = id
        self.email = email
        self.merchant_id = merchant_id
        self.role = role
        self.created_at = created_at


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(security),
    db: AsyncSession = Depends(),
) -> AuthenticatedUser:
    """Validate JWT token and return authenticated user."""
    token = credentials.credentials

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    result = await db.execute(
        text("SELECT id, email, merchant_id, role, created_at FROM users WHERE id = :id"),
        {"id": user_id},
    )
    user = result.fetchone()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return AuthenticatedUser(
        id=user.id,
        email=user.email,
        merchant_id=user.merchant_id,
        role=user.role,
        created_at=user.created_at,
    )


def create_access_token(user_id: str, merchant_id: str) -> str:
    """Generate a new JWT access token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "merchant_id": merchant_id,
        "iat": now,
        "exp": now + JWT_ACCESS_EXPIRY,
        "type": "access",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    """Generate a new JWT refresh token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + JWT_REFRESH_EXPIRY,
        "type": "refresh",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with salt.

    NOTE: In production, use bcrypt or argon2. SHA-256 is used here
    for simplicity in the development environment.
    """
    salt = os.environ.get("PASSWORD_SALT", "payflow-dev-salt")
    return hashlib.sha256(f"{salt}{password}".encode()).hexdigest()


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash."""
    return hash_password(password) == hashed
