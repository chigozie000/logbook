"""
Small role-enforcement helpers shared by the FastAPI dependencies in
``app.dependencies``. Kept separate so the "what does a valid role
claim look like" logic isn't duplicated between the student and
institution dependency functions.
"""

from fastapi import HTTPException, status

from app.services.jwt_service import Role


def ensure_role(payload: dict, expected_role: Role) -> None:
    """
    Raise 403 if a decoded JWT payload's role does not match what a
    route requires (e.g. a student token used against an
    institution-only endpoint).
    """
    if payload.get("role") != expected_role.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This action requires a {expected_role.value} account",
        )
