"""FastAPI application entrypoint for EXPERA."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.contracts import router as contracts_router
from app.api.flagsmith import router as flagsmith_router
from app.api.health import router as health_router
from app.api.plans import router as plans_router
from app.api.proposals import router as proposals_router
from app.api.workflow import router as workflow_router
from app.core.config import get_settings
from app.db.database import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize infrastructure on application startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="0.3.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(health_router, prefix="/api")
    application.include_router(flagsmith_router, prefix="/api/flagsmith")
    application.include_router(contracts_router, prefix="/api/contracts")
    application.include_router(plans_router, prefix="/api/plans")
    application.include_router(proposals_router, prefix="/api/proposals")
    application.include_router(workflow_router)
    return application


app = create_app()