"""
Shared token-refresh endpoint, used by both students and institutions.

Exchanges a still-valid refresh token for a brand new access token,
without requiring the user to re-enter their password every 45 minutes.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.institution import Institution
from app.models.student import Student
from app.schemas.auth import AccessTokenResponse, RefreshRequest
from app.services.jwt_service import Role, TokenType, create_access_token, decode_token

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/refresh", response_model=AccessTokenResponse)
def refresh_access_token(body: RefreshRequest, db: Session = Depends(get_db)) -> AccessTokenResponse:
    """Validate a refresh token and issue a new short-lived access token."""
    payload = decode_token(body.refresh_token, expected_type=TokenType.REFRESH)
    role = payload["role"]
    subject_id = uuid.UUID(payload["sub"])
    institution_id = uuid.UUID(payload["institution_id"])

    if role == Role.STUDENT.value:
        principal = db.query(Student).filter(Student.id == subject_id).first()
    else:
        principal = db.query(Institution).filter(Institution.id == subject_id).first()

    if principal is None or not principal.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account no longer active")

    new_access_token = create_access_token(subject_id, Role(role), institution_id)
    return AccessTokenResponse(access_token=new_access_token)
