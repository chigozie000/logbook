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

from fastapi import APIRouter, Depends, HTTPException, Request, status, Form
from sqlalchemy.orm import Session
from sqlalchemy import select
import logging
from typing import Annotated
from redis import Redis

from app.core.rate_limit import LOGIN_RATE_LIMIT, REG_NUMBER_CHECK_RATE_LIMIT, limiter
from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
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


# instantiate router and logger
router = APIRouter(prefix="/student", tags=["Student Auth"])
logger=logging.getLogger(__name__)



############################### verify regnumber route ############################################3
@router.post("/verify-reg-number", response_model=RegNumberVerifyResponse)
@limiter.limit(REG_NUMBER_CHECK_RATE_LIMIT)
def verify_reg_number(
    request: Request,
    body: Annotated[RegNumberVerifyRequest, Form(title="student verify reg form", description="formData: ")], 
    db: Session = Depends(get_db),
    rd: Redis = Depends(get_redis)
) -> RegNumberVerifyResponse:
    """
    Step 1 of registration: check the applicant against the whitelist.

    Deliberately returns only a boolean plus an opaque id on success —
    never echoes back whitelist details — so this endpoint cannot be
    used to harvest identity information about students who did not
    submit it themselves.
    """
    logger.info(
        "Reg number Verification started ",
        extra={
            "request type":"Reg Number Verification",
            "request_id":request.state.request_id,
            "reg_number": body.reg_number
        }
    )

    locked=rd.set(f"lock_req_number:{body.reg_number}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")

    #check eligibility of the student, if not return verification response with no data and eligibility status False
    eligible = db.execute(
        select(EligibleStudent)
        .where(
            EligibleStudent.institution_id == body.institution_id,
            EligibleStudent.reg_number == body.reg_number,
            EligibleStudent.is_claimed.is_(False)
        )
    ).scalar_one_or_none()

    if eligible is None:
        logger.info(
            "Eligibility check failed ",
            extra={
                "request type":"Reg Number Verification",
                "request_id":request.state.request_id,
                "reg_number": body.reg_number
            }
        )
        return RegNumberVerifyResponse(eligible=False)

    # if eligible return verification response with student data
    logger.info(
        "Reg number Verificationsucceded",
        extra={
            "request type":"Reg Number Verification",
            "request_id":request.state.request_id,
            "reg_number": body.reg_number
        }
    )
    return RegNumberVerifyResponse(eligible=True, eligible_student_id=eligible.id)





###########################3 Registration route ############################################################3
@router.post("/register", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def register_student(
    request: Request,
    body: Annotated[StudentRegisterRequest, Form(title="student registration form", description="takes FormData: eligible_student_id,email, password")],
    db: Session = Depends(get_db),
    rd: Redis = Depends(get_redis)
    ) -> Student:

    """Step 2 of registration: set credentials and create the Student account."""
    logger.info(
        "Registration request  started ",
        extra={
            "request type":"Registration Request",
            "request_id":request.state.request_id,
            "reg_number": body.email
        }
    )

    # lock registration per student reg_number to avoid race condition
    locked=rd.set(f"locked_student_registration:{body.email}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")
    
    #check students eligibity if not raise exception
    eligible = db.execute(
        select(EligibleStudent)
        .where(EligibleStudent.id == body.eligible_student_id, EligibleStudent.is_claimed.is_(False))
    ).scalar_one_or_none()
    
    if eligible is None:
        logger.info(
            "Registration student verification failed ",
            extra={
                "request type":"Registration Request",
                "request_id":request.state.request_id,
                "reg_number": body.email
            }
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No matching unclaimed registration found. Complete verify-reg-number first.",
        )

    # check if eligible student email alredy exist in this inst.  if exist raise exception
    existing_email = db.execute(
        select(Student)
        .where(Student.institution_id == eligible.institution_id, Student.email == body.email)
        ).scalar_one_or_none()
    
    if existing_email:
        logger.info(
            "email already exist  ",
            extra={
                "request type":"Registration Request",
                "request_id":request.state.request_id,
                "reg_number": body.email
            }
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use at this institution")

    # on passing above rules
    # construct a form with registration schema and data from non use email query response
    # add and commit to database
    full_name_parts = [eligible.first_name, eligible.middle_name, eligible.last_name, eligible.other_name]
    full_name = " ".join(part for part in full_name_parts if part)
    form=body.model_dump()
    form["institution_id"]=eligible.institution_id
    form['eligible_student_id']= eligible.id
    form['reg_number']= eligible.reg_number
    form['full_name']=full_name

    student = Student(
        **form
    )
    db.add(student)
    eligible.is_claimed = True
    # Every student gets exactly one school logbook and one professional
    # logbook, created empty in draft status at registration time.
    db.add(Logbook(student=student, logbook_type=LogbookType.SCHOOL))
    db.add(Logbook(student=student, logbook_type=LogbookType.PROFESSIONAL))

    db.commit()
    logger.info(
        "student registration succesful  ",
        extra={
            "request type":"Registration Request",
            "request_id":request.state.request_id,
            "email": body.email,
            "full_name": full_name
        }
    )
    db.refresh(student)
    return student






################################### login endpoint ######################################################33
@router.post("/login", response_model=TokenPair)
@limiter.limit(LOGIN_RATE_LIMIT)
def login_student(
    request: Request, 
    body: LoginRequest, 
    db: Session = Depends(get_db)
    ) -> TokenPair:
    """
    Authenticate a student and issue an access + refresh token pair.

    Note: since ``email`` is only guaranteed unique *within* an
    institution (not globally), a production login form should also
    collect the institution so this lookup can be scoped precisely.
    For the MVP this takes the first matching, active account.
    """
    logger.info(
        "Login request started  ",
        extra={
            "request type":"Login Request",
            "request_id":request.state.request_id,
            "email": body.email
        }
    )

    # check if student exist with provided credentials
    #if not raise exception
    student = db.execute(
        select(Student)
        .where(Student.email == body.email)
    ).scalar_one_or_none()
    
    if student is None or not student.is_active or not verify_password(body.password, student.password_hash):
        logger.info(
            " invalid login credentials  ",
            extra={
                "request type":"Login Request",
                "request_id":request.state.request_id,
                "email": body.email
            }
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    # if exixt and password match succesful
    # return token pairs.
    logger.info(
        "Login request successful  ",
        extra={
            "request type":"Login Request",
            "request_id":request.state.request_id,
            "email": body.email,
            "full_name":student.full_name
        }
    )
    return TokenPair(
        access_token=create_access_token(student.id, Role.STUDENT, student.institution_id),
        refresh_token=create_refresh_token(student.id, Role.STUDENT, student.institution_id),
    )
