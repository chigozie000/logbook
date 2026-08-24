"""
Global Supervisor directory routes.

Unlike units/centers, supervisors are shared across every student:
the lookup-by-license-number flow lets a student reuse a supervisor
another student already added, and only falls back to creating a new
record if no match exists.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from redis import Redis
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Sequence
import logging

from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
from app.dependencies import get_current_student
from app.models.student import Student
from app.models.supervisor import Supervisor
from app.schemas.supervisor import SupervisorCreate, SupervisorOut


## instanciation
router = APIRouter(prefix="/supervisors", tags=["Supervisors"])
logger = logging.getLogger(__name__)



### ################3 endpoints that get supervisor by license number
@router.get("", response_model=SupervisorOut | None)
def lookup_supervisor(
    request: Request,
    license_number: str, 
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
    ) -> Supervisor | None:
    """
    Look up a supervisor by license number.

    Returns ``null`` (not a 404) when no match exists, since "not
    found" is an expected, normal outcome here — the client is
    expected to fall through to ``POST /supervisors`` in that case,
    not treat it as an error.
    """
    try:
        supervisor= (
            db.execute(select(Supervisor)
            .where(Supervisor.license_number == license_number, Supervisor.is_active.is_(True))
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

    if not supervisor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No supervisor with such license number try adding the supervisor")
    return supervisor




###v#################### endpoint for adding new supervisor if not existing##########################################
@router.post("", response_model=SupervisorOut, status_code=status.HTTP_201_CREATED)
def create_supervisor(
    request: Request,
    body: SupervisorCreate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
    rd: Redis= Depends(get_redis)
) -> Supervisor:
    """
    Create a new global supervisor record.

    Callers should always attempt ``GET /supervisors?license_number=``
    first; this route rejects an attempt to create a duplicate license
    number outright rather than silently returning the existing row,
    so the client's lookup-then-create flow stays explicit.
    """
    locked=rd.set(f"locked_center_registration:{student.reg_number}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")
    
    try:
        existing = db.execute(select(Supervisor).where(Supervisor.license_number == body.license_number)).scalar_one_or_none()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "request_id": request.state.request_id,
            "reg_no": student.reg_number,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A supervisor with this license number already exists — use it instead of creating a new one",
        )

    try:
        supervisor = Supervisor(created_by_student_id=student.id, **body.model_dump())
        db.add(supervisor)
        db.commit()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "request_id": request.state.request_id,
            "reg_no": student.reg_number,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    db.refresh(supervisor)
    return supervisor
