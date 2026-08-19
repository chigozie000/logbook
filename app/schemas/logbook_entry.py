"""Schemas for creating, updating, and returning logbook entries."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class LogbookEntryCreate(BaseModel):
    """Body for creating a new entry. Only valid while the logbook is editable."""

    unit_id: uuid.UUID
    supervisor_id: uuid.UUID
    clinical_center_id: uuid.UUID
    entry_date: date
    title: str
    description: str | None = None
    examination: str
    aided: bool
    outcome: str | None = None


class LogbookEntryUpdate(BaseModel):
    """
    Body for updating an entry. All fields optional so a caller can send
    only the fields that changed (partial update).
    """

    unit_id: uuid.UUID | None = None
    supervisor_id: uuid.UUID | None = None
    clinical_center_id: uuid.UUID | None = None
    entry_date: date | None = None
    title: str | None = None
    description: str | None = None
    examination: str | None = None
    aided: bool | None = None
    outcome: str | None = None


class LogbookEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    logbook_id: uuid.UUID
    unit_id: uuid.UUID
    supervisor_id: uuid.UUID
    clinical_center_id: uuid.UUID
    entry_date: date
    title: str
    description: str | None
    examination: str
    aided: bool
    outcome: str | None
    created_at: datetime
    updated_at: datetime
