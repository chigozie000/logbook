"""Schemas for a student's reusable Unit list."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UnitCreate(BaseModel):
    name: str


class UnitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_at: datetime
