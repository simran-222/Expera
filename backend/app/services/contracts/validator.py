"""Contract boundary enforcement and deterministic + Flagsmith live validation."""

from datetime import datetime, timezone
from uuid import uuid4

from app.core.config import Settings
from app.services.contracts.models import (
    ContractRecord,
    ContractValidationResult,
    FlagsmithBinding,
    ValidationCheckResult,
    ValidationReadinessState,
)
from app.services.flagsmith.edge_client import FlagsmithEdgeClient
from app.services.flagsmith.exceptions import (
    FlagsmithBoundaryError,
    FlagsmithConfigError,
    FlagsmithError,
)
from app.services.flagsmith.management_client import FlagsmithManagementClient


def enforce_contract_boundary(binding: FlagsmithBinding, settings: Settings) -> None:
    """Verify contract binding matches the configured allowed project & environment."""
    if not settings.has_boundary_config:
        raise FlagsmithConfigError(
            "Allowed Flagsmith project ID and environment ID must be configured."
        )
    if binding.project_id != settings.flagsmith_project_id:
        raise FlagsmithBoundaryError(
            "Contract project_id is outside the configured allowed project boundary.",
            status_code=403,
        )
    if binding.environment_id != settings.flagsmith_environment_id:
        raise FlagsmithBoundaryError(
            "Contract environment_id is outside the configured allowed environment boundary.",
            status_code=403,
        )


def _build_default_management_client(
    settings: Settings,
) -> FlagsmithManagementClient | None:
    if not settings.has_management_credentials or not settings.flagsmith_api_key:
        return None
    if not settings.has_boundary_config:
        return None
    return FlagsmithManagementClient(
        api_key=settings.flagsmith_api_key.get_secret_value(),
        base_url=settings.flagsmith_api_base_url,
        timeout_seconds=settings.flagsmith_timeout_seconds,
        allowed_project_id=settings.flagsmith_project_id,
        allowed_environment_id=settings.flagsmith_environment_id,
        enforce_boundaries=True,
    )


def _build_default_edge_client(settings: Settings) -> FlagsmithEdgeClient | None:
    if not settings.has_edge_credentials or not settings.flagsmith_environment_key:
        return None
    return FlagsmithEdgeClient(
        environment_key=settings.flagsmith_environment_key.get_secret_value(),
        base_url=settings.flagsmith_edge_base_url,
        timeout_seconds=settings.flagsmith_timeout_seconds,
    )


def validate_contract(
    contract: ContractRecord,
    settings: Settings,
    management_client: FlagsmithManagementClient | None = None,
    edge_client: FlagsmithEdgeClient | None = None,
) -> ContractValidationResult:
    """Validate contract structure, boundaries, and read-only Flagsmith state."""
    checks: list[ValidationCheckResult] = []
    local_failed = False

    # 1. Boundary check
    try:
        enforce_contract_boundary(contract.flagsmith_binding, settings)
        checks.append(
            ValidationCheckResult(
                check_name="boundary_binding",
                passed=True,
                severity="info",
                message=(
                    f"Binding matches configured project {settings.flagsmith_project_id} "
                    f"and environment {settings.flagsmith_environment_id}."
                ),
                source="local",
            )
        )
    except FlagsmithError as exc:
        local_failed = True
        checks.append(
            ValidationCheckResult(
                check_name="boundary_binding",
                passed=False,
                severity="error",
                message=exc.message,
                source="local",
            )
        )

    # 2. Local schema & expectation checks
    total_alloc = sum(
        a.allocation_percentage for a in contract.experiment_definition.allocations
    )
    alloc_ok = abs(total_alloc - 100.0) <= 1e-6
    if not alloc_ok:
        local_failed = True
    checks.append(
        ValidationCheckResult(
            check_name="allocation_sum",
            passed=alloc_ok,
            severity="info" if alloc_ok else "error",
            message=f"Variant allocations sum to {total_alloc:.1f}%.",
            source="local",
        )
    )

    exp = contract.integrity_expectations
    explicit_ok = bool(
        exp.identity_requirements
        and exp.required_events
        and exp.required_evidence
        and exp.exposure_metric_relationship
    )
    if not explicit_ok:
        local_failed = True
    checks.append(
        ValidationCheckResult(
            check_name="explicit_expectations",
            passed=explicit_ok,
            severity="info" if explicit_ok else "error",
            message="Explicit identity, event, evidence, and relationship rules defined.",
            source="local",
        )
    )

    # 3. Live Flagsmith Management API read-only validation
    flagsmith_live_available = False
    flag_exists: bool | None = None
    flag_missing_failure = False
    env_review_needed = False

    owns_mgmt = management_client is None
    active_mgmt = management_client or _build_default_management_client(settings)

    if active_mgmt is None:
        checks.append(
            ValidationCheckResult(
                check_name="flagsmith_management_availability",
                passed=False,
                severity="warning",
                message=(
                    "Live Flagsmith Management API validation unavailable "
                    "(credentials or boundaries not configured)."
                ),
                source="flagsmith_management",
            )
        )
    else:
        try:
            features_res = active_mgmt.list_features(
                contract.flagsmith_binding.project_id
            )
            flagsmith_live_available = True
            matched_feature = next(
                (
                    f
                    for f in features_res.items
                    if f.name == contract.flagsmith_binding.feature_name
                ),
                None,
            )
            if matched_feature is None:
                flag_exists = False
                if exp.require_flag_exists:
                    flag_missing_failure = True
                checks.append(
                    ValidationCheckResult(
                        check_name="flagsmith_feature_exists",
                        passed=not exp.require_flag_exists,
                        severity="error" if exp.require_flag_exists else "warning",
                        message=(
                            f"Feature '{contract.flagsmith_binding.feature_name}' was not found "
                            f"in Flagsmith project {contract.flagsmith_binding.project_id}."
                        ),
                        source="flagsmith_management",
                    )
                )
            else:
                flag_exists = True
                checks.append(
                    ValidationCheckResult(
                        check_name="flagsmith_feature_exists",
                        passed=True,
                        severity="info",
                        message=(
                            f"Feature '{matched_feature.name}' (ID: {matched_feature.id}, "
                            f"type: {matched_feature.type or 'unknown'}) exists in Flagsmith."
                        ),
                        source="flagsmith_management",
                    )
                )

                states_res = active_mgmt.get_allowed_environment_feature_states(
                    contract.flagsmith_binding.project_id,
                    contract.flagsmith_binding.environment_id,
                )
                matched_state = next(
                    (
                        s
                        for s in states_res.items
                        if (
                            s.feature == matched_feature.id
                            or (
                                isinstance(s.feature, dict)
                                and s.feature.get("id") == matched_feature.id
                            )
                        )
                        and s.feature_segment is None
                        and s.identity is None
                    ),
                    None,
                )
                if matched_state is None:
                    env_review_needed = True
                    checks.append(
                        ValidationCheckResult(
                            check_name="flagsmith_environment_state",
                            passed=False,
                            severity="warning",
                            message=(
                                "Feature exists in project, but default environment state "
                                "could not be confirmed in the target environment."
                            ),
                            source="flagsmith_management",
                        )
                    )
                elif exp.require_flag_enabled_in_environment and not matched_state.enabled:
                    env_review_needed = True
                    checks.append(
                        ValidationCheckResult(
                            check_name="flagsmith_environment_state",
                            passed=False,
                            severity="warning",
                            message=(
                                f"Feature '{matched_feature.name}' is currently disabled "
                                "in the target Development environment."
                            ),
                            source="flagsmith_management",
                        )
                    )
                else:
                    checks.append(
                        ValidationCheckResult(
                            check_name="flagsmith_environment_state",
                            passed=True,
                            severity="info",
                            message=(
                                f"Feature '{matched_feature.name}' environment state confirmed "
                                f"(enabled={matched_state.enabled})."
                            ),
                            source="flagsmith_management",
                        )
                    )
        except FlagsmithError as exc:
            flagsmith_live_available = False
            checks.append(
                ValidationCheckResult(
                    check_name="flagsmith_management_availability",
                    passed=False,
                    severity="warning",
                    message=f"Live Management API check failed: {exc.message}",
                    source="flagsmith_management",
                )
            )
        finally:
            if owns_mgmt:
                active_mgmt.close()

    # 4. Optional Edge API read-only visibility check
    owns_edge = edge_client is None
    active_edge = edge_client or _build_default_edge_client(settings)
    if active_edge is not None:
        try:
            edge_flags = active_edge.get_environment_flags()
            edge_match = next(
                (
                    ef
                    for ef in edge_flags
                    if ef.feature.name == contract.flagsmith_binding.feature_name
                ),
                None,
            )
            if edge_match is None:
                checks.append(
                    ValidationCheckResult(
                        check_name="flagsmith_edge_visibility",
                        passed=False,
                        severity="warning",
                        message=(
                            f"Feature '{contract.flagsmith_binding.feature_name}' is not "
                            "visible in the Edge API environment flags response."
                        ),
                        source="flagsmith_edge",
                    )
                )
                if flag_exists:
                    env_review_needed = True
            else:
                checks.append(
                    ValidationCheckResult(
                        check_name="flagsmith_edge_visibility",
                        passed=True,
                        severity="info",
                        message=(
                            f"Edge API confirms feature '{edge_match.feature.name}' "
                            f"is visible (enabled={edge_match.enabled})."
                        ),
                        source="flagsmith_edge",
                    )
                )
        except FlagsmithError as exc:
            checks.append(
                ValidationCheckResult(
                    check_name="flagsmith_edge_visibility",
                    passed=False,
                    severity="warning",
                    message=f"Edge API check failed: {exc.message}",
                    source="flagsmith_edge",
                )
            )
        finally:
            if owns_edge:
                active_edge.close()

    # 5. Deterministic readiness verdict (no arbitrary scores)
    if local_failed or flag_missing_failure:
        readiness = ValidationReadinessState.NOT_READY
        summary = (
            "Contract failed structural, boundary, or required Flagsmith feature existence checks."
        )
    elif not flagsmith_live_available:
        readiness = ValidationReadinessState.REVIEW_REQUIRED
        summary = (
            "Local contract checks passed, but live Flagsmith verification is unavailable."
        )
    elif env_review_needed:
        readiness = ValidationReadinessState.REVIEW_REQUIRED
        summary = (
            "Feature exists in Flagsmith, but environment state or Edge visibility requires review."
        )
    else:
        readiness = ValidationReadinessState.READY
        summary = (
            "Contract passed all local structural, boundary, and live Flagsmith read-only checks."
        )

    validation_mode = "live" if flagsmith_live_available else "offline"

    return ContractValidationResult(
        validation_id=str(uuid4()),
        contract_id=contract.contract_id,
        contract_version=contract.version,
        readiness_state=readiness,
        validation_mode=validation_mode,
        flagsmith_live_available=flagsmith_live_available,
        flag_exists_in_flagsmith=flag_exists,
        validated_at=datetime.now(timezone.utc).isoformat(),
        summary=summary,
        checks=checks,
    )
