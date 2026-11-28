"""Typed exceptions for Flagsmith API clients (never include secrets)."""


class FlagsmithError(Exception):
    """Base exception for Flagsmith integration errors."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class FlagsmithConfigError(FlagsmithError):
    """Raised when required Flagsmith credentials or boundary settings are missing."""


class FlagsmithBoundaryError(FlagsmithError):
    """Raised when a request targets a project or environment outside allowed boundaries."""


class FlagsmithAuthError(FlagsmithError):
    """Raised when Flagsmith rejects authentication or authorization (401/403)."""


class FlagsmithNotFoundError(FlagsmithError):
    """Raised when a requested Flagsmith resource is not found (404)."""


class FlagsmithTimeoutError(FlagsmithError):
    """Raised when a Flagsmith API request times out."""


class FlagsmithResponseError(FlagsmithError):
    """Raised when Flagsmith returns an unexpected HTTP status or malformed payload."""
