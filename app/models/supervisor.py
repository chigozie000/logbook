"""Supervisor model — a global, shared directory (not owned by any one student)."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres_db import Base


class Supervisor(Base):
    """
    A clinical supervisor, identified globally by ``license_number``.

    Unlike units/centers, supervisors are *not* scoped to a single
    student: any student can look one up by license number and reuse
    it, or create a new one if it doesn't exist yet. This reflects that
    a supervisor is a real-world individual who may supervise students
    across many institutions and clinical centers.

    ``created_by_student_id`` is kept purely for provenance/audit (who
    first added this record) — it does not imply ownership or grant
    that student any special control over the row.
    """

    __tablename__ = "supervisors"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    license_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    license_issuing_body: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by_student_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    entries = relationship("LogbookEntry", back_populates="supervisor")
