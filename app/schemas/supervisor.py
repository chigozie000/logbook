"""Schemas for the global Supervisor directory."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SupervisorCreate(BaseModel):
    """
    Used to create a new supervisor when a license_number lookup finds
    no existing match.
    """

    license_number: str
    full_name: str
    license_issuing_body: str | None = None
    phone: str | None = None
    email: str | None = None


class SupervisorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    license_number: str
    full_name: str
    license_issuing_body: str | None
    phone: str | None
    email: str | None
    created_at: datetime
