"""
SQLAlchemy engine, session factory, and declarative base.

Every model in ``app.models`` inherits from ``Base`` so Alembic can
autogenerate migrations by inspecting ``Base.metadata``. The
``get_db`` generator is used as a FastAPI dependency so every request
gets its own session that is always closed, even if the request raises.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base class shared by every ORM model in the app."""

    pass


def get_db() -> Generator:
    """
    FastAPI dependency that yields a database session.

    Usage
    -----
    ``db: Session = Depends(get_db)``

    The session is guaranteed to be closed after the request completes,
    regardless of whether the request succeeded or raised an exception.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
