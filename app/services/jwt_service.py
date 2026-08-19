"""
JSON Web Token issuing and verification (PyJWT, HS256).

Two token types are issued from the same function, distinguished by a
``token_type`` claim:

- **access**  — short-lived (default 45 minutes), sent with every
  authenticated request.
- **refresh** — longer-lived (default 7 days), used only against
  ``POST /auth/refresh`` to obtain a new access token without the user
  re-entering credentials.

Both token types carry a ``role`` claim (``student`` or ``institution``)
so a single decode function can serve both principal types, with route
dependencies enforcing which role is allowed where.

Signing uses ``settings.jwt_secret`` exclusively — this secret is never
shared with the HMAC integrity mechanism (``hmac_service``) or password
hashing (``password_service``).
"""

import uuid
from datetime import datetime, timedelta, timezone
from enum import Enum

import jwt
from fastapi import HTTPException, status

from app.config import get_settings

settings = get_settings()

ALGORITHM = "HS256"


class Role(str, Enum):
    """The two principal types that can hold a JWT in this system."""

    STUDENT = "student"
    INSTITUTION = "institution"


class TokenType(str, Enum):
    """Distinguishes an access token from a refresh token."""

    ACCESS = "access"
    REFRESH = "refresh"


def _create_token(subject_id: uuid.UUID, role: Role, institution_id: uuid.UUID,
                   token_type: TokenType, expires_delta: timedelta) -> str:
    """Build and sign a JWT with the given claims and expiry."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(subject_id),
        "role": role.value,
        "institution_id": str(institution_id),
        "token_type": token_type.value,
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def create_access_token(subject_id: uuid.UUID, role: Role, institution_id: uuid.UUID) -> str:
    """Issue a short-lived access token (default 45 minutes)."""
    return _create_token(
        subject_id, role, institution_id, TokenType.ACCESS,
        timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(subject_id: uuid.UUID, role: Role, institution_id: uuid.UUID) -> str:
    """Issue a long-lived refresh token (default 7 days)."""
    return _create_token(
        subject_id, role, institution_id, TokenType.REFRESH,
        timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str, expected_type: TokenType) -> dict:
    """
    Decode and validate a JWT, enforcing the expected token type.

    Raises
    ------
    HTTPException(401)
        If the token is expired, malformed, invalid, or is the wrong
        type (e.g. a refresh token presented where an access token is
        required).
    """
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    if payload.get("token_type") != expected_type.value:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Expected a {expected_type.value} token",
        )
    return payload
