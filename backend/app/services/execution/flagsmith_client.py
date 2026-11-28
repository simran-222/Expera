from urllib.parse import quote, urljoin, urlparse

import httpx

from app.services.flagsmith.models import FlagsmithFeatureState


class FlagsmithExecutionError(RuntimeError):
    """Raised when a constrained Flagsmith update fails."""


class FlagsmithExecutionClient:
    """Narrow client for updating and verifying environment-level flag state."""

    def __init__(
        self,
        api_key: str,
        allowed_environment_id: int,
        base_url: str = "https://api.flagsmith.com/api/v1/",
        timeout_seconds: float = 10.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        parsed = urlparse(base_url)

        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Flagsmith API URL must use HTTPS.")

        if parsed.username or parsed.password:
            raise ValueError("API URL must not contain credentials.")

        if not api_key.strip():
            raise ValueError("Flagsmith organisation API token is required.")

        if allowed_environment_id <= 0:
            raise ValueError("A valid allowed environment ID is required.")

        self._api_key = api_key.strip()
        self._allowed_environment_id = allowed_environment_id
        self._base_url = base_url.rstrip("/") + "/"
        self._hostname = parsed.hostname
        self._port = parsed.port
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(
            timeout=timeout_seconds
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _request(
        self,
        method: str,
        path: str,
        **kwargs,
    ) -> httpx.Response:
        url = urljoin(self._base_url, path)
        parsed = urlparse(url)

        if (
            parsed.scheme != "https"
            or parsed.hostname != self._hostname
            or parsed.port != self._port
        ):
            raise FlagsmithExecutionError(
                "Request URL escaped the configured API host."
            )

        try:
            response = self._client.request(
                method,
                url,
                headers={
                    "Authorization": f"Api-Key {self._api_key}",
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
                **kwargs,
            )
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as exc:
            raise FlagsmithExecutionError(
                f"Flagsmith returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.RequestError as exc:
            raise FlagsmithExecutionError(
                "Flagsmith request failed."
            ) from exc

    @staticmethod
    def _state_path(
        environment_api_key: str,
        feature_state_id: int,
    ) -> str:
        if not environment_api_key.strip():
            raise ValueError("Environment API key is required.")

        if feature_state_id <= 0:
            raise ValueError("Feature-state ID must be positive.")

        env_key = quote(environment_api_key.strip(), safe="")
        return (
            f"environments/{env_key}/featurestates/"
            f"{feature_state_id}/"
        )

    def get_feature_state(
        self,
        environment_api_key: str,
        feature_state_id: int,
    ) -> FlagsmithFeatureState:
        path = self._state_path(
            environment_api_key, feature_state_id
        )
        response = self._request("GET", path)
        return FlagsmithFeatureState.model_validate(response.json())

    def set_enabled(
        self,
        *,
        environment_api_key: str,
        feature_state_id: int,
        expected_feature_id: int,
        enabled: bool,
    ) -> FlagsmithFeatureState:
        """Update only a verified environment-level feature state."""

        current = self.get_feature_state(
            environment_api_key, feature_state_id
        )

        feature_id = (
            current.feature.get("id")
            if isinstance(current.feature, dict)
            else current.feature
        )

        if current.environment != self._allowed_environment_id:
            raise FlagsmithExecutionError(
                "Feature state belongs to another environment."
            )

        if feature_id != expected_feature_id:
            raise FlagsmithExecutionError(
                "Feature state belongs to another feature."
            )

        if current.feature_segment is not None:
            raise FlagsmithExecutionError(
                "Segment overrides cannot be changed by this client."
            )

        path = self._state_path(
            environment_api_key, feature_state_id
        )

        self._request(
            "PATCH",
            path,
            json={"enabled": enabled},
        )

        verified = self.get_feature_state(
            environment_api_key, feature_state_id
        )

        if verified.enabled is not enabled:
            raise FlagsmithExecutionError(
                "Flagsmith update could not be independently verified."
            )

        if (
            verified.environment != self._allowed_environment_id
            or verified.feature_segment is not None
        ):
            raise FlagsmithExecutionError(
                "Post-update state failed boundary verification."
            )

        return verified
