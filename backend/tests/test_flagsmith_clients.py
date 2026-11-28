"""Mocked unit tests for Flagsmith Management and Edge clients."""

import httpx
import pytest

from app.core.config import Settings
from app.services.flagsmith.edge_client import FlagsmithEdgeClient
from app.services.flagsmith.exceptions import (
    FlagsmithAuthError,
    FlagsmithBoundaryError,
    FlagsmithConfigError,
    FlagsmithNotFoundError,
    FlagsmithResponseError,
    FlagsmithTimeoutError,
)
from app.services.flagsmith.management_client import FlagsmithManagementClient


def test_settings_missing_credentials_graceful() -> None:
    """Settings cleanly report unconfigured credentials and boundaries without crashing."""
    settings = Settings(_env_file=None)
    assert settings.has_management_credentials is False
    assert settings.has_edge_credentials is False
    assert settings.has_boundary_config is False


def test_settings_accepts_string_environment_id(monkeypatch) -> None:
    """Settings accept a non-numeric string Flagsmith environment identifier."""
    monkeypatch.setenv("FLAGSMITH_PROJECT_ID", "10")
    monkeypatch.setenv("FLAGSMITH_ENVIRONMENT_ID", "VZwg9M5GnQSXRomTdY3ybj")
    settings = Settings(_env_file=None)
    assert settings.flagsmith_project_id == 10
    assert settings.flagsmith_environment_id == "VZwg9M5GnQSXRomTdY3ybj"
    assert settings.has_boundary_config is True


def test_client_construction_rejects_blank_keys_and_non_https_base() -> None:
    """Clients reject empty credentials and non-HTTPS or credential-bearing base URLs."""
    with pytest.raises(FlagsmithConfigError):
        FlagsmithManagementClient(api_key="   ")
    with pytest.raises(FlagsmithConfigError):
        FlagsmithManagementClient(
            api_key="key", base_url="http://api.flagsmith.com/api/v1/"
        )
    with pytest.raises(FlagsmithConfigError):
        FlagsmithManagementClient(
            api_key="key", base_url="https://user:pass@api.flagsmith.com/api/v1/"
        )
    with pytest.raises(FlagsmithConfigError):
        FlagsmithEdgeClient(environment_key="")


def test_management_client_pagination_and_boundary_filtering() -> None:
    """ManagementClient follows DRF pagination links and filters to allowed project."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Api-Key test-mgmt-key"
        if request.url.path == "/api/v1/projects/" and "page=2" not in str(request.url):
            return httpx.Response(
                200,
                json={
                    "count": 2,
                    "next": "https://api.flagsmith.com/api/v1/projects/?page=2",
                    "previous": None,
                    "results": [{"id": 1, "name": "OtherProject", "organisation": 10}],
                },
            )
        if request.url.path == "/api/v1/projects/" and "page=2" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "count": 2,
                    "next": None,
                    "previous": "https://api.flagsmith.com/api/v1/projects/",
                    "results": [{"id": 2, "name": "ExperaDev", "organisation": 10}],
                },
            )
        return httpx.Response(404, json={"detail": "Not found"})

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    with FlagsmithManagementClient(
        api_key="test-mgmt-key",
        allowed_project_id=2,
        allowed_environment_id="env-dev-20",
        http_client=http_client,
    ) as client:
        result = client.list_projects(max_pages=5)

    assert result.count == 1
    assert result.pages_fetched == 2
    assert result.truncated is False
    assert [p.name for p in result.items] == ["ExperaDev"]


def test_management_client_enforces_project_and_environment_boundaries() -> None:
    """Service layer rejects missing boundaries and disallowed project/environment IDs."""
    no_boundary_client = FlagsmithManagementClient(
        api_key="key",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[]))
        ),
    )
    with pytest.raises(FlagsmithConfigError, match="Allowed Flagsmith project ID"):
        no_boundary_client.list_projects()
    with pytest.raises(FlagsmithConfigError, match="Allowed Flagsmith project ID"):
        no_boundary_client.list_features(1)

    no_env_client = FlagsmithManagementClient(
        api_key="key",
        allowed_project_id=10,
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[]))
        ),
    )
    with pytest.raises(FlagsmithConfigError, match="Allowed Flagsmith environment ID"):
        no_env_client.list_environments(10)

    strict_client = FlagsmithManagementClient(
        api_key="key",
        allowed_project_id=10,
        allowed_environment_id="env-dev-20",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[]))
        ),
    )
    with pytest.raises(FlagsmithBoundaryError, match="allowed project boundary"):
        strict_client.list_features(999)
    with pytest.raises(FlagsmithBoundaryError, match="allowed project boundary"):
        strict_client.list_environments(999)
    with pytest.raises(FlagsmithBoundaryError, match="allowed environment boundary"):
        strict_client.get_allowed_environment_feature_states(10, "env-prod-999")


@pytest.mark.parametrize(
    ("bad_next_url", "expected_error"),
    [
        ("http://api.flagsmith.com/api/v1/projects/?page=2", "non-HTTPS"),
        ("https://evil.example.com/api/v1/projects/?page=2", "unexpected host"),
        ("https://user:pass@api.flagsmith.com/api/v1/projects/?page=2", "embedded credentials"),
        ("https://[invalid-ipv6/projects/?page=2", "Malformed"),
    ],
)
def test_pagination_rejects_unsafe_urls_without_sending_credentials(
    bad_next_url: str, expected_error: str
) -> None:
    """Pagination refuses HTTP, cross-host, credentialed, and malformed URLs before sending headers."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(
                200,
                json={
                    "count": 2,
                    "next": bad_next_url,
                    "results": [{"id": 10, "name": "Expera"}],
                },
            )
        raise AssertionError("Rejected pagination URL must never be requested")

    client = FlagsmithManagementClient(
        api_key="secret-token",
        allowed_project_id=10,
        allowed_environment_id="env-dev-20",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(FlagsmithResponseError, match=expected_error):
        client.list_projects(max_pages=2)
    assert len(calls) == 1


def test_management_client_pagination_truncation() -> None:
    """Pagination stops at max_pages and marks truncated=True."""
    def handler_truncated(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "count": 3,
                "next": "https://api.flagsmith.com/api/v1/projects/?page=2",
                "results": [{"id": 10, "name": "Page1"}],
            },
        )

    client_trunc = FlagsmithManagementClient(
        api_key="key",
        allowed_project_id=10,
        allowed_environment_id="env-dev-20",
        http_client=httpx.Client(transport=httpx.MockTransport(handler_truncated)),
    )
    res = client_trunc.list_projects(max_pages=1)
    assert res.truncated is True
    assert res.pages_fetched == 1


def test_management_client_error_handling_no_secret_leak() -> None:
    """Auth, 404, 500, timeout, and malformed JSON are mapped without leaking keys."""
    secret = "super-secret-mgmt-token"

    def make_client(handler) -> FlagsmithManagementClient:
        return FlagsmithManagementClient(
            api_key=secret,
            allowed_project_id=10,
            allowed_environment_id="env-dev-20",
            http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        )

    with pytest.raises(FlagsmithAuthError) as auth_exc:
        make_client(lambda _: httpx.Response(401, json={"detail": "Invalid"})).list_projects()
    assert secret not in auth_exc.value.message

    with pytest.raises(FlagsmithNotFoundError):
        make_client(lambda _: httpx.Response(404)).list_features(10)

    with pytest.raises(FlagsmithResponseError):
        make_client(lambda _: httpx.Response(500)).list_projects()

    with pytest.raises(FlagsmithResponseError):
        make_client(lambda _: httpx.Response(200, content=b"not-json")).list_projects()

    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    with pytest.raises(FlagsmithTimeoutError):
        make_client(timeout_handler).list_projects()


def test_edge_client_reads_flags_and_handles_errors() -> None:
    """EdgeClient validates SDK-visible flags and handles auth/timeout/schema errors."""
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Environment-Key"] == "edge-env-key"
        return httpx.Response(
            200,
            json=[
                {
                    "id": 101,
                    "feature": {"id": 55, "name": "checkout_exp", "type": "MULTIVARIATE"},
                    "enabled": True,
                    "feature_state_value": "variant_a",
                    "environment": 9,
                }
            ],
        )

    edge_client = FlagsmithEdgeClient(
        environment_key="edge-env-key",
        http_client=httpx.Client(transport=httpx.MockTransport(ok_handler)),
    )
    flags = edge_client.get_environment_flags()
    assert len(flags) == 1
    assert flags[0].feature.name == "checkout_exp"
    assert flags[0].enabled is True

    bad_schema_client = FlagsmithEdgeClient(
        environment_key="edge-env-key",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"not": "a-list"}))
        ),
    )
    with pytest.raises(FlagsmithResponseError):
        bad_schema_client.get_environment_flags()
def test_management_client_rejects_environment_key_path_injection() -> None:
    """Environment keys containing path separators are rejected before HTTP requests."""
    calls: list[httpx.Request] = []
    http_client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: (calls.append(request), httpx.Response(200, json=[]))[1]
        )
    )
    client = FlagsmithManagementClient(
        api_key="key",
        allowed_project_id=10,
        allowed_environment_id="env-dev-20",
        http_client=http_client,
    )

    with pytest.raises(FlagsmithConfigError, match="invalid characters"):
        client.list_environment_feature_states(
            "env-key/../../unexpected",
            project_id=10,
            environment_id="env-dev-20",
        )

    assert calls == []
@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf")])
def test_management_client_rejects_invalid_timeouts(timeout: float) -> None:
    """Management client requires a positive finite timeout."""
    with pytest.raises(FlagsmithConfigError, match="positive finite"):
        FlagsmithManagementClient(api_key="key", timeout_seconds=timeout)
@pytest.mark.parametrize(
    "base_url",
    [
        "http://edge.api.flagsmith.com/api/v1/",
        "https://user:pass@edge.api.flagsmith.com/api/v1/",
    ],
)
def test_edge_client_rejects_unsafe_base_urls(base_url: str) -> None:
    """Edge client rejects insecure or credential-bearing base URLs."""
    with pytest.raises(FlagsmithConfigError):
        FlagsmithEdgeClient(environment_key="key", base_url=base_url)
