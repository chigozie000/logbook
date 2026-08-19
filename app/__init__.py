"""
Digital Clinical Logbook System
================================

A FastAPI backend that lets students record clinical training and
professional-practice entries, have those logbooks reviewed and locked
by their training institution, and later share a time-limited link that
lets any authorized third party verify the logbook is genuine and has
not been altered since it was locked.

Package layout
--------------
- ``app.config``        : environment-driven settings (secrets, DB URL, expiries)
- ``app.database``      : SQLAlchemy engine / session / declarative base
- ``app.models``        : ORM table definitions
- ``app.schemas``       : Pydantic request/response models
- ``app.services``      : business logic (password hashing, JWT, HMAC, email)
- ``app.core``          : cross-cutting helpers (role checks, rate limiting)
- ``app.utils``         : small stateless helpers (canonical serialization)
- ``app.routers``       : FastAPI route definitions grouped by resource
- ``app.dependencies``  : shared FastAPI dependencies (current user, DB session)
"""
