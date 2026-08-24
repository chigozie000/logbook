"""Student routes for viewing their two logbooks and submitting for review."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import select
import logging
from typing import Sequence

from app.database.postgres_db import get_db
from app.dependencies import get_current_student
from app.models.logbook import Logbook, LogbookStatus
from app.models.student import Student
from app.schemas.logbook import LogbookDetailOut, LogbookOut


# instiations
router = APIRouter(prefix="/student/logbooks", tags=["Student — Logbooks"])
logger= logging.getLogger(__name__)


## FUNCTION THAT GETS STUDENTS LOGBOO
def _get_own_logbook(logbook_id: uuid.UUID, student: Student, db: Session) -> Logbook:
    """Fetch a logbook, ensuring it belongs to the current student."""
    try:
        logbook = (
            db.execute(select(Logbook)
            .where(Logbook.id == logbook_id, Logbook.student_id == student.id)
            ).scalar_one_or_none()
        )
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    if logbook is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logbook not found")
    return logbook



#################################3 endpoint that return students logbooks###########################################333
@router.get("", response_model=list[LogbookOut])
def list_my_logbooks(
    request: Request,
    student: Student = Depends(get_current_student), db: Session = Depends(get_db)
) -> Sequence[Logbook]:
    
    """Return the student's school and professional logbooks with their current status."""
    try:
        return db.execute(select(Logbook).where(Logbook.student_id == student.id)).scalars().all()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")



############ endpoint for viewig a logbook of student plus all its entries###################################################
@router.get("/{logbook_id}", response_model=LogbookDetailOut)
def get_my_logbook(
    logbook_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> Logbook:
    """View one of the student's own logbooks, including its entries."""
    return _get_own_logbook(logbook_id, student, db)



####### Endpoint for submiting logbook for review#############################
@router.post("/{logbook_id}/submit", response_model=LogbookOut)
def submit_logbook(
    request: Request,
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
    logger.info("deleted", extra={
        "student": student.full_name,
        "reg_no": student.reg_number,
        "request_id": request.state.request_id
    })
    db.refresh(logbook)
    return logbook
