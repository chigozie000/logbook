"""
Global Supervisor directory routes.

Unlike units/centers, supervisors are shared across every student:
the lookup-by-license-number flow lets a student reuse a supervisor
another student already added, and only falls back to creating a new
record if no match exists.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_student
from app.models.student import Student
from app.models.supervisor import Supervisor
from app.schemas.supervisor import SupervisorCreate, SupervisorOut

router = APIRouter(prefix="/supervisors", tags=["Supervisors"])


@router.get("", response_model=SupervisorOut | None)
def lookup_supervisor(license_number: str, db: Session = Depends(get_db)) -> Supervisor | None:
    """
    Look up a supervisor by license number.

    Returns ``null`` (not a 404) when no match exists, since "not
    found" is an expected, normal outcome here — the client is
    expected to fall through to ``POST /supervisors`` in that case,
    not treat it as an error.
    """
    return (
        db.query(Supervisor)
        .filter(Supervisor.license_number == license_number, Supervisor.is_active.is_(True))
        .first()
    )


@router.post("", response_model=SupervisorOut, status_code=status.HTTP_201_CREATED)
def create_supervisor(
    body: SupervisorCreate,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> Supervisor:
    """
    Create a new global supervisor record.

    Callers should always attempt ``GET /supervisors?license_number=``
    first; this route rejects an attempt to create a duplicate license
    number outright rather than silently returning the existing row,
    so the client's lookup-then-create flow stays explicit.
    """
    existing = db.query(Supervisor).filter(Supervisor.license_number == body.license_number).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A supervisor with this license number already exists — use it instead of creating a new one",
        )

    supervisor = Supervisor(created_by_student_id=student.id, **body.model_dump())
    db.add(supervisor)
    db.commit()
    db.refresh(supervisor)
    return supervisor
