"""Typed Pydantic models for Flagsmith Management and Edge API responses."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict


T = TypeVar("T")


class FlagsmithProject(BaseModel):
    """Flagsmith project returned by the Management API."""

    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    organisation: int | None = None
    uuid: str | None = None


class FlagsmithEnvironment(BaseModel):
    """Internal Flagsmith environment model."""

    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    api_key: str | None = None
    project: int | None = None
    use_v2_feature_versioning: bool | None = None


class EnvironmentSummary(BaseModel):
    """Sanitized environment model safe to return from backend HTTP routes."""

    id: int
    name: str
    project: int | None = None
    use_v2_feature_versioning: bool | None = None


class FlagsmithFeature(BaseModel):
    """Feature definition, retaining configuration for deterministic inspection."""

    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    type: str | None = None
    default_enabled: bool | None = None
    initial_value: Any = None
    description: str | None = None
    project: int | None = None

    # Retain API configuration fields without assuming a particular schema.
    # These are inspected by the investigation engine, not blindly trusted.
    multivariate: Any = None
    variations: Any = None
    feature_states: Any = None
    metadata: Any = None


class FlagsmithFeatureState(BaseModel):
    """Environment-specific feature state returned by the Management API."""

    model_config = ConfigDict(extra="ignore")

    id: int
    feature: int | dict[str, Any]
    enabled: bool
    feature_state_value: Any = None
    environment: int | None = None
    feature_segment: int | None = None
    identity: int | None = None


class PaginatedResult(BaseModel, Generic[T]):
    """Explicit pagination wrapper for Management API list calls."""

    items: list[T]
    count: int | None = None
    pages_fetched: int = 1
    truncated: bool = False


class EdgeFeatureInfo(BaseModel):
    """Feature metadata returned by the Flagsmith Edge API."""

    model_config = ConfigDict(extra="ignore")

    id: int
    name: str
    type: str | None = None
    default_enabled: bool | None = None


class EdgeFlagState(BaseModel):
    """SDK-visible evaluated flag state returned by the Edge API."""

    model_config = ConfigDict(extra="ignore")

    id: int | None = None
    feature: EdgeFeatureInfo
    enabled: bool
    feature_state_value: Any = None
    environment: int | None = None