"""
Institution-side logbook review routes.

This module owns the two moments the whole system's trust model hinges
on:

- **Approve** — locks the logbook and computes its first
  ``integrity_hash`` (see ``app.services.hmac_service``).
- **Post-lock edit** — the *only* way a locked logbook's data can ever
  change; every such edit re-seals the hash so verification always
  reflects the current, institution-approved state.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_institution
from app.models.institution import Institution
from app.models.logbook import Logbook, LogbookStatus
from app.models.logbook_entry import LogbookEntry
from app.models.student import Student
from app.schemas.logbook import LogbookDetailOut, LogbookOut, LogbookRejectRequest
from app.schemas.logbook_entry import LogbookEntryOut, LogbookEntryUpdate
from app.services.email_service import send_logbook_rejected_email
from app.services.hmac_service import seal_logbook

router = APIRouter(prefix="/institution/logbooks", tags=["Institution — Logbook Review"])


def _get_owned_logbook(logbook_id: uuid.UUID, institution: Institution, db: Session) -> Logbook:
    """Fetch a logbook, ensuring it belongs to a student of this institution."""
    logbook = (
        db.query(Logbook)
        .join(Student, Student.id == Logbook.student_id)
        .filter(Logbook.id == logbook_id, Student.institution_id == institution.id)
        .first()
    )
    if logbook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logbook not found")
    return logbook


@router.get("", response_model=list[LogbookOut])
def list_logbooks(
    status_filter: LogbookStatus | None = None,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> list[Logbook]:
    """List logbooks belonging to this institution's students, optionally filtered by status."""
    query = (
        db.query(Logbook)
        .join(Student, Student.id == Logbook.student_id)
        .filter(Student.institution_id == institution.id)
    )
    if status_filter is not None:
        query = query.filter(Logbook.status == status_filter)
    return query.all()


@router.get("/{logbook_id}", response_model=LogbookDetailOut)
def get_logbook(
    logbook_id: uuid.UUID,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> Logbook:
    """View a single logbook and all of its entries."""
    return _get_owned_logbook(logbook_id, institution, db)


@router.post("/{logbook_id}/approve", response_model=LogbookOut)
def approve_logbook(
    logbook_id: uuid.UUID,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> Logbook:
    """
    Approve and lock a logbook.

    Sets status to LOCKED, stamps review/lock metadata, and computes
    the initial ``integrity_hash`` over the logbook's current entries.
    From this point the student can no longer add, edit, or delete
    entries — only the institution can, via ``update_locked_entry`` below.
    """
    logbook = _get_owned_logbook(logbook_id, institution, db)

    now = datetime.now(timezone.utc)
    logbook.status = LogbookStatus.LOCKED
    logbook.reviewed_by_institution_id = institution.id
    logbook.reviewed_at = now
    logbook.locked_at = now
    logbook.rejection_reason = None

    entries = db.query(LogbookEntry).filter(LogbookEntry.logbook_id == logbook.id).all()
    logbook.integrity_hash = seal_logbook(logbook, entries)

    db.commit()
    db.refresh(logbook)
    return logbook


@router.post("/{logbook_id}/reject", response_model=LogbookOut)
def reject_logbook(
    logbook_id: uuid.UUID,
    body: LogbookRejectRequest,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> Logbook:
    """
    Reject a logbook with a reason, emailing the student the corrections needed.

    Returns the logbook to an editable state (REJECTED behaves like
    DRAFT for edit-permission purposes — see ``Logbook.is_editable_by_student``).
    """
    logbook = _get_owned_logbook(logbook_id, institution, db)

    logbook.status = LogbookStatus.REJECTED
    logbook.rejection_reason = body.reason
    logbook.reviewed_by_institution_id = institution.id
    logbook.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(logbook)

    student = db.query(Student).filter(Student.id == logbook.student_id).first()
    send_logbook_rejected_email(student.email, logbook.logbook_type.value, body.reason)

    return logbook


@router.patch("/{logbook_id}/entries/{entry_id}", response_model=LogbookEntryOut)
def update_locked_entry(
    logbook_id: uuid.UUID,
    entry_id: uuid.UUID,
    body: LogbookEntryUpdate,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> LogbookEntry:
    """
    Correct an entry on a logbook that has already been locked.

    This is the *only* route in the system that can modify a locked
    logbook's data. Every call recomputes and overwrites
    ``integrity_hash`` so verification always reflects this corrected,
    still-institution-approved state.
    """
    logbook = _get_owned_logbook(logbook_id, institution, db)
    if logbook.status != LogbookStatus.LOCKED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only entries on a locked logbook are edited through this route",
        )

    entry = (
        db.query(LogbookEntry)
        .filter(LogbookEntry.id == entry_id, LogbookEntry.logbook_id == logbook.id)
        .first()
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(entry, field, value)

    db.flush()  # ensure the updated entry is reflected before re-sealing

    all_entries = db.query(LogbookEntry).filter(LogbookEntry.logbook_id == logbook.id).all()
    logbook.integrity_hash = seal_logbook(logbook, all_entries)

    db.commit()
    db.refresh(entry)
    return entry
