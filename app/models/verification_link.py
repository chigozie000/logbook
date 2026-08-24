"""VerificationLink model — a shareable, expiring, revocable token."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres_db import Base


class VerificationLink(Base):
    """
    A public, token-based grant of read access to one *locked* logbook.

    The token itself is the authorization — no login is required to use
    it. It is only ever issued for a whole logbook (not individual
    entries), expires automatically after a fixed window (30 days by
    default), and can be revoked early by the student who created it.
    """

    __tablename__ = "verification_links"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    logbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("logbooks.id"), nullable=False
    )
    created_by_student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("students.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    logbook = relationship("Logbook", back_populates="verification_links")
