"""Schemas for the Institution resource and eligible-student whitelist."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class InstitutionIn(BaseModel):
    """for registration of  an institution."""

    name: str
    email: EmailStr
    password: str

class InstitutionOut(BaseModel):
    """Public-safe representation of an institution."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: EmailStr | None =None
    created_at: datetime | None = None


class EligibleStudentCreate(BaseModel):
    """Body for an institution adding a student to its registration whitelist."""

    reg_number: str
    first_name: str
    middle_name: str | None = None
    last_name: str
    other_name: str | None = None
    date_of_birth: date


class EligibleStudentOut(BaseModel):
    """Response representation of a whitelist entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reg_number: str
    first_name: str
    middle_name: str | None
    last_name: str
    other_name: str | None
    date_of_birth: date
    is_claimed: bool
    created_at: datetime
