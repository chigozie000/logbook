"""Student routes for managing their reusable Clinical Center list."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.exceptions import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
import logging
from typing import Sequence
from redis import Redis

from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
from app.dependencies import get_current_student
from app.models.clinical_center import ClinicalCenter
from app.models.student import Student
from app.schemas.clinical_center import ClinicalCenterCreate, ClinicalCenterOut


# instanciations
router = APIRouter(prefix="/student/centers", tags=["Student — Clinical Centers"])
logger= logging.getLogger(__name__)



#######333 endpoint for students  centers list###########################################3
@router.get("", response_model=list[ClinicalCenterOut])
def list_centers(
    request: Request,
    student: Student = Depends(get_current_student), db: Session = Depends(get_db)
) -> Sequence[ClinicalCenter]:
    """List this student's active clinical centers."""

    try:
        centers= (
            db.execute(
                select(ClinicalCenter)
            .where(ClinicalCenter.student_id == student.id, ClinicalCenter.is_active.is_(True))
            ).scalars().all()
        )
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "request_id": request.state.request_id,
            "reg_no": student.reg_number,
            "request_id": request.state.request_id,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="an error occured")
    return centers




#################### endpoint for registering or adding center per student ###################################3
@router.post("", response_model=ClinicalCenterOut, status_code=201)
def create_center(
    request: Request,
    body: ClinicalCenterCreate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
    rd: Redis= Depends(get_redis)
) -> ClinicalCenter:
    """
    Create a new clinical center for this student.

    No deduplication is attempted against other students' centers —
    facility registration numbers are inconsistent across Nigerian
    states/local governments, so each student's list is independent by design.
    """

    locked=rd.set(f"locked_center_registration:{student.reg_number}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")

    try:
        center = ClinicalCenter(student_id=student.id, **body.model_dump())
        db.add(center)
        db.commit()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "request_id": request.state.request_id,
            "reg_no": student.reg_number,
            "request_id": request.state.request_id,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="an error occured")
    db.refresh(center)
    return center
