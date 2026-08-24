"""Logbook model — the container that is reviewed, locked, and verified."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres_db import Base


class LogbookType(str, enum.Enum):
    """Which stream of clinical work a logbook represents."""

    SCHOOL = "school"
    PROFESSIONAL = "professional"


class LogbookStatus(str, enum.Enum):
    """
    The lifecycle state of a logbook. Drives every edit permission:

    - ``DRAFT``          : student may freely add/edit/delete entries.
    - ``PENDING_REVIEW``  : submitted; awaiting institution decision.
    - ``REJECTED``        : institution sent it back with corrections;
                             editable by the student again.
    - ``LOCKED``          : institution approved it. Immutable to the
                             student; only the institution can edit it
                             from this point on (which re-seals the hash).
    """

    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    REJECTED = "rejected"
    LOCKED = "locked"


class Logbook(Base):
    """
    One of a student's two logbooks (school or professional).

    ``integrity_hash`` is the HMAC tamper-evidence seal, computed over a
    canonical representation of the logbook's entries at lock time (see
    ``app.services.hmac_service``) and recomputed any time the
    institution edits a locked logbook.
    """

    __tablename__ = "logbooks"
    __table_args__ = (
        UniqueConstraint("student_id", "logbook_type", name="uq_student_logbook_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id"), nullable=False
    )
    logbook_type: Mapped[LogbookType] = mapped_column(Enum(LogbookType), nullable=False)
    status: Mapped[LogbookStatus] = mapped_column(
        Enum(LogbookStatus), nullable=False, default=LogbookStatus.DRAFT
    )
    rejection_reason: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    reviewed_by_institution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    integrity_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    student = relationship("Student", back_populates="logbooks")
    entries = relationship(
        "LogbookEntry", back_populates="logbook", cascade="all, delete-orphan"
    )
    verification_links = relationship(
        "VerificationLink", back_populates="logbook", cascade="all, delete-orphan"
    )

    def is_editable_by_student(self) -> bool:
        """A student may modify entries only while draft or rejected."""
        return self.status in (LogbookStatus.DRAFT, LogbookStatus.REJECTED)
