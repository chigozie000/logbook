"""Institution-side routes for managing the registration whitelist and viewing students."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.exceptions import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Sequence
import logging
from redis import Redis

from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
from app.dependencies import get_current_institution
from app.models.eligible_student import EligibleStudent
from app.models.institution import Institution
from app.models.student import Student
from app.schemas.institution import EligibleStudentCreate, EligibleStudentOut
from app.schemas.student import StudentOut


### instanciations
router = APIRouter(prefix="/institution", tags=["Institution — Students"])
logger=logging.getLogger(__name__)



################################## student white listing endpoint #####################################3
@router.post("/eligible-students", response_model=EligibleStudentOut, status_code=201)
def add_eligible_student(
    request: Request,
    body: EligibleStudentCreate,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
    rd: Redis= Depends(get_redis)
) -> EligibleStudent:
    """Whitelist a student by registration number, ahead of them self-registering."""
    logger.info("white listing  student", extra={
        "instution": institution.name,
        "request_id": request.state.request_id,
        "reg_no": EligibleStudentCreate.reg_number,
        "request_type": "Student Whitelisting"
    })

    locked=rd.set(f"locked_student_registration:{body.reg_number}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")

    try:
        eligible = EligibleStudent(institution_id=institution.id, **body.model_dump())
    except Exception as e:
        logger.debug("white list failed ", extra={
            "instution": institution.name,
            "request_id": request.state.request_id,
            "reg_no": EligibleStudentCreate.reg_number,
            "request_type": "Student Whitelisting",
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occured")
    db.add(eligible)
    db.commit()
    logger.info("white listing  succesful", extra={
        "instution": institution.name,
        "request_id": request.state.request_id,
        "reg_no": EligibleStudentCreate.reg_number,
        "request_type": "Student Whitelisting"
    })
    db.refresh(eligible)
    return eligible




########################### endpoint for getting all eligible student per inst.$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$4
@router.get("/eligible-students", response_model=list[EligibleStudentOut])
def list_eligible_students(
    request: Request,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> Sequence[EligibleStudent]:
    """List all whitelist entries (claimed and unclaimed) for this institution."""
    try:
        eligible_students= db.execute(select(EligibleStudent).where(EligibleStudent.institution_id == institution.id)).scalars().all()
    except Exception as e:
        logger.debug("error occured while getting students", extra={
            "instution": institution.name,
            "request_id": request.state.request_id,
            "reg_no": EligibleStudentCreate.reg_number,
            "request_type": "Student Whitelisting",
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occured")
    return eligible_students



############################3 endpoint for  all registered students in an instution######################33
@router.get("/students", response_model=list[StudentOut])
def list_students(
    request: Request,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> Sequence[Student]:
    """List all registered students under this institution."""
    try:
        return db.execute(select(Student).where(Student.institution_id == institution.id)).scalars().all()
    except Exception as e:
        logger.debug("error occured while getting students", extra={
            "instution": institution.name,
            "request_id": request.state.request_id,
            "reg_no": EligibleStudentCreate.reg_number,
            "request_type": "Student Whitelisting",
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occured")
