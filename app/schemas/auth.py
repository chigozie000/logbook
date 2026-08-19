"""Schemas for authentication endpoints: login, token pair, refresh."""

from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    """Credentials submitted by either a student or an institution."""

    email: EmailStr
    password: str


class TokenPair(BaseModel):
    """The pair of tokens returned on successful login."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    """Body for POST /auth/refresh — exchanges a refresh token for a new access token."""

    refresh_token: str


class AccessTokenResponse(BaseModel):
    """Response for POST /auth/refresh."""

    access_token: str
    token_type: str = "bearer"
