"""Read-only client for the Flagsmith Edge (SDK evaluation) API."""

from urllib.parse import urljoin, urlparse

import httpx
from pydantic import ValidationError

from app.services.flagsmith.exceptions import (
    FlagsmithAuthError,
    FlagsmithConfigError,
    FlagsmithResponseError,
    FlagsmithTimeoutError,
)
from app.services.flagsmith.models import EdgeFlagState


class FlagsmithEdgeClient:
    """Typed, read-only HTTP client for Flagsmith Edge API v1."""

    def __init__(
        self,
        environment_key: str,
        base_url: str = "https://edge.api.flagsmith.com/api/v1/",
        timeout_seconds: float = 10.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        cleaned_key = environment_key.strip()
        if not cleaned_key:
            raise FlagsmithConfigError("Flagsmith Edge environment key is not configured.")

        normalized_base = base_url if base_url.endswith("/") else f"{base_url}/"
        parsed_base = urlparse(normalized_base)
        if (
            parsed_base.scheme != "https"
            or not parsed_base.hostname
            or parsed_base.username is not None
            or parsed_base.password is not None
        ):
            raise FlagsmithConfigError(
                "Flagsmith Edge base URL must be valid HTTPS without credentials."
            )

        self._environment_key = cleaned_key
        self._base_url = normalized_base
        self._timeout = timeout_seconds
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(timeout=timeout_seconds)

    def close(self) -> None:
        """Close the underlying HTTP client if owned by this instance."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "FlagsmithEdgeClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _headers(self) -> dict[str, str]:
        return {
            "X-Environment-Key": self._environment_key,
            "Accept": "application/json",
        }

    def get_environment_flags(self) -> list[EdgeFlagState]:
        """Retrieve SDK-visible default flag states for the configured environment."""
        url = urljoin(self._base_url, "flags/")
        try:
            response = self._client.get(
                url, headers=self._headers(), timeout=self._timeout
            )
        except httpx.TimeoutException as exc:
            raise FlagsmithTimeoutError(
                "Flagsmith Edge API request timed out."
            ) from exc
        except httpx.HTTPError as exc:
            raise FlagsmithResponseError(
                f"Flagsmith Edge API transport error: {type(exc).__name__}."
            ) from exc

        if response.status_code in (401, 403):
            raise FlagsmithAuthError(
                "Flagsmith Edge API authentication failed.",
                status_code=response.status_code,
            )
        if response.status_code >= 400:
            raise FlagsmithResponseError(
                f"Flagsmith Edge API returned HTTP {response.status_code}.",
                status_code=response.status_code,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise FlagsmithResponseError(
                "Flagsmith Edge API returned invalid JSON.",
                status_code=response.status_code,
            ) from exc

        if not isinstance(payload, list):
            raise FlagsmithResponseError(
                "Unexpected response structure from Flagsmith Edge API."
            )

        flags: list[EdgeFlagState] = []
        for item in payload:
            try:
                flags.append(EdgeFlagState.model_validate(item))
            except ValidationError as exc:
                raise FlagsmithResponseError(
                    "Malformed flag object in Flagsmith Edge API response."
                ) from exc
        return flags
