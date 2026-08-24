"""Student routes for managing their reusable Unit list."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.exceptions import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Sequence
import logging
from redis import Redis

from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
from app.dependencies import get_current_student
from app.models.student import Student
from app.models.unit import Unit
from app.schemas.unit import UnitCreate, UnitOut


## instantiation
router = APIRouter(prefix="/student/units", tags=["Student — Units"])
logger= logging.getLogger(__name__)



################ endpoint listing all students active units ############################################################################3
@router.get("", response_model=list[UnitOut])
def list_units(
    request: Request,
    student: Student = Depends(get_current_student), 
    db: Session = Depends(get_db)
    ) -> Sequence[Unit]:
    """List this student's active units."""
    try:
        return db.execute(select(Unit).where(Unit.student_id == student.id, Unit.is_active.is_(True))).scalars().all()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
        


###########################333 endpoint that creates new unit##################################33
@router.post("", response_model=UnitOut, status_code=201)
def create_unit(
    request: Request,
    body: UnitCreate, 
    student: Student = Depends(get_current_student), 
    db: Session = Depends(get_db),
    rd: Redis= Depends(get_redis) 
) -> Unit:
    """Create a new reusable unit for this student."""
    locked=rd.set(f"locked_center_registration:{student.reg_number}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")
    
    try:
        unit = Unit(student_id=student.id, name=body.name)
        db.add(unit)
        db.commit()
    except Exception as e:
        logger.debug("a problem occured", extra={
            "student": student.full_name,
            "reg_no": student.reg_number,
            "reason": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    db.refresh(unit)
    return unit
