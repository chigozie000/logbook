"""Schemas for the Logbook resource: status, review actions, listing."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.logbook import LogbookStatus, LogbookType
from app.schemas.logbook_entry import LogbookEntryOut


class LogbookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    logbook_type: LogbookType
    status: LogbookStatus
    rejection_reason: str | None
    reviewed_at: datetime | None
    locked_at: datetime | None
    created_at: datetime


class LogbookDetailOut(LogbookOut):
    """Logbook plus its entries — used on institution review screens."""

    entries: list[LogbookEntryOut] = []


class LogbookRejectRequest(BaseModel):
    """Body for an institution rejecting a logbook."""

    reason: str
