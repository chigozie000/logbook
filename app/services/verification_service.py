"""
Verification-link lifecycle and the public verification check chain.

A verification link is the mechanism by which "anyone can verify a
logbook via their authorization" — the token embedded in the shared
URL *is* the authorization; no separate login is required to use it.
"""

import secrets
from datetime import datetime, timedelta, timezone
from enum import Enum

from sqlalchemy.orm import Session
from sqlalchemy import select
from fastapi import HTTPException, status
import logging

from app.config import get_settings
from app.models.logbook import Logbook, LogbookStatus
from app.models.logbook_entry import LogbookEntry
from app.models.verification_link import VerificationLink
from app.services.hmac_service import verify_logbook


settings = get_settings()
logger=logging.getLogger(__name__)



TOKEN_BYTES = 32  # secrets.token_urlsafe(32) -> a 43-character, unguessable token


### function for generating verification token
def generate_verification_token() -> str:
    """Generate a cryptographically random, URL-safe verification token."""
    return secrets.token_urlsafe(TOKEN_BYTES)



#### function that create verification link
def create_verification_link(db: Session, logbook: Logbook, student_id) -> VerificationLink:
    """
    Create a new 30-day verification link for a locked logbook.

    Raises
    ------
    ValueError
        If the logbook is not currently locked — only locked (sealed)
        logbooks have anything meaningful to verify.
    """
    if logbook.status != LogbookStatus.LOCKED:
        logger.debug("a problem occured", extra={
            "logbook": logbook.id,
            "request_type": "create verification link",
            "student_id": student_id
        })

    try:
        link = VerificationLink(
            token=generate_verification_token(),
            logbook_id=logbook.id,
            created_by_student_id=student_id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.verification_link_expire_days),
        )
        db.add(link)
        db.commit()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "logbook": logbook.id,
            "request_type": "create verification link",
            "student_id": student_id,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occured")
    db.refresh(link)
    return link


##### possible verification outcomes
class VerificationOutcome(str, Enum):
    """Every distinct result the public /verify/{token} endpoint can return."""

    VERIFIED = "verified"
    INTEGRITY_FAILED = "integrity_failed"
    TOKEN_NOT_FOUND = "token_not_found"
    TOKEN_REVOKED = "token_revoked"
    TOKEN_EXPIRED = "token_expired"
    LOGBOOK_NOT_LOCKED = "logbook_not_locked"



######## check or validate verification link
def check_verification_link(db: Session, token: str) -> tuple[VerificationOutcome, VerificationLink | None]:
    """
    Run the full validation chain for a public verification request.

    Order of checks matters: existence, then revocation, then
    expiry, then lock status, then (only if everything else passes)
    cryptographic integrity — so a caller always gets the most specific,
    actionable reason for a failure rather than a generic error.

    Returns
    -------
    tuple[VerificationOutcome, VerificationLink | None]
        The outcome, plus the link row itself when it exists (so the
        caller can load the associated logbook regardless of the
        specific failure reason, if useful for logging/UX).
    """
    try:
        link = db.execute(select(VerificationLink).filter(VerificationLink.token == token)).scalar_one_or_none()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "request_type": "verifying link",
            "token": token,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occured")
    if link is None:
        return VerificationOutcome.TOKEN_NOT_FOUND, None

    if link.revoked:
        return VerificationOutcome.TOKEN_REVOKED, link

    if link.expires_at < datetime.now(timezone.utc):
        return VerificationOutcome.TOKEN_EXPIRED, link

    logbook = db.query(Logbook).filter(Logbook.id == link.logbook_id).first()
    if logbook is None or logbook.status != LogbookStatus.LOCKED:
        return VerificationOutcome.LOGBOOK_NOT_LOCKED, link

    entries = db.query(LogbookEntry).filter(LogbookEntry.logbook_id == logbook.id).all()
    if not verify_logbook(logbook, entries):
        return VerificationOutcome.INTEGRITY_FAILED, link

    return VerificationOutcome.VERIFIED, link
