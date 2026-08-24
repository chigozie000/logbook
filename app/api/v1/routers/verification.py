"""
Verification routes.

Split into two access levels:

- ``/student/logbooks/{id}/verification-link`` (auth required) — the
  student generates or revokes the shareable link.
- ``/verify/{token}`` (fully public) — anyone holding the link can
  check it, no login involved. This is the one route in the entire
  system with no auth dependency at all; the token in the URL path is
  the sole authorization mechanism, by design.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Annotated, Sequence
import logging

from app.core.rate_limit import VERIFY_TOKEN_RATE_LIMIT, limiter
from app.database.postgres_db import get_db
from app.dependencies import get_current_student
from app.models.institution import Institution
from app.models.logbook import Logbook
from app.models.logbook_entry import LogbookEntry
from app.models.student import Student
from app.models.verification_link import VerificationLink
from app.schemas.verification import (
    PublicLogbookEntryOut,
    PublicVerificationResult,
    VerificationLinkOut,
)
from app.services.verification_service import (
    VerificationOutcome,
    check_verification_link,
    create_verification_link,
)


# instantiations
router = APIRouter(tags=["Verification"])
logger = logging.getLogger(__name__)





##################3 endpoint that generate a verification link for students locked logbook####################################
@router.post(
    "/student/logbooks/{logbook_id}/verification-link",
    response_model=VerificationLinkOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_verification_link(
    request: Request,
    logbook_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> VerificationLinkOut:
    
    """Generate a new 30-day verification link for one of the student's locked logbooks."""
    try:
        logbook = (
            db.execute(select(Logbook)
            .where(Logbook.id == logbook_id, Logbook.student_id == student.id)
            ).scalar_one_or_none()
        )
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "request_id": request.state.request_id,
            "reg_no": student.reg_number,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")

    if logbook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logbook not found")

    try:
        link = create_verification_link(db, logbook, student.id)
    except ValueError as exc:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "request_id": request.state.request_id,
            "reg_no": student.reg_number,
            "reason": exc
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")

    return VerificationLinkOut(
        token=link.token,
        url=f"/verify/{link.token}",
        expires_at=link.expires_at,
    )





############################### endpoint for revoking verification link########################################################
@router.delete("/student/verification-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_verification_link(
    request:Request,
    link_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> None:
    """Revoke a verification link early, before its natural 30-day expiry."""
    try:
        link = (
            db.execute(select(VerificationLink)
            .where(VerificationLink.id == link_id, VerificationLink.created_by_student_id == student.id)
            ).scalar_one_or_none()
        )
    except ValueError as exc:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "request_id": request.state.request_id,
            "reg_no": student.reg_number,
            "reason": exc
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")

    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification link not found")

    link.revoked = True
    db.commit()




# --- Outcomes for which no logbook data is safe or meaningful to return ---
_NO_DATA_OUTCOMES = {
    VerificationOutcome.TOKEN_NOT_FOUND,
    VerificationOutcome.TOKEN_REVOKED,
    VerificationOutcome.TOKEN_EXPIRED,
    VerificationOutcome.LOGBOOK_NOT_LOCKED,
    VerificationOutcome.INTEGRITY_FAILED,
}





# ######################### endpoint for handling public verification ########################################33
@router.get("/verify/{token}", response_model=PublicVerificationResult)
@limiter.limit(VERIFY_TOKEN_RATE_LIMIT)
def verify_logbook_by_token(
    request: Request, 
    token: str, 
    db: Session = Depends(get_db)
) -> PublicVerificationResult:
    """
    Public, unauthenticated verification endpoint.

    Runs the full validation chain (exists -> not revoked -> not
    expired -> logbook locked -> HMAC integrity match) and returns a
    specific outcome for whichever check first fails, so a verifier
    always gets an actionable answer rather than a generic error.

    On success, returns only the minimum data necessary to verify the
    record — no student email, date of birth, or any credential-adjacent
    field is ever included here (see design doc, Section 5.3).
    """
    outcome, link = check_verification_link(db, token)

    if outcome in _NO_DATA_OUTCOMES:
        return PublicVerificationResult(
            outcome=outcome,
            message= "Note this Logbook may have not been approved by host instution or rejected and sent back to student for correction."
            )

    # outcome is VERIFIED at this point — safe to load and return data.
    try:
        logbook = db.execute(select(Logbook).where(Logbook.id == link.logbook_id)).scalar_one_or_none()
        student = db.execute(select(Student).filter(Student.id == logbook.student_id)).scalar_one_or_none()
        institution = db.execute(select(Institution).filter(Institution.id == student.institution_id)).scalar_one_or_none()
        entries = (
            db.execute(select(LogbookEntry)
            .filter(LogbookEntry.logbook_id == logbook.id)
            ).scalars().all()
        )
    except ValueError as exc:
        logger.debug("a problem occured", extra={
            "request_id": request.state.request_id,
            "token": token,
            "reason": exc
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    

    public_entries = [
        PublicLogbookEntryOut(
            unit_name=entry.unit.name,
            supervisor_name=entry.supervisor.full_name,
            supervisor_license_number=entry.supervisor.license_number,
            clinical_center_name=entry.clinical_center.name,
            entry_date=entry.entry_date,
            title=entry.title,
            description=entry.description,
            examination=entry.examination,
            aided=entry.aided,
            outcome=entry.outcome,
        )
        for entry in entries
    ]

    return PublicVerificationResult(
        outcome=VerificationOutcome.VERIFIED,
        student_full_name=student.full_name,
        student_reg_number=student.reg_number,
        institution_name=institution.name,
        logbook_type=logbook.logbook_type.value,
        locked_at=logbook.locked_at,
        link_expires_at=link.expires_at,
        entries=public_entries,
        message= "Logbook verified by Host Instution and an ultered."
    )
