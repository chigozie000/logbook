"""LogbookEntry model — a single clinical record within a logbook."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres_db import Base


class LogbookEntry(Base):
    """
    A single clinical case/procedure record belonging to a ``Logbook``.

    ``description`` is optional; ``examination`` captures findings.
    ``aided`` records whether the procedure was performed with
    assistance. No signature/hash lives on this table — integrity is
    sealed once, at the parent ``Logbook`` level (see
    ``app.services.hmac_service``).
    """

    __tablename__ = "logbook_entries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    logbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("logbooks.id"), nullable=False
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("units.id"), nullable=False
    )
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("supervisors.id"), nullable=False
    )
    clinical_center_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clinical_centers.id"), nullable=False
    )

    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    examination: Mapped[str] = mapped_column(Text, nullable=False)
    aided: Mapped[bool] = mapped_column(Boolean, nullable=False)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    logbook = relationship("Logbook", back_populates="entries")
    unit = relationship("Unit", back_populates="entries")
    supervisor = relationship("Supervisor", back_populates="entries")
    clinical_center = relationship("ClinicalCenter", back_populates="entries")
