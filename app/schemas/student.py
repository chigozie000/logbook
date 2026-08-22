"""Schemas for the Student resource and the two-step registration flow."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class RegNumberVerifyRequest(BaseModel):
    """
    Step 1 of registration.

    Confirms the applicant matches a whitelist entry before any
    credentials are collected, using registration number plus identity
    details as a shared secret (reduces impersonation risk versus
    reg_number alone).
    """

    institution_id: uuid.UUID
    reg_number: str


class RegNumberVerifyResponse(BaseModel):
    """Result of a whitelist match check."""

    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    eligible: bool
    eligible_student_id: uuid.UUID | None = None


class StudentRegisterRequest(BaseModel):
    """Step 2 of registration — sets login credentials after a successful match."""

    eligible_student_id: uuid.UUID
    email: EmailStr
    password: str


class StudentOut(BaseModel):
    """Public-safe representation of a student (no email/DOB exposed externally)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    institution_id: uuid.UUID
    reg_number: str
    full_name: str
    created_at: datetime
