"""EligibleStudent model — the institution's registration whitelist."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres_db import Base


class EligibleStudent(Base):
    """
    A pre-registered, whitelisted student record.

    An institution adds a row here (registration number + identity
    details) *before* the student can self-register. Registration is a
    two-step handshake: the applicant proves they match a whitelist
    entry (registration number + name + date of birth), then claims it
    by setting their own login credentials, which flips ``is_claimed``.
    """

    __tablename__ = "eligible_students"
    __table_args__ = (
        UniqueConstraint("institution_id", "reg_number", name="uq_institution_reg_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    reg_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    first_name: Mapped[str] = mapped_column(String(150), nullable=False)
    middle_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    last_name: Mapped[str] = mapped_column(String(150), nullable=False)
    other_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)

    is_claimed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    institution = relationship("Institution", back_populates="eligible_students")
    student = relationship("Student", back_populates="eligible_student", uselist=False)
