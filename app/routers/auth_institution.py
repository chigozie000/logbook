"""
Institution authentication: registration (bootstrap) and login.

Institutions are the system's trust anchor, so in a production
deployment ``register`` would typically be gated behind manual vetting
(e.g. an internal admin tool) rather than left open to the public
internet. It is included here as a straightforward endpoint so the
MVP is fully runnable end-to-end; tightening its exposure is a
Section-8 (security hardening) follow-up, not a schema change.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import LOGIN_RATE_LIMIT, limiter
from app.database import get_db
from app.models.institution import Institution
from app.schemas.auth import LoginRequest, TokenPair
from app.schemas.institution import InstitutionOut
from app.services.password_service import hash_password, verify_password
from app.services.jwt_service import Role, create_access_token, create_refresh_token

router = APIRouter(prefix="/auth/institution", tags=["Institution Auth"])


@router.post("/register", response_model=InstitutionOut, status_code=status.HTTP_201_CREATED)
def register_institution(
    name: str, email: str, password: str, db: Session = Depends(get_db)
) -> Institution:
    """Create a new institution account. See module docstring re: production gating."""
    existing = db.query(Institution).filter(Institution.email == email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    institution = Institution(name=name, email=email, password_hash=hash_password(password))
    db.add(institution)
    db.commit()
    db.refresh(institution)
    return institution


@router.post("/login", response_model=TokenPair)
@limiter.limit(LOGIN_RATE_LIMIT)
def login_institution(request: Request, body: LoginRequest, db: Session = Depends(get_db)) -> TokenPair:
    """Authenticate an institution and issue an access + refresh token pair."""
    institution = db.query(Institution).filter(Institution.email == body.email).first()
    if institution is None or not institution.is_active or not verify_password(
        body.password, institution.password_hash
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    return TokenPair(
        access_token=create_access_token(institution.id, Role.INSTITUTION, institution.id),
        refresh_token=create_refresh_token(institution.id, Role.INSTITUTION, institution.id),
    )
