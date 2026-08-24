"""ClinicalCenter model — owned per-student, not deduplicated globally."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres_db import Base


class ClinicalCenter(Base):
    """
    A clinical posting location, reusable across a single student's entries.

    Unlike ``Supervisor``, this is deliberately *not* a global/shared
    table: facility registration numbers are inconsistent across
    Nigerian states and local governments, so there is no reliable key
    to deduplicate on. Each student maintains their own list, and
    duplicate centers across different students' lists are expected
    and acceptable.
    """

    __tablename__ = "clinical_centers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    center_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    student = relationship("Student", back_populates="clinical_centers")
    entries = relationship("LogbookEntry", back_populates="clinical_center")
