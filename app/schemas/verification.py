"""Schemas for verification-link creation and the public verification result."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.services.verification_service import VerificationOutcome


class VerificationLinkOut(BaseModel):
    """Returned to the student after generating a shareable link."""

    token: str
    url: str
    expires_at: datetime


class PublicLogbookEntryOut(BaseModel):
    """
    Minimal entry representation shown to an external verifier.

    Deliberately excludes nothing sensitive at the entry level (entries
    carry no student PII), but is kept separate from the internal
    ``LogbookEntryOut`` schema so the two can diverge safely in future
    without risk of leaking internal-only fields to the public route.
    """

    unit_name: str
    supervisor_name: str
    supervisor_license_number: str
    clinical_center_name: str
    entry_date: date
    title: str
    description: str | None
    examination: str
    aided: bool
    outcome: str | None


class PublicVerificationResult(BaseModel):
    """
    Response body for ``GET /verify/{token}``.

    Only the minimum data necessary for verification is included —
    no student email, date of birth, or credentials, per the system's
    minimal-disclosure design decision (see design doc, Section 5.3).
    """

    outcome: VerificationOutcome
    student_full_name: str | None = None
    student_reg_number: str | None = None
    institution_name: str | None = None
    logbook_type: str | None = None
    locked_at: datetime | None = None
    link_expires_at: datetime | None = None
    entries: list[PublicLogbookEntryOut] | None = None
    message: str
