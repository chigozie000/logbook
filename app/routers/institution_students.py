"""Institution-side routes for managing the registration whitelist and viewing students."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_institution
from app.models.eligible_student import EligibleStudent
from app.models.institution import Institution
from app.models.student import Student
from app.schemas.institution import EligibleStudentCreate, EligibleStudentOut
from app.schemas.student import StudentOut

router = APIRouter(prefix="/institution", tags=["Institution — Students"])


@router.post("/eligible-students", response_model=EligibleStudentOut, status_code=201)
def add_eligible_student(
    body: EligibleStudentCreate,
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> EligibleStudent:
    """Whitelist a student by registration number, ahead of them self-registering."""
    eligible = EligibleStudent(institution_id=institution.id, **body.model_dump())
    db.add(eligible)
    db.commit()
    db.refresh(eligible)
    return eligible


@router.get("/eligible-students", response_model=list[EligibleStudentOut])
def list_eligible_students(
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> list[EligibleStudent]:
    """List all whitelist entries (claimed and unclaimed) for this institution."""
    return db.query(EligibleStudent).filter(EligibleStudent.institution_id == institution.id).all()


@router.get("/students", response_model=list[StudentOut])
def list_students(
    institution: Institution = Depends(get_current_institution),
    db: Session = Depends(get_db),
) -> list[Student]:
    """List all registered students under this institution."""
    return db.query(Student).filter(Student.institution_id == institution.id).all()
