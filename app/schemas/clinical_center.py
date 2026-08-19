"""Schemas for a student's reusable Clinical Center list."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ClinicalCenterCreate(BaseModel):
    name: str
    address: str
    registration_number: str | None = None
    center_type: str | None = None


class ClinicalCenterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    address: str
    registration_number: str | None
    center_type: str | None
    created_at: datetime
