"""Mocked integration tests for Flagsmith FastAPI routes and boundary guards."""

from pathlib import Path

from fastapi.testclient import TestClient
import httpx

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services.flagsmith.edge_client import FlagsmithEdgeClient
from app.services.flagsmith.management_client import FlagsmithManagementClient


def test_status_and_smoke_test_without_credentials(tmp_path: Path, monkeypatch) -> None:
    """Routes handle missing credentials gracefully without leaking secrets."""
    isolated = Settings(_env_file=None, database_path=str(tmp_path / "no_creds.db"))
    monkeypatch.setattr("app.api.flagsmith.get_settings", lambda: isolated)
    monkeypatch.setattr("app.main.get_settings", lambda: isolated)
    monkeypatch.setattr("app.db.database.get_settings", lambda: isolated)

    with TestClient(create_app()) as client:
        status_resp = client.get("/api/flagsmith/status")
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        assert status_data["management"]["configured"] is False
        assert status_data["management"]["boundaries_configured"] is False
        assert status_data["edge"]["configured"] is False

        smoke_resp = client.get("/api/flagsmith/smoke-test")
        assert smoke_resp.status_code == 200
        smoke_data = smoke_resp.json()
        assert smoke_data["mode"] == "live"
        assert smoke_data["management"]["status"] == "unconfigured"
        assert smoke_data["edge"]["status"] == "unconfigured"

        projects_resp = client.get("/api/flagsmith/projects")
        assert projects_resp.status_code == 503

    get_settings.cache_clear()


def test_missing_boundaries_fail_safely_without_auto_selection(
    tmp_path: Path, monkeypatch
) -> None:
    """When credentials exist but project/env IDs are missing, routes fail safely."""
    isolated = Settings(
        _env_file=None,
        database_path=str(tmp_path / "missing_bounds.db"),
        flagsmith_api_key="mgmt-secret-123",
    )
    monkeypatch.setattr("app.api.flagsmith.get_settings", lambda: isolated)
    monkeypatch.setattr("app.main.get_settings", lambda: isolated)
    monkeypatch.setattr("app.db.database.get_settings", lambda: isolated)

    def mgmt_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("No remote API call should occur without boundary config")

    monkeypatch.setattr(
        "app.api.flagsmith._build_management_client",
        lambda settings: FlagsmithManagementClient(
            api_key=settings.flagsmith_api_key.get_secret_value(),
            allowed_project_id=settings.flagsmith_project_id,
            allowed_environment_id=settings.flagsmith_environment_id,
            http_client=httpx.Client(transport=httpx.MockTransport(mgmt_handler)),
        ),
    )

    with TestClient(create_app()) as client:
        smoke = client.get("/api/flagsmith/smoke-test")
        assert smoke.status_code == 200
        smoke_json = smoke.json()
        assert smoke_json["management"]["configured"] is False
        assert smoke_json["management"]["connected"] is False
        assert smoke_json["management"]["status"] == "unconfigured"
        assert smoke_json["management"]["selected_project"] is None

        assert client.get("/api/flagsmith/projects").status_code == 503
        assert client.get("/api/flagsmith/projects/10/features").status_code == 503

    get_settings.cache_clear()


def test_boundary_enforcement_and_sanitized_routes(
    tmp_path: Path, monkeypatch
) -> None:
    """Allowed project/environment work; disallowed IDs return 403; keys never leak."""
    mgmt_secret = "mgmt-secret-value-123"
    edge_secret = "edge-secret-value-456"
    dev_env_key = "dev-internal-sdk-key-789"
    prod_env_key = "prod-internal-sdk-key-999"

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "mocked_routes.db"))
    monkeypatch.setenv("FLAGSMITH_API_KEY", mgmt_secret)
    monkeypatch.setenv("FLAGSMITH_ENVIRONMENT_KEY", edge_secret)
    monkeypatch.setenv("FLAGSMITH_PROJECT_ID", "10")
    monkeypatch.setenv("FLAGSMITH_ENVIRONMENT_ID", dev_env_key)
    get_settings.cache_clear()

    def mgmt_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/v1/projects/":
            return httpx.Response(
                200,
                json={
                    "count": 2,
                    "next": None,
                    "results": [
                        {"id": 99, "name": "Other Org Project"},
                        {"id": 10, "name": "Expera Demo"},
                    ],
                },
            )
        if path == "/api/v1/environments/":
            return httpx.Response(
                200,
                json=[
                    {"id": 21, "name": "Production", "api_key": prod_env_key, "project": 10},
                    {"id": 20, "name": "Development", "api_key": dev_env_key, "project": 10},
                ],
            )
        if path == "/api/v1/projects/10/features/":
            return httpx.Response(
                200,
                json={"count": 1, "next": None, "results": [{"id": 30, "name": "new_pricing", "type": "STANDARD"}]},
            )
        if path == f"/api/v1/environments/{dev_env_key}/featurestates/":
            return httpx.Response(
                200,
                json={"count": 1, "next": None, "results": [{"id": 40, "feature": 30, "enabled": True, "feature_state_value": "v1"}]},
            )
        return httpx.Response(404)

    def edge_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[{"id": 40, "feature": {"id": 30, "name": "new_pricing", "type": "STANDARD"}, "enabled": True, "feature_state_value": "v1"}],
        )

    monkeypatch.setattr(
        "app.api.flagsmith._build_management_client",
        lambda settings: FlagsmithManagementClient(
            api_key=settings.flagsmith_api_key.get_secret_value(),
            allowed_project_id=settings.flagsmith_project_id,
            allowed_environment_id=settings.flagsmith_environment_id,
            http_client=httpx.Client(transport=httpx.MockTransport(mgmt_handler)),
        ),
    )
    monkeypatch.setattr(
        "app.api.flagsmith._build_edge_client",
        lambda settings: FlagsmithEdgeClient(
            environment_key=settings.flagsmith_environment_key.get_secret_value(),
            http_client=httpx.Client(transport=httpx.MockTransport(edge_handler)),
        ),
    )

    with TestClient(create_app()) as client:
        # Disallowed project / environment rejections
        assert client.get("/api/flagsmith/projects/99/environments").status_code == 403
        assert client.get("/api/flagsmith/projects/99/features").status_code == 403
        assert client.get(f"/api/flagsmith/environments/{prod_env_key}/feature-states?project_id=10").status_code == 403
        assert client.get(f"/api/flagsmith/environments/{dev_env_key}/feature-states?project_id=99").status_code == 403

        # Allowed project/environment responses
        smoke = client.get("/api/flagsmith/smoke-test")
        assert smoke.status_code == 200
        smoke_json = smoke.json()
        assert smoke_json["management"]["connected"] is True
        assert smoke_json["management"]["selected_project"]["id"] == 10
        assert [e["name"] for e in smoke_json["management"]["environments"]] == ["Development"]
        assert smoke_json["edge"]["connected"] is True

        projects = client.get("/api/flagsmith/projects")
        assert projects.status_code == 200
        assert [p["id"] for p in projects.json()["items"]] == [10]

        envs = client.get("/api/flagsmith/projects/10/environments")
        assert envs.status_code == 200
        assert [e["id"] for e in envs.json()["items"]] == [20]
        assert "api_key" not in envs.text
        assert dev_env_key not in envs.text
        assert prod_env_key not in envs.text

        feats = client.get("/api/flagsmith/projects/10/features")
        assert feats.status_code == 200
        assert feats.json()["items"][0]["name"] == "new_pricing"

        states = client.get(f"/api/flagsmith/environments/{dev_env_key}/feature-states?project_id=10")
        assert states.status_code == 200
        assert states.json()["items"][0]["enabled"] is True

        edge = client.get("/api/flagsmith/edge/flags")
        assert edge.status_code == 200
        assert edge.json()["items"][0]["feature"]["name"] == "new_pricing"

        for resp_text in (smoke.text, projects.text, envs.text, feats.text, states.text, edge.text):
            assert mgmt_secret not in resp_text
            assert edge_secret not in resp_text
            assert dev_env_key not in resp_text
            assert prod_env_key not in resp_text

    get_settings.cache_clear()
