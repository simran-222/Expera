"""Read-only client for the Flagsmith Management API with strict boundary guards."""

from typing import Any, TypeVar
import math
from urllib.parse import urljoin, urlparse

import httpx
from pydantic import BaseModel, ValidationError

from app.services.flagsmith.exceptions import (
    FlagsmithAuthError,
    FlagsmithBoundaryError,
    FlagsmithConfigError,
    FlagsmithNotFoundError,
    FlagsmithResponseError,
    FlagsmithTimeoutError,
)
from app.services.flagsmith.models import (
    FlagsmithEnvironment,
    FlagsmithFeature,
    FlagsmithFeatureState,
    FlagsmithProject,
    PaginatedResult,
)

ModelT = TypeVar("ModelT", bound=BaseModel)


class FlagsmithManagementClient:
    """Typed, read-only HTTP client for Flagsmith Management API v1."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.flagsmith.com/api/v1/",
        timeout_seconds: float = 10.0,
        allowed_project_id: int | None = None,
        allowed_environment_id: str | None = None,
        enforce_boundaries: bool = True,
        http_client: httpx.Client | None = None,
    ) -> None:
        cleaned_key = api_key.strip()
        if not cleaned_key:
            raise FlagsmithConfigError("Flagsmith Management API key is not configured.")
        if not isinstance(timeout_seconds, (int, float)) or not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise FlagsmithConfigError("Timeout must be a positive finite number.")

        normalized_base = base_url if base_url.endswith("/") else f"{base_url}/"
        parsed_base = urlparse(normalized_base)
        if (
            parsed_base.scheme != "https"
            or not parsed_base.hostname
            or parsed_base.username is not None
            or parsed_base.password is not None
        ):
            raise FlagsmithConfigError(
                "Flagsmith Management API base URL must be a valid HTTPS URL without credentials."
            )

        self._api_key = cleaned_key
        self._base_url = normalized_base
        self._base_hostname = parsed_base.hostname
        self._base_port = parsed_base.port
        self._timeout = timeout_seconds
        self._allowed_project_id = allowed_project_id
        self._allowed_environment_id = (
            allowed_environment_id.strip() if allowed_environment_id else None
        )
        self._enforce_boundaries = enforce_boundaries
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=timeout_seconds)

    def close(self) -> None:
        """Close the underlying HTTP client if owned by this instance."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "FlagsmithManagementClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Api-Key {self._api_key}",
            "Accept": "application/json",
        }

    def _require_allowed_project(self, project_id: int | None = None) -> int:
        if not self._enforce_boundaries:
            if project_id is None:
                raise FlagsmithConfigError("Project ID is required.")
            return project_id
        if self._allowed_project_id is None:
            raise FlagsmithConfigError(
                "Allowed Flagsmith project ID is not configured."
            )
        if project_id is not None and project_id != self._allowed_project_id:
            raise FlagsmithBoundaryError(
                "Requested project is outside the configured allowed project boundary.",
                status_code=403,
            )
        return self._allowed_project_id

    def _require_allowed_environment(self, environment_id: str | None = None) -> str:
        if not self._enforce_boundaries:
            if not environment_id or not environment_id.strip():
                raise FlagsmithConfigError("Environment ID is required.")
            return environment_id.strip()
        if not self._allowed_environment_id:
            raise FlagsmithConfigError(
                "Allowed Flagsmith environment ID is not configured."
            )
        if environment_id is not None and environment_id.strip() != self._allowed_environment_id:
            raise FlagsmithBoundaryError(
                "Requested environment is outside the configured allowed environment boundary.",
                status_code=403,
            )
        return self._allowed_environment_id

    @staticmethod
    def _env_matches(env: FlagsmithEnvironment, allowed_env_id: str) -> bool:
        return env.api_key == allowed_env_id or str(env.id) == allowed_env_id

    def _validate_request_url(self, url: str) -> None:
        try:
            parsed = urlparse(url)
        except ValueError as exc:
            raise FlagsmithResponseError("Malformed Flagsmith pagination URL.") from exc

        if parsed.scheme != "https":
            raise FlagsmithResponseError(
                "Refusing non-HTTPS Flagsmith request or pagination URL."
            )
        if (
            not parsed.hostname
            or parsed.hostname != self._base_hostname
            or parsed.port != self._base_port
        ):
            raise FlagsmithResponseError(
                "Refusing to follow pagination link to an unexpected host."
            )
        if parsed.username is not None or parsed.password is not None:
            raise FlagsmithResponseError(
                "Refusing Flagsmith URL containing embedded credentials."
            )

    def _request_json(
        self, url: str, params: dict[str, Any] | None = None
    ) -> Any:
        self._validate_request_url(url)

        try:
            response = self._client.get(
                url,
                headers=self._headers(),
                params=params,
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise FlagsmithTimeoutError(
                "Flagsmith Management API request timed out."
            ) from exc
        except httpx.HTTPError as exc:
            raise FlagsmithResponseError(
                f"Flagsmith Management API transport error: {type(exc).__name__}."
            ) from exc

        if response.status_code in (401, 403):
            raise FlagsmithAuthError(
                "Flagsmith Management API authentication failed.",
                status_code=response.status_code,
            )
        if response.status_code == 404:
            raise FlagsmithNotFoundError(
                "Requested Flagsmith resource was not found.",
                status_code=404,
            )
        if response.status_code >= 400:
            raise FlagsmithResponseError(
                f"Flagsmith Management API returned HTTP {response.status_code}.",
                status_code=response.status_code,
            )

        try:
            return response.json()
        except ValueError as exc:
            raise FlagsmithResponseError(
                "Flagsmith Management API returned invalid JSON.",
                status_code=response.status_code,
            ) from exc

    def _get_paginated(
        self,
        path: str,
        model_cls: type[ModelT],
        params: dict[str, Any] | None = None,
        max_pages: int = 10,
    ) -> PaginatedResult[ModelT]:
        url = urljoin(self._base_url, path.lstrip("/"))
        items: list[ModelT] = []
        total_count: int | None = None
        pages_fetched = 0
        next_url: str | None = url
        next_params = params

        while next_url and pages_fetched < max_pages:
            payload = self._request_json(next_url, params=next_params)
            pages_fetched += 1
            next_params = None

            if isinstance(payload, list):
                raw_results = payload
                next_url = None
                total_count = len(raw_results)
            elif isinstance(payload, dict) and isinstance(payload.get("results"), list):
                raw_results = payload["results"]
                next_val = payload.get("next")
                next_url = str(next_val) if next_val else None
                count_val = payload.get("count")
                total_count = int(count_val) if isinstance(count_val, int) else total_count
            else:
                raise FlagsmithResponseError(
                    "Unexpected response structure from Flagsmith Management API."
                )

            for raw_item in raw_results:
                try:
                    items.append(model_cls.model_validate(raw_item))
                except ValidationError as exc:
                    raise FlagsmithResponseError(
                        f"Malformed {model_cls.__name__} item in Flagsmith response."
                    ) from exc

        return PaginatedResult[ModelT](
            items=items,
            count=total_count,
            pages_fetched=pages_fetched,
            truncated=bool(next_url),
        )

    def list_projects(self, max_pages: int = 5) -> PaginatedResult[FlagsmithProject]:
        """Retrieve accessible projects, constrained to the allowed project when enforced."""
        allowed_project_id = self._require_allowed_project() if self._enforce_boundaries else None
        result = self._get_paginated("projects/", FlagsmithProject, max_pages=max_pages)
        if allowed_project_id is not None:
            filtered = [p for p in result.items if p.id == allowed_project_id]
            return PaginatedResult[FlagsmithProject](
                items=filtered,
                count=len(filtered),
                pages_fetched=result.pages_fetched,
                truncated=result.truncated,
            )
        return result

    def list_environments(
        self, project_id: int, max_pages: int = 5
    ) -> PaginatedResult[FlagsmithEnvironment]:
        """Retrieve environments for the allowed project, constrained to allowed environment."""
        self._require_allowed_project(project_id)
        allowed_env_id = (
            self._require_allowed_environment() if self._enforce_boundaries else None
        )
        result = self._get_paginated(
            "environments/",
            FlagsmithEnvironment,
            params={"project": project_id},
            max_pages=max_pages,
        )
        if allowed_env_id is not None:
            filtered = [
                e
                for e in result.items
                if self._env_matches(e, allowed_env_id)
                and (e.project is None or e.project == project_id)
            ]
            return PaginatedResult[FlagsmithEnvironment](
                items=filtered,
                count=len(filtered),
                pages_fetched=result.pages_fetched,
                truncated=result.truncated,
            )
        return result

    def list_features(
        self, project_id: int, max_pages: int = 10
    ) -> PaginatedResult[FlagsmithFeature]:
        """Retrieve features defined in the allowed Flagsmith project."""
        self._require_allowed_project(project_id)
        return self._get_paginated(
            f"projects/{project_id}/features/",
            FlagsmithFeature,
            max_pages=max_pages,
        )

    def list_environment_feature_states(
        self,
        environment_api_key: str,
        max_pages: int = 10,
        project_id: int | None = None,
        environment_id: str | None = None,
    ) -> PaginatedResult[FlagsmithFeatureState]:
        """Retrieve feature states for an environment key within allowed boundaries."""
        if self._enforce_boundaries:
            self._require_allowed_project(project_id)
            self._require_allowed_environment(environment_id)
        cleaned_env_key = environment_api_key.strip()
        if not cleaned_env_key:
            raise FlagsmithConfigError("Environment API key is required.")
        if "/" in cleaned_env_key or "\\" in cleaned_env_key or any(
            ord(char) < 32 for char in cleaned_env_key
        ):
            raise FlagsmithConfigError("Environment API key contains invalid characters.")
        return self._get_paginated(
            f"environments/{cleaned_env_key}/featurestates/",
            FlagsmithFeatureState,
            max_pages=max_pages,
        )

    def get_allowed_environment_feature_states(
        self, project_id: int, environment_id: str, max_pages: int = 10
    ) -> PaginatedResult[FlagsmithFeatureState]:
        """Resolve the allowed environment server-side and retrieve its feature states."""
        self._require_allowed_project(project_id)
        self._require_allowed_environment(environment_id)
        envs = self.list_environments(project_id)
        target = next(
            (e for e in envs.items if self._env_matches(e, environment_id)), None
        )
        if target is None or not target.api_key:
            raise FlagsmithNotFoundError(
                "Allowed environment not found or missing API key for inspection.",
                status_code=404,
            )
        return self.list_environment_feature_states(
            target.api_key,
            max_pages=max_pages,
            project_id=project_id,
            environment_id=environment_id,
        )
