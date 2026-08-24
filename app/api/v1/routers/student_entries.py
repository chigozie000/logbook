"""
Student routes for creating, updating, and deleting logbook entries.

Every write here is gated on ``Logbook.is_editable_by_student()`` —
draft or rejected only. Once a logbook is pending_review or locked,
these routes refuse the change; corrections after lock go exclusively
through the institution's ``PATCH /institution/logbooks/{id}/entries/{entry_id}``.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status, Request
from redis import Redis
from sqlalchemy.orm import Session
from sqlalchemy import select
import logging
from typing import Sequence

from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
from app.dependencies import get_current_student
from app.models.logbook import Logbook
from app.models.logbook_entry import LogbookEntry
from app.models.student import Student
from app.schemas.logbook_entry import LogbookEntryCreate, LogbookEntryOut, LogbookEntryUpdate


# instanciations
router = APIRouter(tags=["Student — Logbook Entries"])
logger= logging.getLogger(__name__)


### function that gets dtudents logbook
def _get_own_logbook(logbook_id: uuid.UUID, student: Student, db: Session) -> Logbook:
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


### function that ensure field is editable
# check is_editable_by_student attribute of loogbook table
def _ensure_editable(logbook: Logbook) -> None:
    if not logbook.is_editable_by_student():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"This logbook is '{logbook.status.value}' and cannot be edited by the student",
        )



#################################### endpoint for listing all entries in one of students logbook#######################3
@router.get("/student/logbooks/{logbook_id}/entries", response_model=list[LogbookEntryOut])
def list_entries(
    request: Request,
    logbook_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> Sequence[LogbookEntry]:
    """List all entries in one of the student's own logbooks."""
    logbook = _get_own_logbook(logbook_id, student, db)
    try:
        return db.execute(select(LogbookEntry).where(LogbookEntry.logbook_id == logbook.id)).scalars().all()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "request_id": request.state.request_id,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")



#######################33 endpoint for adding new entries in database$##########################################3
@router.post(
    "/student/logbooks/{logbook_id}/entries",
    response_model=LogbookEntryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_entry(
    request: Request,
    logbook_id: uuid.UUID,
    body: LogbookEntryCreate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
    rd: Redis= Depends(get_redis)
) -> LogbookEntry:
    
    """Add a new entry to one of the student's own logbooks (draft/rejected only)."""

    locked=rd.set(f"locked_center_registration:{student.reg_number}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")

    logbook = _get_own_logbook(logbook_id, student, db)
    _ensure_editable(logbook)

    try:
        entry = LogbookEntry(logbook_id=logbook.id, **body.model_dump())
        db.add(entry)
        db.commit()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "request_id": request.state.request_id,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    db.refresh(entry)
    return entry


####################### endpoint for updating an entry ######################################################3
@router.patch("/student/entries/{entry_id}", response_model=LogbookEntryOut)
def update_entry(
    request: Request,
    entry_id: uuid.UUID,
    body: LogbookEntryUpdate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
    rd: Redis= Depends(get_redis)
) -> LogbookEntry:
    
    """Update an entry the student owns, only while its logbook remains editable."""

    locked=rd.set(f"locked_center_registration:{student.reg_number}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")
    

    entry = (
        db.execute(select(LogbookEntry)
        .join(Logbook, Logbook.id == LogbookEntry.logbook_id)
        .filter(LogbookEntry.id == entry_id, Logbook.student_id == student.id)
        ).scalar_one_or_none()
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")

    _ensure_editable(entry.logbook)

    try:
        for field, value in body.model_dump(exclude_unset=True).items():
            setattr(entry, field, value)

        db.commit()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "request_id": request.state.request_id,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    
    db.refresh(entry)
    return entry






########################### endpoint for deleting entries##########################################
#### only delets, when logbook is editable
@router.delete("/student/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(
    request: Request,
    entry_id: uuid.UUID,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> None:
    
    """Delete an entry the student owns, only while its logbook remains editable."""
    try:
        entry = (
            db.execute(select(LogbookEntry)
            .join(Logbook, Logbook.id == LogbookEntry.logbook_id)
            .where(LogbookEntry.id == entry_id, Logbook.student_id == student.id)
            ).scalar_one_or_none()
        )
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "request_id": request.state.request_id,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")

    _ensure_editable(entry.logbook)

    db.delete(entry)
    logger.info("deleted", extra={
        "student": student.full_name,
        "reg_no": student.reg_number,
        "request_id": request.state.request_id,
        "entry": entry_id
    })
    db.commit()
