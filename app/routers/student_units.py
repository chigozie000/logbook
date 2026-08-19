"""Student routes for managing their reusable Unit list."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_student
from app.models.student import Student
from app.models.unit import Unit
from app.schemas.unit import UnitCreate, UnitOut

router = APIRouter(prefix="/student/units", tags=["Student — Units"])


@router.get("", response_model=list[UnitOut])
def list_units(student: Student = Depends(get_current_student), db: Session = Depends(get_db)) -> list[Unit]:
    """List this student's active units."""
    return db.query(Unit).filter(Unit.student_id == student.id, Unit.is_active.is_(True)).all()


@router.post("", response_model=UnitOut, status_code=201)
def create_unit(
    body: UnitCreate, student: Student = Depends(get_current_student), db: Session = Depends(get_db)
) -> Unit:
    """Create a new reusable unit for this student."""
    unit = Unit(student_id=student.id, name=body.name)
    db.add(unit)
    db.commit()
    db.refresh(unit)
    return unit
