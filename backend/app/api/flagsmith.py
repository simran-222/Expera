"""Read-only Flagsmith integration endpoints with strict boundary enforcement."""

from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.core.config import Settings, get_settings
from app.services.flagsmith.edge_client import FlagsmithEdgeClient
from app.services.flagsmith.exceptions import (
    FlagsmithAuthError,
    FlagsmithBoundaryError,
    FlagsmithConfigError,
    FlagsmithError,
    FlagsmithNotFoundError,
    FlagsmithTimeoutError,
)
from app.services.flagsmith.management_client import FlagsmithManagementClient
from app.services.flagsmith.models import EnvironmentSummary

router = APIRouter(tags=["flagsmith"])


def _build_management_client(settings: Settings) -> FlagsmithManagementClient:
    if not settings.has_management_credentials or not settings.flagsmith_api_key:
        raise FlagsmithConfigError("Flagsmith Management API token is not configured.")
    return FlagsmithManagementClient(
        api_key=settings.flagsmith_api_key.get_secret_value(),
        base_url=settings.flagsmith_api_base_url,
        timeout_seconds=settings.flagsmith_timeout_seconds,
        allowed_project_id=settings.flagsmith_project_id,
        allowed_environment_id=settings.flagsmith_environment_id,
        enforce_boundaries=True,
    )


def _build_edge_client(settings: Settings) -> FlagsmithEdgeClient:
    if not settings.has_edge_credentials or not settings.flagsmith_environment_key:
        raise FlagsmithConfigError("Flagsmith Edge environment key is not configured.")
    return FlagsmithEdgeClient(
        environment_key=settings.flagsmith_environment_key.get_secret_value(),
        base_url=settings.flagsmith_edge_base_url,
        timeout_seconds=settings.flagsmith_timeout_seconds,
    )


def _raise_http_for_flagsmith(exc: FlagsmithError) -> None:
    if isinstance(exc, FlagsmithConfigError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message
        ) from exc
    if isinstance(exc, FlagsmithBoundaryError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=exc.message
        ) from exc
    if isinstance(exc, FlagsmithAuthError):
        raise HTTPException(
            status_code=exc.status_code or status.HTTP_401_UNAUTHORIZED,
            detail=exc.message,
        ) from exc
    if isinstance(exc, FlagsmithNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=exc.message
        ) from exc
    if isinstance(exc, FlagsmithTimeoutError):
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=exc.message
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.message
    ) from exc


@router.get("/status")
def flagsmith_status() -> dict[str, Any]:
    """Return sanitized Flagsmith configuration status without exposing secrets."""
    settings = get_settings()
    return {
        "management": {
            "configured": settings.has_management_credentials,
            "boundaries_configured": settings.has_boundary_config,
            "base_url": settings.flagsmith_api_base_url,
            "default_project_id": settings.flagsmith_project_id,
            "default_environment_id": settings.flagsmith_environment_id,
        },
        "edge": {
            "configured": settings.has_edge_credentials,
            "base_url": settings.flagsmith_edge_base_url,
        },
    }


@router.get("/smoke-test")
def run_smoke_test() -> dict[str, Any]:
    """Run a safe, read-only connectivity check against configured Flagsmith boundaries."""
    settings = get_settings()
    management_report: dict[str, Any] = {
        "configured": settings.has_management_credentials and settings.has_boundary_config,
        "connected": False,
        "status": "unconfigured",
        "project_count": None,
        "selected_project": None,
        "environments": [],
        "error": None,
    }

    if settings.has_management_credentials:
        if not settings.has_boundary_config:
            management_report["error"] = (
                "Allowed Flagsmith project ID and environment ID must both be configured."
            )
        else:
            try:
                assert settings.flagsmith_project_id is not None
                assert settings.flagsmith_environment_id is not None
                with _build_management_client(settings) as client:
                    projects_result = client.list_projects(max_pages=5)
                    target_project = next(
                        (
                            p
                            for p in projects_result.items
                            if p.id == settings.flagsmith_project_id
                        ),
                        None,
                    )
                    if target_project is None:
                        raise FlagsmithNotFoundError(
                            "Configured allowed Flagsmith project was not found or is inaccessible.",
                            status_code=404,
                        )

                    envs_result = client.list_environments(target_project.id, max_pages=5)
                    target_env = next(
                        (
                            e
                            for e in envs_result.items
                            if e.api_key == settings.flagsmith_environment_id
                            or str(e.id) == settings.flagsmith_environment_id
                        ),
                        None,
                    )
                    if target_env is None:
                        raise FlagsmithNotFoundError(
                            "Configured allowed Flagsmith environment was not found in the allowed project.",
                            status_code=404,
                        )

                    management_report["connected"] = True
                    management_report["status"] = "connected"
                    management_report["project_count"] = 1
                    management_report["selected_project"] = target_project.model_dump()
                    management_report["environments"] = [
                        EnvironmentSummary(
                            id=target_env.id,
                            name=target_env.name,
                            project=target_env.project,
                            use_v2_feature_versioning=target_env.use_v2_feature_versioning,
                        ).model_dump()
                    ]
            except FlagsmithError as exc:
                management_report["status"] = "error"
                management_report["error"] = exc.message

    edge_report: dict[str, Any] = {
        "configured": settings.has_edge_credentials,
        "connected": False,
        "status": "unconfigured",
        "flag_count": None,
        "error": None,
    }

    if settings.has_edge_credentials:
        try:
            with _build_edge_client(settings) as edge_client:
                flags = edge_client.get_environment_flags()
                edge_report["connected"] = True
                edge_report["status"] = "connected"
                edge_report["flag_count"] = len(flags)
        except FlagsmithError as exc:
            edge_report["status"] = "error"
            edge_report["error"] = exc.message

    return {
        "mode": "live",
        "management": management_report,
        "edge": edge_report,
    }


@router.get("/projects")
def list_projects() -> dict[str, Any]:
    """Return only the configured allowed Flagsmith project (read-only)."""
    settings = get_settings()
    try:
        with _build_management_client(settings) as client:
            result = client.list_projects()
            return result.model_dump()
    except FlagsmithError as exc:
        _raise_http_for_flagsmith(exc)


@router.get("/projects/{project_id}/environments")
def list_project_environments(project_id: int) -> dict[str, Any]:
    """List the allowed sanitized environment for the allowed project (read-only)."""
    settings = get_settings()
    try:
        with _build_management_client(settings) as client:
            result = client.list_environments(project_id)
            return {
                "items": [
                    EnvironmentSummary(
                        id=env.id,
                        name=env.name,
                        project=env.project,
                        use_v2_feature_versioning=env.use_v2_feature_versioning,
                    ).model_dump()
                    for env in result.items
                ],
                "count": result.count,
                "pages_fetched": result.pages_fetched,
                "truncated": result.truncated,
            }
    except FlagsmithError as exc:
        _raise_http_for_flagsmith(exc)


@router.get("/projects/{project_id}/features")
def list_project_features(project_id: int) -> dict[str, Any]:
    """List features for the allowed Flagsmith project (read-only)."""
    settings = get_settings()
    try:
        with _build_management_client(settings) as client:
            result = client.list_features(project_id)
            return result.model_dump()
    except FlagsmithError as exc:
        _raise_http_for_flagsmith(exc)


@router.get("/environments/{environment_id}/feature-states")
def list_environment_feature_states(
    environment_id: str,
    project_id: int = Query(..., description="Allowed project ID owning the environment"),
) -> dict[str, Any]:
    """Inspect feature states for the allowed environment via Management API (read-only)."""
    settings = get_settings()
    try:
        with _build_management_client(settings) as client:
            result = client.get_allowed_environment_feature_states(
                project_id=project_id,
                environment_id=environment_id,
            )
            return result.model_dump()
    except FlagsmithError as exc:
        _raise_http_for_flagsmith(exc)


@router.get("/edge/flags")
def list_edge_flags() -> dict[str, Any]:
    """Retrieve SDK-visible default flag states from the Flagsmith Edge API (read-only)."""
    settings = get_settings()
    try:
        with _build_edge_client(settings) as edge_client:
            flags = edge_client.get_environment_flags()
            return {
                "source": "edge_api",
                "count": len(flags),
                "items": [flag.model_dump() for flag in flags],
            }
    except FlagsmithError as exc:
        _raise_http_for_flagsmith(exc)
