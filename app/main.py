"""
Application entrypoint.

Creates the FastAPI app, registers the rate limiter, and includes every
router. Run locally with:

    uvicorn app.main:app --reload

In production, database tables should be created via Alembic
migrations (``alembic upgrade head``), not by calling
``Base.metadata.create_all`` — that helper is left available in
``app.database`` only for quick local experimentation and tests.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
import logging

from app.api.v1.routers import auth_institution, auth_refresh, auth_student, institution_logbooks, institution_students, student_centers, student_entries, student_logbooks, student_units, supervisors
from app.core.rate_limit import limiter
from app.api.v1.routers import (
    verification,
)
from .logger import set_logger
from .core.middlewares import reuest_id_middleware

app = FastAPI(
    title="Digital Clinical Logbook System",
    description=(
        "Lets students record clinical training and professional-practice "
        "entries, have logbooks reviewed and locked by their institution, "
        "and share a time-limited link that lets any authorized third "
        "party verify a logbook is genuine and unaltered."
    ),
    version="1.0.0",
)

set_logger()
logger= logging.getLogger(__name__)

# --- Rate limiting ---
app.state.limiter = limiter
app.middleware('http')(reuest_id_middleware)
#app.add_middleware(CORSMiddleware,al)
app.add_middleware(SlowAPIMiddleware)



logger.info("application started")



@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request, exc):  # noqa: ANN001, ARG001
    """Return a clear 429 response when a client exceeds a configured rate limit."""
    from fastapi.responses import JSONResponse

    return JSONResponse(status_code=429, content={"detail": "Too many requests. Please try again shortly."})



# --- Routers ---
app.include_router(auth_institution.router, prefix="/api/v1")
app.include_router(auth_student.router, prefix="/api/v1")
app.include_router(auth_refresh.router, prefix="/api/v1")
app.include_router(institution_students.router, prefix="/api/v1")
app.include_router(institution_logbooks.router, prefix="/api/v1")
app.include_router(student_units.router, prefix="/api/v1")
app.include_router(student_centers.router, prefix="/api/v1")
app.include_router(supervisors.router, prefix="/api/v1")
app.include_router(student_logbooks.router, prefix="/api/v1")
app.include_router(student_entries.router, prefix="/api/v1")
app.include_router(verification.router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
def health_check(req:Request) -> dict:
    """Basic liveness check used by uptime monitors / load balancers."""
    logger.info("health-check", extra={'request_id':req.state.request_id})
    return {"status": "ok"}
