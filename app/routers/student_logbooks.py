"""Student routes for viewing their two logbooks and submitting for review."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_student
from app.models.logbook import Logbook, LogbookStatus
from app.models.student import Student
from app.schemas.logbook import LogbookDetailOut, LogbookOut

router = APIRouter(prefix="/student/logbooks", tags=["Student — Logbooks"])


def _get_own_logbook(logbook_id: uuid.UUID, student: Student, db: Session) -> Logbook:
    """Fetch a logbook, ensuring it belongs to the current student."""
    logbook = (
        db.query(Logbook)
        .filter(Logbook.id == logbook_id, Logbook.student_id == student.id)
        .first()
    )
    if logbook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logbook not found")
    return logbook


@router.get("", response_model=list[LogbookOut])
def list_my_logbooks(
    student: Student = Depends(get_current_student), db: Session = Depends(get_db)
) -> list[Logbook]:
    """Return the student's school and professional logbooks with their current status."""
    return db.query(Logbook).filter(Logbook.student_id == student.id).all()


@router.get("/{logbook_id}", response_model=LogbookDetailOut)
def get_my_logbook(
    logbook_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> Logbook:
    """View one of the student's own logbooks, including its entries."""
    return _get_own_logbook(logbook_id, student, db)


@router.post("/{logbook_id}/submit", response_model=LogbookOut)
def submit_logbook(
    logbook_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> Logbook:
    """
    Submit a logbook for institution review.

    Only valid from DRAFT or REJECTED (a resubmission after
    corrections). Once submitted, the student can no longer edit
    entries until the institution either rejects it again or locks it.
    """
    logbook = _get_own_logbook(logbook_id, student, db)

    if logbook.status not in (LogbookStatus.DRAFT, LogbookStatus.REJECTED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot submit a logbook with status '{logbook.status.value}'",
        )

    logbook.status = LogbookStatus.PENDING_REVIEW
    db.commit()
    db.refresh(logbook)
    return logbook
