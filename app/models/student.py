"""Student model."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres_db import Base


class Student(Base):
    """
    A registered student account.

    Created only after the applicant successfully matches an
    ``EligibleStudent`` whitelist entry. ``email`` is unique *within*
    an institution (not globally), since two different institutions
    could plausibly register the same email independently.
    """

    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("institution_id", "email", name="uq_institution_student_email"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False
    )
    eligible_student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eligible_students.id"), unique=True, nullable=False
    )
    reg_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    institution = relationship("Institution", back_populates="students")
    eligible_student = relationship("EligibleStudent", back_populates="student")
    units = relationship("Unit", back_populates="student")
    clinical_centers = relationship("ClinicalCenter", back_populates="student")
    logbooks = relationship("Logbook", back_populates="student")
