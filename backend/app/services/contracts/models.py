"""Validated Pydantic models for Experiment Integrity Contracts."""

from datetime import date
import math
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class ContractLifecycleState(str, Enum):
    """Lifecycle states for a persisted Experiment Integrity Contract."""

    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class ValidationReadinessState(str, Enum):
    """Deterministic readiness verdicts for contract validation."""

    READY = "READY"
    NOT_READY = "NOT READY"
    REVIEW_REQUIRED = "REVIEW REQUIRED"
    INCOMPLETE = "INCOMPLETE"


class FlagsmithBinding(BaseModel):
    """Explicit binding to a Flagsmith project, environment, and feature flag."""

    project_id: int = Field(..., gt=0)
    environment_id: str = Field(..., min_length=1)
    feature_name: str = Field(..., min_length=1)

    @field_validator("environment_id", "feature_name")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value must not be blank.")
        return cleaned


class VariantAllocation(BaseModel):
    """Expected allocation percentage for a single experiment variant."""

    variant_key: str = Field(..., min_length=1)
    role: Literal["control", "treatment"]
    allocation_percentage: float = Field(..., ge=0.0, le=100.0)

    @field_validator("variant_key")
    @classmethod
    def _strip_key(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("variant_key must not be blank.")
        return cleaned


class ExperimentDefinition(BaseModel):
    """Core experiment hypothesis, variants, and allocation expectations."""

    hypothesis: str = Field(..., min_length=1)
    control_variant: str = Field(..., min_length=1)
    treatment_variant: str = Field(..., min_length=1)
    allocations: list[VariantAllocation] = Field(..., min_length=2)
    start_date: str | None = None
    end_date: str | None = None
    owner: str | None = None

    @field_validator("hypothesis", "control_variant", "treatment_variant")
    @classmethod
    def _strip_required_str(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @model_validator(mode="after")
    def _validate_variants_and_allocations(self) -> "ExperimentDefinition":
        if self.control_variant == self.treatment_variant:
            raise ValueError("control_variant and treatment_variant must be distinct.")

        seen_keys: set[str] = set()
        roles_by_key: dict[str, str] = {}
        total_pct = 0.0

        for alloc in self.allocations:
            if alloc.variant_key in seen_keys:
                raise ValueError(f"Duplicate variant allocation: {alloc.variant_key}")
            seen_keys.add(alloc.variant_key)
            roles_by_key[alloc.variant_key] = alloc.role
            total_pct += alloc.allocation_percentage

        if self.control_variant not in seen_keys:
            raise ValueError("allocations must include control_variant.")
        if self.treatment_variant not in seen_keys:
            raise ValueError("allocations must include treatment_variant.")

        if roles_by_key[self.control_variant] != "control":
            raise ValueError("control_variant must have the control role.")
        if roles_by_key[self.treatment_variant] != "treatment":
            raise ValueError("treatment_variant must have the treatment role.")

        if sum(role == "control" for role in roles_by_key.values()) != 1:
            raise ValueError("Exactly one allocation must have the control role.")
        if sum(role == "treatment" for role in roles_by_key.values()) != 1:
            raise ValueError("Exactly one allocation must have the treatment role.")

        if abs(total_pct - 100.0) > 1e-6:
            raise ValueError("Allocation percentages must sum to 100.0.")

        parsed_start = None
        parsed_end = None

        for field_name in ("start_date", "end_date"):
            value = getattr(self, field_name)
            if value is not None:
                try:
                    parsed = date.fromisoformat(value)
                except (TypeError, ValueError):
                    raise ValueError(
                        f"{field_name} must be a valid ISO date (YYYY-MM-DD)."
                    ) from None

                if parsed.isoformat() != value:
                    raise ValueError(
                        f"{field_name} must use the YYYY-MM-DD format."
                    )

                if field_name == "start_date":
                    parsed_start = parsed
                else:
                    parsed_end = parsed

        if parsed_start and parsed_end and parsed_end < parsed_start:
            raise ValueError("end_date must not precede start_date.")

        return self


class SecondaryMetric(BaseModel):
    """Optional secondary metric definition."""

    name: str = Field(..., min_length=1)
    event_name: str = Field(..., min_length=1)
    definition: str = Field(..., min_length=1)

    @field_validator("name", "event_name", "definition")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Secondary metric fields must not be blank.")
        return cleaned


class MetricsDefinition(BaseModel):
    """Primary and optional secondary metric definitions."""

    primary_metric_name: str = Field(..., min_length=1)
    metric_event_name: str = Field(..., min_length=1)
    metric_definition: str = Field(..., min_length=1)
    expected_measurement_behavior: str = Field(..., min_length=1)
    secondary_metrics: list[SecondaryMetric] = Field(default_factory=list)

    @field_validator(
        "primary_metric_name",
        "metric_event_name",
        "metric_definition",
        "expected_measurement_behavior",
    )
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Metric field must not be blank.")
        return cleaned

    @model_validator(mode="after")
    def _validate_secondary_metric_uniqueness(self) -> "MetricsDefinition":
        names = [metric.name.casefold() for metric in self.secondary_metrics]
        event_names = [
            metric.event_name.casefold() for metric in self.secondary_metrics
        ]

        if len(names) != len(set(names)):
            raise ValueError("Secondary metric names must be unique.")

        if len(event_names) != len(set(event_names)):
            raise ValueError("Secondary metric event names must be unique.")

        return self


class IntegrityExpectations(BaseModel):
    """Explicit, non-assumed integrity requirements for the experiment."""

    require_flag_exists: bool = True
    require_flag_enabled_in_environment: bool = True
    expected_variants: list[str] = Field(..., min_length=2)
    expected_allocations: dict[str, float] = Field(..., min_length=2)
    require_assignment_consistency: bool = True
    identity_requirements: list[str] = Field(..., min_length=1)
    required_events: list[str] = Field(..., min_length=1)
    required_evidence: list[str] = Field(..., min_length=1)
    exposure_metric_relationship: str = Field(..., min_length=1)
    detect_configuration_drift: bool = True
    custom_rules: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("custom_rules")
    @classmethod
    def _validate_custom_rules(cls, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []

        for index, rule in enumerate(rules, start=1):
            if not isinstance(rule, dict):
                raise ValueError("Each custom rule must be a dictionary.")

            if "rule" in rule and "rule_id" not in rule:
                description = rule.get("rule")

                if not isinstance(description, str) or not description.strip():
                    raise ValueError(
                        f"Custom rule {index} must contain a nonblank rule."
                    )

                normalized.append(
                    {
                        "rule_id": f"planner_check_{index}",
                        "description": description.strip(),
                    }
                )
                continue

            rule_id = rule.get("rule_id")
            description = rule.get("description")

            if not isinstance(rule_id, str) or not rule_id.strip():
                raise ValueError(
                    f"Custom rule {index} must have a nonblank rule_id."
                )

            if not isinstance(description, str) or not description.strip():
                raise ValueError(
                    f"Custom rule {index} must have a nonblank description."
                )

            cleaned = {
                "rule_id": rule_id.strip(),
                "description": description.strip(),
            }

            rule_type = rule.get("rule_type")
            if rule_type is not None:
                if not isinstance(rule_type, str) or not rule_type.strip():
                    raise ValueError(
                        f"Custom rule {index} must have a nonblank rule_type."
                    )

                rule_type = rule_type.strip()
                supported_types = {
                    "require_owner",
                    "require_identity_requirement",
                    "require_event",
                }

                if rule_type not in supported_types:
                    raise ValueError(
                        f"Custom rule {index} uses an unsupported rule_type."
                    )

                cleaned["rule_type"] = rule_type

                if rule_type in {
                    "require_identity_requirement",
                    "require_event",
                }:
                    value = rule.get("value")
                    if not isinstance(value, str) or not value.strip():
                        raise ValueError(
                            f"Custom rule {index} requires a nonblank value."
                        )
                    cleaned["value"] = value.strip()

                elif "value" in rule:
                    raise ValueError(
                        f"Custom rule {index} type does not accept a value."
                    )

            elif "value" in rule:
                raise ValueError(
                    f"Custom rule {index} cannot define value without rule_type."
                )

            normalized.append(cleaned)

        return normalized

    @model_validator(mode="after")
    def _validate_expectations(self) -> "IntegrityExpectations":
        cleaned_variants = [v.strip() for v in self.expected_variants if v.strip()]
        if len(cleaned_variants) != len(self.expected_variants):
            raise ValueError("expected_variants must not contain blank entries.")
        if len(set(cleaned_variants)) != len(cleaned_variants):
            raise ValueError("expected_variants must not contain duplicates.")
        self.expected_variants = cleaned_variants

        if set(self.expected_allocations.keys()) != set(cleaned_variants):
            raise ValueError(
                "expected_allocations keys must match expected_variants."
            )
        total = 0.0
        for pct in self.expected_allocations.values():
            if not math.isfinite(pct):
                raise ValueError(
                    "expected_allocations values must be finite numbers."
                )
            if pct < 0.0 or pct > 100.0:
                raise ValueError(
                    "expected_allocations values must be between 0 and 100."
                )
            total += pct
        if abs(total - 100.0) > 1e-6:
            raise ValueError("expected_allocations must sum to 100.0.")

        for field_name in (
            "identity_requirements",
            "required_events",
            "required_evidence",
        ):
            raw_items = getattr(self, field_name)
            items = [item.strip() for item in raw_items]

            if any(not item for item in items):
                raise ValueError(
                    f"{field_name} must not contain blank entries."
                )

            if not items:
                raise ValueError(
                    f"{field_name} must contain at least one non-empty item."
                )

            normalized_items = [item.casefold() for item in items]
            if len(normalized_items) != len(set(normalized_items)):
                raise ValueError(f"{field_name} must not contain duplicates.")

            setattr(self, field_name, items)

        if not self.exposure_metric_relationship.strip():
            raise ValueError("exposure_metric_relationship must not be blank.")
        self.exposure_metric_relationship = self.exposure_metric_relationship.strip()
        return self


class ContractBase(BaseModel):
    """Shared validated fields for creating or updating a contract."""

    experiment_name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    lifecycle_state: ContractLifecycleState = ContractLifecycleState.DRAFT
    flagsmith_binding: FlagsmithBinding
    experiment_definition: ExperimentDefinition
    metrics: MetricsDefinition
    integrity_expectations: IntegrityExpectations

    @field_validator("experiment_name", "description")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @model_validator(mode="after")
    def _validate_cross_section_consistency(self) -> "ContractBase":
        exp_variants = {a.variant_key: a.allocation_percentage for a in self.experiment_definition.allocations}
        if set(self.integrity_expectations.expected_variants) != set(exp_variants.keys()):
            raise ValueError(
                "integrity_expectations.expected_variants must match experiment_definition variants."
            )
        for key, pct in exp_variants.items():
            if abs(self.integrity_expectations.expected_allocations[key] - pct) > 1e-6:
                raise ValueError(
                    f"Allocation mismatch between experiment_definition and integrity_expectations for '{key}'."
                )
        if self.metrics.metric_event_name not in self.integrity_expectations.required_events:
            raise ValueError(
                "integrity_expectations.required_events must include metrics.metric_event_name."
            )
        return self


class ContractCreate(ContractBase):
    """Payload to create a new Experiment Integrity Contract."""


class ContractUpdate(ContractBase):
    """Payload to update an existing Experiment Integrity Contract."""


class ContractRecord(ContractBase):
    """Persisted Experiment Integrity Contract with identity and versioning."""

    contract_id: str
    version: int
    created_at: str
    updated_at: str


class ValidationCheckResult(BaseModel):
    """Single deterministic or live Flagsmith check result."""

    check_name: str
    passed: bool
    severity: Literal["error", "warning", "info"]
    message: str
    source: Literal["local", "flagsmith_management", "flagsmith_edge"]


class ContractValidationResult(BaseModel):
    """Persisted validation outcome for a specific contract version."""

    validation_id: str
    contract_id: str
    contract_version: int
    readiness_state: ValidationReadinessState
    validation_mode: Literal["live", "offline", "partial"]
    flagsmith_live_available: bool
    flag_exists_in_flagsmith: bool | None = None
    validated_at: str
    summary: str
    checks: list[ValidationCheckResult]


class ContractWithLatestValidation(BaseModel):
    """Contract record paired with its latest validation result if available."""

    contract: ContractRecord
    latest_validation: ContractValidationResult | None = None
