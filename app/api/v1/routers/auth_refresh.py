"""
Shared token-refresh endpoint, used by both students and institutions.

Exchanges a still-valid refresh token for a brand new access token,
without requiring the user to re-enter their password every 45 minutes.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import select
import logging

from app.database.postgres_db import get_db
from app.models.institution import Institution
from app.models.student import Student
from app.schemas.auth import AccessTokenResponse, RefreshRequest
from app.services.jwt_service import Role, TokenType, create_access_token, decode_token
from app.config import get_settings

# instanciate router, logger and settings
router = APIRouter(prefix="/auth", tags=["Auth"])
logger=logging.getLogger(__name__)
settings= get_settings()



##################################3 refresh endpoint ###################################################33
@router.post("/refresh")
def refresh_access_token(
    request:Request,
    body: RefreshRequest | None =None, 
    db: Session = Depends(get_db)
    ) -> JSONResponse:
    """Validate a refresh token and issue a new short-lived access token."""
    logger.info(
        "Refresh started",
        extra={
            "request type":"Refresh",
            "request_id":request.state.request_id
        }
    )

    ## extract token json body in mobiles or from cookie in web
    if body:
        refresh_token=body.refresh_token
    elif request.cookies.get("refresh_token"):
        refresh_token= request.cookies.get("refresh_token")
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing token")

    #  decode_token and validate 
    payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
    role = payload["role"]
    subject_id = uuid.UUID(payload["sub"])
    institution_id = uuid.UUID(payload["institution_id"])

    # check the owner in database by useing the role in payload to target table
    #if no match nor not active raise exception
    if role == Role.STUDENT.value:
        principal = db.execute(select(Student).where(Student.id == subject_id)).scalar_one_or_none()
    else:
        principal = db.execute(select(Institution).where(Institution.id == subject_id)).scalar_one_or_none()

    if principal is None or not principal.is_active:
        logger.info(
            "No user associated with token or account not active",
            extra={
                "request type":"refresh",
                "request_id":request.state.request_id
            }
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account no longer active")

    # if pricipal exist and active:
    # return accestoken respose(useful for mobile apps for student) $
    # set cookies udeful for instutions in browsers
    new_access_token = create_access_token(subject_id, Role(role), institution_id)
    logger.info(
        "Refresh succesful",
        extra={
            "request type":"refresh",
            "request_id":request.state.request_id,
            "email": principal.email
        }
    )
    access_res=AccessTokenResponse(access_token=new_access_token).model_dump()
    res= JSONResponse(status_code=status.HTTP_200_OK, content=access_res)
    res.set_cookie(key="access_token", value=new_access_token, httponly=True, secure= settings.cookie_secure, samesite="lax")
    return res
