"""Health-check endpoint for verifying backend and SQLite readiness."""

from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.db.database import check_db_connection

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Return service and database health status."""
    settings = get_settings()
    db_ok = check_db_connection()
    if not db_ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        )
    return {
        "status": "ok",
        "service": "expera-backend",
        "environment": settings.environment,
        "database": "connected",
    }
