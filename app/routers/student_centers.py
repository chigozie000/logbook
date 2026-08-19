"""Student routes for managing their reusable Clinical Center list."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_student
from app.models.clinical_center import ClinicalCenter
from app.models.student import Student
from app.schemas.clinical_center import ClinicalCenterCreate, ClinicalCenterOut

router = APIRouter(prefix="/student/centers", tags=["Student — Clinical Centers"])


@router.get("", response_model=list[ClinicalCenterOut])
def list_centers(
    student: Student = Depends(get_current_student), db: Session = Depends(get_db)
) -> list[ClinicalCenter]:
    """List this student's active clinical centers."""
    return (
        db.query(ClinicalCenter)
        .filter(ClinicalCenter.student_id == student.id, ClinicalCenter.is_active.is_(True))
        .all()
    )


@router.post("", response_model=ClinicalCenterOut, status_code=201)
def create_center(
    body: ClinicalCenterCreate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> ClinicalCenter:
    """
    Create a new clinical center for this student.

    No deduplication is attempted against other students' centers —
    facility registration numbers are inconsistent across Nigerian
    states/local governments, so each student's list is independent by design.
    """
    center = ClinicalCenter(student_id=student.id, **body.model_dump())
    db.add(center)
    db.commit()
    db.refresh(center)
    return center
