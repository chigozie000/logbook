"""
Institution authentication: registration (bootstrap) and login.

Institutions are the system's trust anchor, so in a production
deployment ``register`` would typically be gated behind manual vetting
(e.g. an internal admin tool) rather than left open to the public
internet. It is included here as a straightforward endpoint so the
MVP is fully runnable end-to-end; tightening its exposure is a
Section-8 (security hardening) follow-up, not a schema change.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status, Form
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import select
import logging
from typing import Annotated, Sequence
from redis import Redis

from app.core.rate_limit import LOGIN_RATE_LIMIT, limiter
from app.database.postgres_db import get_db
from app.database.redis_db import get_redis
from app.models.institution import Institution
from app.config import get_settings
from app.schemas.auth import LoginRequest, TokenPair
from app.schemas.institution import InstitutionOut, InstitutionIn
from app.services.password_service import hash_password, verify_password
from app.services.jwt_service import Role, create_access_token, create_refresh_token
from app.services.secret_service import generate_secrete

router = APIRouter(prefix="/institution", tags=["Institution Auth"])
logger = logging.getLogger(__name__)
settings=get_settings()




############################333 endpoint listing all instutions#################################3
@router.get("", description="endpoint listing all instutions(publick)", response_model=list[InstitutionOut])
def list_instution(
    request: Request,
    inst_filter: str | None= None,
    db: Session = Depends(get_db)
    )-> Sequence[Institution]:
    """_list all registered instutions useful in user reg number verification and registration_

    Args:
        request (Request): _http request_

    Returns:
        _list_: _list of instutions_
    """
    try:
        stmt= (
            select(Institution, Institution.id, Institution.name)
        )
        if inst_filter:
            instutions= db.execute(stmt.where(Institution.name.ilike(f"{inst_filter}%"))).scalars()
        else:
            instutions= db.execute(stmt).scalars()
    except Exception as e:
        logger.debug("an error occured", extra={
            "error": e
        })
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occoured")
    
    return instutions.all()





################################### instution registration endpoint ##############################################
@router.post("/register", response_model=InstitutionOut, status_code=status.HTTP_201_CREATED)
def register_institution(
    req:Request, 
    data: Annotated[InstitutionIn, Form(title="instution registration form", description="takes FormData: name, email, password")], 
    db: Session = Depends(get_db),
    rd: Redis = Depends(get_redis)
) -> Institution:
    """Create a new institution account. See module docstring re: production gating."""
    # log request reception
    logger.info(
        "instution registration request recived",
        extra={
            "request type":"Instution Registration",
            "request_id":req.state.request_id,
            "instution": data.name,
            "email": data.email
        }
    )

    # convert pydantic to python dict and store as form and lock redis such that only one request can be processed at a time
    form= data.model_dump()

    locked=rd.set(f"instution_registration_lock:{data.email}", "locked", ex=5, nx=True)
    if not locked:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Request already in progress. Please try again shortly.")

    # check if inst. exist, if yes raise exception otherwise pass
    existing = db.execute(select(Institution).where(Institution.email == form['email'])).scalar_one_or_none()
    if existing:
        # log the event befor exception
        logger.info(
            "Instution already exist",
            extra={
                "request type":"Instution Registration",
                "request_id":req.state.request_id,
                "instution": data.name,
                "email": data.email
            }
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Look like instution exist")

    # register new inst. if pass above rule
    logger.info(
        "adding instution to databse",
        extra={
            "request type":"Instution Registration",
            "request_id":req.state.request_id,
            "instution": data.name,
            "email": data.email
        }
    )
    hashed=hash_password(data.password)
    form.pop("password")
    form['password_hash']=hashed
    institution = Institution(**form)
    db.add(institution)
    db.commit()
    logger.info(
        "instution added succesfully",
        extra={
            "request type":"Instution Registration",
            "request_id":req.state.request_id,
            "instution": data.name,
            "email": data.email
        }
    )
    db.refresh(institution)
    logger.info(
        "instution registration request completed",
        extra={
            "request type":"Instution Registration",
            "request_id":req.state.request_id,
            "instution": data.name,
            "email": data.email
        }
    )
    return institution



################################# Instution  login endpoint #####################################################
@router.post("/login", response_model=TokenPair)
@limiter.limit(LOGIN_RATE_LIMIT)
def login_institution(
    request: Request, 
    data: Annotated[LoginRequest, Form(title="login form", description="takes FormData: email, password")], 
    db: Session = Depends(get_db)
) -> JSONResponse:
    """Authenticate an institution and issue an access + refresh token pair."""
    #log request reception
    logger.info(
        "instution login request recived",
        extra={
            "request type":"Instution Login",
            "request_id":request.state.request_id,
            "instution": data.email,
            "email": data.email
        }
    )

    # authenticate instution if not auth. raise exception
    institution = db.execute(select(Institution).where(Institution.email == data.email)).scalar_one_or_none()
    if institution is None or not institution.is_active or not verify_password(
        data.password, institution.password_hash):
        logger.info(
                "instution not found or does not exist",
                extra={
                    "request type":"Instution Login",
                    "request_id":request.state.request_id,
                    "instution": data.email,
                    "email": data.email
                }
            )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    # if authenticated, return tokens and store in session
    # generate token pare first
    access_token=create_access_token(institution.id, Role.INSTITUTION, institution.id)
    refresh_token=create_refresh_token(institution.id, Role.INSTITUTION, institution.id)
    csrf_token= generate_secrete()

    # add http only cookie and return response ---json
    res= JSONResponse(status_code=status.HTTP_200_OK, content={"detail":"login succesful"})
    res.set_cookie(key="access_token", value=str(access_token), httponly=True, samesite="lax", secure=settings.cookie_secure)
    res.set_cookie(key="refresh_token", value=str(refresh_token), httponly=True, samesite="lax", secure=settings.cookie_secure)
    res.set_cookie(key="csrf_token", value=str(csrf_token), samesite="lax", secure=settings.cookie_secure)
    return res

