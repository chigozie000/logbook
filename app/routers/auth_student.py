"""
Student authentication: two-step registration, login, and token refresh.

Registration flow
------------------
1. ``POST /auth/student/verify-reg-number`` — the applicant submits
   registration number + first/last name + date of birth. The system
   checks these against an *unclaimed* ``EligibleStudent`` whitelist
   row added in advance by their institution. Checking several fields
   together (not just reg_number) meaningfully reduces impersonation
   risk.
2. ``POST /auth/student/register`` — only callable with a valid,
   still-unclaimed ``eligible_student_id`` from step 1. Sets the
   student's email and password, creates the ``Student`` row, and
   flips the whitelist entry to claimed so it cannot be reused.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import LOGIN_RATE_LIMIT, REG_NUMBER_CHECK_RATE_LIMIT, limiter
from app.database import get_db
from app.models.eligible_student import EligibleStudent
from app.models.logbook import Logbook, LogbookType
from app.models.student import Student
from app.schemas.auth import LoginRequest, TokenPair
from app.schemas.student import (
    RegNumberVerifyRequest,
    RegNumberVerifyResponse,
    StudentOut,
    StudentRegisterRequest,
)
from app.services.jwt_service import Role, create_access_token, create_refresh_token
from app.services.password_service import hash_password, verify_password

router = APIRouter(prefix="/auth/student", tags=["Student Auth"])


@router.post("/verify-reg-number", response_model=RegNumberVerifyResponse)
@limiter.limit(REG_NUMBER_CHECK_RATE_LIMIT)
def verify_reg_number(
    request: Request, body: RegNumberVerifyRequest, db: Session = Depends(get_db)
) -> RegNumberVerifyResponse:
    """
    Step 1 of registration: check the applicant against the whitelist.

    Deliberately returns only a boolean plus an opaque id on success —
    never echoes back whitelist details — so this endpoint cannot be
    used to harvest identity information about students who did not
    submit it themselves.
    """
    eligible = (
        db.query(EligibleStudent)
        .filter(
            EligibleStudent.institution_id == body.institution_id,
            EligibleStudent.reg_number == body.reg_number,
            EligibleStudent.first_name == body.first_name,
            EligibleStudent.last_name == body.last_name,
            EligibleStudent.date_of_birth == body.date_of_birth,
            EligibleStudent.is_claimed.is_(False),
        )
        .first()
    )

    if eligible is None:
        return RegNumberVerifyResponse(eligible=False)

    return RegNumberVerifyResponse(eligible=True, eligible_student_id=eligible.id)


@router.post("/register", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def register_student(body: StudentRegisterRequest, db: Session = Depends(get_db)) -> Student:
    """Step 2 of registration: set credentials and create the Student account."""
    eligible = (
        db.query(EligibleStudent)
        .filter(EligibleStudent.id == body.eligible_student_id, EligibleStudent.is_claimed.is_(False))
        .first()
    )
    if eligible is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No matching unclaimed registration found. Complete verify-reg-number first.",
        )

    existing_email = (
        db.query(Student)
        .filter(Student.institution_id == eligible.institution_id, Student.email == body.email)
        .first()
    )
    if existing_email:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use at this institution")

    full_name_parts = [eligible.first_name, eligible.middle_name, eligible.last_name, eligible.other_name]
    full_name = " ".join(part for part in full_name_parts if part)

    student = Student(
        institution_id=eligible.institution_id,
        eligible_student_id=eligible.id,
        reg_number=eligible.reg_number,
        full_name=full_name,
        email=body.email,
        password_hash=hash_password(body.password),
    )
    db.add(student)
    eligible.is_claimed = True

    # Every student gets exactly one school logbook and one professional
    # logbook, created empty in draft status at registration time.
    db.add(Logbook(student=student, logbook_type=LogbookType.SCHOOL))
    db.add(Logbook(student=student, logbook_type=LogbookType.PROFESSIONAL))

    db.commit()
    db.refresh(student)
    return student


@router.post("/login", response_model=TokenPair)
@limiter.limit(LOGIN_RATE_LIMIT)
def login_student(request: Request, body: LoginRequest, db: Session = Depends(get_db)) -> TokenPair:
    """
    Authenticate a student and issue an access + refresh token pair.

    Note: since ``email`` is only guaranteed unique *within* an
    institution (not globally), a production login form should also
    collect the institution so this lookup can be scoped precisely.
    For the MVP this takes the first matching, active account.
    """
    student = db.query(Student).filter(Student.email == body.email).first()
    if student is None or not student.is_active or not verify_password(body.password, student.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    return TokenPair(
        access_token=create_access_token(student.id, Role.STUDENT, student.institution_id),
        refresh_token=create_refresh_token(student.id, Role.STUDENT, student.institution_id),
    )
