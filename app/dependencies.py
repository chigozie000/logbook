"""
Shared FastAPI dependencies.

``get_current_student`` and ``get_current_institution`` are the two
gatekeepers used across nearly every protected route in the system:
they decode the bearer token, confirm it is an access token (not a
refresh token), confirm the ``role`` claim matches what the route
requires, and load the corresponding, still-active database row.

``/verify/{token}`` deliberately depends on neither of these — it is
the one fully public route in the system, authorized solely by the
verification token in its URL path.
"""

import uuid

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import ensure_role
from app.database.postgres_db import get_db
from app.models.institution import Institution
from app.models.student import Student
from app.services.jwt_service import Role, TokenType, decode_token
from app.services.secret_service import verify_secrets

# tokenUrl is documentation-only here (points at the student login route);
# both student and institution tokens are accepted by the same bearer scheme.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/student/login", auto_error=True)



## depends for  validating csrf
def validate_csrf(request: Request) -> None:
    """Validate the CSRF token in the request against the one stored in the session cookie."""
    session_csrf_token = request.cookies.get("csrf_token")
    csrf_token = request.headers.get("X-CSRF-Token")
    if not session_csrf_token or not csrf_token or not verify_secrets(csrf_token, session_csrf_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token")
    return
    

# dependency for checking current student
def get_current_student(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Student:
    """Resolve the authenticated Student from a bearer access token, or 401/403."""
    payload = decode_token(token, expected_type=TokenType.ACCESS)
    ensure_role(payload, Role.STUDENT)

    student = db.query(Student).filter(Student.id == uuid.UUID(payload["sub"])).first()
    if student is None or not student.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Student not found or inactive")
    
    validate_csrf(request)  # Ensure CSRF token is valid for this request
    return student




##  dependency for current instution
def get_current_institution(
    request: Request,
    db: Session = Depends(get_db)
) -> Institution:
    """Resolve the authenticated Institution from a bearer access token, or 401/403."""
    token= request.cookies.get("access_token")
    payload = decode_token(token, expected_type=TokenType.ACCESS)
    ensure_role(payload, Role.INSTITUTION)

    institution = db.query(Institution).filter(Institution.id == uuid.UUID(payload["sub"])).first()
    if institution is None or not institution.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Institution not found or inactive")
    
    validate_csrf(request)  # Ensure CSRF token is valid for this
    return institution
