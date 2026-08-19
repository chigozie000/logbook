"""
Student routes for creating, updating, and deleting logbook entries.

Every write here is gated on ``Logbook.is_editable_by_student()`` —
draft or rejected only. Once a logbook is pending_review or locked,
these routes refuse the change; corrections after lock go exclusively
through the institution's ``PATCH /institution/logbooks/{id}/entries/{entry_id}``.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_student
from app.models.logbook import Logbook
from app.models.logbook_entry import LogbookEntry
from app.models.student import Student
from app.schemas.logbook_entry import LogbookEntryCreate, LogbookEntryOut, LogbookEntryUpdate

router = APIRouter(tags=["Student — Logbook Entries"])


def _get_own_logbook(logbook_id: uuid.UUID, student: Student, db: Session) -> Logbook:
    logbook = (
        db.query(Logbook)
        .filter(Logbook.id == logbook_id, Logbook.student_id == student.id)
        .first()
    )
    if logbook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logbook not found")
    return logbook


def _ensure_editable(logbook: Logbook) -> None:
    if not logbook.is_editable_by_student():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"This logbook is '{logbook.status.value}' and cannot be edited by the student",
        )


@router.get("/student/logbooks/{logbook_id}/entries", response_model=list[LogbookEntryOut])
def list_entries(
    logbook_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[LogbookEntry]:
    """List all entries in one of the student's own logbooks."""
    logbook = _get_own_logbook(logbook_id, student, db)
    return db.query(LogbookEntry).filter(LogbookEntry.logbook_id == logbook.id).all()


@router.post(
    "/student/logbooks/{logbook_id}/entries",
    response_model=LogbookEntryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_entry(
    logbook_id: uuid.UUID,
    body: LogbookEntryCreate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LogbookEntry:
    """Add a new entry to one of the student's own logbooks (draft/rejected only)."""
    logbook = _get_own_logbook(logbook_id, student, db)
    _ensure_editable(logbook)

    entry = LogbookEntry(logbook_id=logbook.id, **body.model_dump())
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.patch("/student/entries/{entry_id}", response_model=LogbookEntryOut)
def update_entry(
    entry_id: uuid.UUID,
    body: LogbookEntryUpdate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LogbookEntry:
    """Update an entry the student owns, only while its logbook remains editable."""
    entry = (
        db.query(LogbookEntry)
        .join(Logbook, Logbook.id == LogbookEntry.logbook_id)
        .filter(LogbookEntry.id == entry_id, Logbook.student_id == student.id)
        .first()
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")

    _ensure_editable(entry.logbook)

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(entry, field, value)

    db.commit()
    db.refresh(entry)
    return entry


@router.delete("/student/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(
    entry_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> None:
    """Delete an entry the student owns, only while its logbook remains editable."""
    entry = (
        db.query(LogbookEntry)
        .join(Logbook, Logbook.id == LogbookEntry.logbook_id)
        .filter(LogbookEntry.id == entry_id, Logbook.student_id == student.id)
        .first()
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")

    _ensure_editable(entry.logbook)

    db.delete(entry)
    db.commit()
