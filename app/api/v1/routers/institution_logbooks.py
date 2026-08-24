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

from urllib import request
import uuid
from datetime import datetime, timezone
from typing import Sequence

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import select
import logging
from redis import Redis

from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
from app.dependencies import get_current_institution
from app.models.institution import Institution
from app.models.logbook import Logbook, LogbookStatus
from app.models.logbook_entry import LogbookEntry
from app.models.student import Student
from app.schemas.logbook import LogbookDetailOut, LogbookOut, LogbookRejectRequest
from app.schemas.logbook_entry import LogbookEntryOut, LogbookEntryUpdate
from app.services.email_service import send_logbook_rejected_email
from app.services.hmac_service import seal_logbook

## instanciate app, logger
router = APIRouter(prefix="/institution/logbooks", tags=["Institution — Logbook Review"])
logger = logging.getLogger(__name__)



#### function for getting inst. owned logbooks
def _get_owned_logbook(logbook_id: uuid.UUID, institution: Institution, db: Session) -> Logbook:
    """Fetch a logbook, ensuring it belongs to a student of this institution."""
    logger.info(
        " searching for logbook  ",
        extra={
            "request type":"Logbook Request",
            "logbook_id": logbook_id,
            "email": institution.email
        }
    )
    logbook = db.execute(select(Logbook)
        .join(Student, Student.id == Logbook.student_id)
        .where(Logbook.id == logbook_id, Student.institution_id == institution.id)
        ).scalar_one_or_none()
    
    if logbook is None:
        logger.info(
            " logbook not found  ",
            extra={
                "request type":"Logbook Request",
                "logbook_id": logbook_id,
                "email": institution.email
            }
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logbook not found")
    return logbook



########################################### endpoint for instutions logbooks############################
@router.get("", response_model=list[LogbookOut])
def list_logbooks(
    request: Request,
    status_filter: LogbookStatus | None = None,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> Sequence[Logbook]:
    
    """List logbooks belonging to this institution's students, optionally filtered by status."""
    logger.info(
        " looking for instutions logbook  ",
        extra={
            "request type":"Logbook Request",
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    # check all logbook linked to the instution and return them or [ ] if no one added yet
    stmt = (select(Logbook)
        .join(Student, Student.id == Logbook.student_id)
        .where(Student.institution_id == institution.id)
    )
    query=db.execute(stmt).scalars()
    ## if status filter applied run statement otherwise pass
    if status_filter is not None:
        query = db.execute(stmt.where(Logbook.status == status_filter)).scalars()

    logger.info(
        "logbook record query succesful  ",
        extra={
            "request type":"Logbook Request",
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    return query.all()




#$$$$$$$$$$$$$$$$$$$$$4 endpoint for querying by logbook id ###########################################3333
@router.get("/{logbook_id}", response_model=LogbookDetailOut)
def get_logbook(
    request: Request,
    logbook_id: uuid.UUID,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> Logbook:
    """View a single logbook and all of its entries."""
    logger.info(
        " viewing single logbook and its entries  ",
        extra={
            "request type":"Logbook Request",
            "logbook_id": logbook_id,
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    return _get_owned_logbook(logbook_id, institution, db)



#3################################  endpoint for approving a logbook #############################################333
@router.post("/{logbook_id}/approve", response_model=LogbookOut)
def approve_logbook(
    request: Request,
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
    logger.info(
        "approving logbook and locking it",
        extra={
            "request type":"Logbook Approval",
            "logbook_id": logbook_id,
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    # get the instution owned id and also the logbook id 
    logbook = _get_owned_logbook(logbook_id, institution, db)

    #approving tyhe logbook, locking and sealing it
    now = datetime.now(timezone.utc)
    logbook.status = LogbookStatus.LOCKED
    logbook.reviewed_by_institution_id = institution.id
    logbook.reviewed_at = now
    logbook.locked_at = now
    logbook.rejection_reason = None

    logger.info(
        " sealing the logbook  ",
        extra={
            "request type":"Logbook Approvalt",
            "logbook_id": logbook_id,
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    entries = db.execute(select(LogbookEntry).filter(LogbookEntry.logbook_id == logbook.id)).scalars().all()
    logbook.integrity_hash = seal_logbook(logbook, entries)

    logger.info(
        "logbook approved  ",
        extra={
            "request type":"Logbook Approval",
            "logbook_id": logbook_id,
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    db.commit()
    db.refresh(logbook)
    return logbook




################################# rejecting log book endpoint ###############################################
@router.post("/{logbook_id}/reject", response_model=LogbookOut)
def reject_logbook(
    request: Request,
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
    logger.info(
        "rejecting a logbook  ",
        extra={
            "request type":"Logbook Rejection",
            "logbook_id": logbook_id,
            "request_id":request.state.request_id,
            "email": institution.email,
            "reason": body.reason
        }
    )
    # get the logbook
    logbook = _get_owned_logbook(logbook_id, institution, db)

    ## reject and update status
    logbook.status = LogbookStatus.REJECTED
    logbook.rejection_reason = body.reason
    logbook.reviewed_by_institution_id = institution.id
    logbook.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(logbook)

    logger.info(
        " rejection complete. Noticifying the student via email  ",
        extra={
            "request type":"Logbook Request",
            "logbook_id": logbook_id,
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    student = db.execute(select(Student).filter(Student.id == logbook.student_id)).scalar_one_or_none()
    if not student or student is None:
        return logbook
    
    send_logbook_rejected_email(student.email, logbook.logbook_type.value, body.reason)

    return logbook





## ################################## endpoint for updating entry ##############################################################
@router.patch("/{logbook_id}/entries/{entry_id}", response_model=LogbookEntryOut)
def update_locked_entry(
    request:Request,
    logbook_id: uuid.UUID,
    entry_id: uuid.UUID,
    body: LogbookEntryUpdate,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
    rd: Redis = Depends(get_redis)
) -> LogbookEntry:
    """
    Correct an entry on a logbook that has already been locked.

    This is the *only* route in the system that can modify a locked
    logbook's data. Every call recomputes and overwrites
    ``integrity_hash`` so verification always reflects this corrected,
    still-institution-approved state.
    """
    logger.info(
        " updating an entry  ",
        extra={
            "request type":"Update Entry",
            "logbook_id": logbook_id,
            "entry_id": entry_id,
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )

    # lock registration per student reg_number to avoid race condition
    locked=rd.set(f"lock_entries:{entry_id}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")

    # get the logbook
    logbook = _get_owned_logbook(logbook_id, institution, db)
    if logbook.status != LogbookStatus.LOCKED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only entries on a locked logbook are edited through this route",
        )
    #updating esxisting entry
    entry = db.execute(
        select(LogbookEntry)
        .where(LogbookEntry.id == entry_id, LogbookEntry.logbook_id == logbook.id)
        ).scalar_one_or_none()

    if entry is None:
        logger.info(
            " entry does not exist  ",
            extra={
                "request type":"Updating Entry",
                "logbook_id": logbook_id,
                "entry_id": entry_id,
                "request_id":request.state.request_id,
                "email": institution.email,
            }
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Entry not found")

    ##updating the record
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(entry, field, value)

    db.flush()  # ensure the updated entry is reflected before re-sealing

    # sealing the logbook
    all_entries = db.execute(select(LogbookEntry).where(LogbookEntry.logbook_id == logbook.id)).scalars().all()
    logbook.integrity_hash = seal_logbook(logbook, all_entries)

    db.commit()
    logger.info(
        "record update succesful  ",
        extra={
            "request type":"Update Entry",
            "logbook_id": logbook_id,
            "entry_id": entry_id,
            "request_id":request.state.request_id,
            "email": institution.email,
        }
    )
    db.refresh(entry)
    return entry
