"""Deterministic, evidence-backed experiment integrity investigations."""

from datetime import datetime, timezone
from typing import Any

from app.services.custom_rules.evaluator import evaluate_custom_rules

from app.services.investigation.models import (
    EvidenceRecord,
    EvidenceSource,
    FindingSeverity,
    FindingStatus,
    InvestigationFinding,
    InvestigationReadiness,
    InvestigationReport,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _dump(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump()
    return value if isinstance(value, dict) else {}


def _feature_name(feature: Any) -> str | None:
    return getattr(feature, "name", None)


class InvestigationEngine:
    """Evaluate experiment contracts against available, verifiable evidence."""

    def investigate(
        self,
        contract: Any,
        management_client: Any | None = None,
        edge_client: Any | None = None,
    ) -> InvestigationReport:
        started_at = _utc_now()
        findings: list[InvestigationFinding] = []
        evidence: list[EvidenceRecord] = []
        unverified: list[str] = []
        errors: list[str] = []

        contract_id = str(getattr(contract, "contract_id", "unknown"))
        contract_version = int(getattr(contract, "version", 1))

        def record(
            source: EvidenceSource,
            check_name: str,
            description: str,
            observed: Any = None,
        ) -> str:
            item = EvidenceRecord(
                source=source,
                check_name=check_name,
                description=description,
                observed_value=observed,
            )
            evidence.append(item)
            return item.id

        def finding(
            check_name: str,
            status: FindingStatus,
            severity: FindingSeverity,
            title: str,
            explanation: str,
            expected: Any = None,
            observed: Any = None,
            evidence_ids: list[str] | None = None,
            recommendation: str | None = None,
        ) -> None:
            findings.append(
                InvestigationFinding(
                    check_name=check_name,
                    status=status,
                    severity=severity,
                    title=title,
                    explanation=explanation,
                    expected=expected,
                    observed=observed,
                    evidence_ids=evidence_ids or [],
                    recommendation=recommendation,
                )
            )

        def mark_unverified(
            check_name: str,
            title: str,
            explanation: str,
            recommendation: str | None = None,
            severity: FindingSeverity = FindingSeverity.MEDIUM,
        ) -> None:
            unverified.append(check_name)
            eid = record(
                EvidenceSource.MISSING,
                check_name,
                explanation,
            )
            finding(
                check_name,
                FindingStatus.UNVERIFIED,
                severity,
                title,
                explanation,
                evidence_ids=[eid],
                recommendation=recommendation,
            )

        # ---------------------------------------------------------
        # Contract evidence
        # ---------------------------------------------------------
        record(
            EvidenceSource.CONTRACT,
            "contract_loaded",
            "Investigation received the persisted experiment contract.",
            {
                "contract_id": contract_id,
                "version": contract_version,
            },
        )

        binding = _dump(getattr(contract, "flagsmith_binding", None))
        project_id = binding.get("project_id")
        environment_id = binding.get("environment_id")
        feature_name = binding.get("feature_name")

        experiment = _dump(getattr(contract, "experiment_definition", None))
        expectations = _dump(getattr(contract, "integrity_expectations", None))
        metrics = _dump(getattr(contract, "metrics", None))

        if not project_id or not environment_id or not feature_name:
            eid = record(
                EvidenceSource.MISSING,
                "feature_binding",
                "The contract binding is incomplete.",
                binding,
            )
            finding(
                "feature_binding",
                FindingStatus.FAIL,
                FindingSeverity.HIGH,
                "Contract binding is incomplete",
                "Project, environment and feature must all be explicitly bound.",
                observed=binding,
                evidence_ids=[eid],
                recommendation="Complete the Flagsmith project, environment and feature binding.",
            )
        else:
            eid = record(
                EvidenceSource.CONTRACT,
                "feature_binding",
                "Contract contains a complete explicit Flagsmith binding.",
                binding,
            )
            finding(
                "feature_binding",
                FindingStatus.PASS,
                FindingSeverity.INFO,
                "Contract binding is defined",
                "The contract identifies a project, environment and feature.",
                observed=binding,
                evidence_ids=[eid],
            )

        # Contract-only consistency checks. These assess the contract,
        # not whether the live Flagsmith configuration matches it.
        expected_variants = expectations.get("expected_variants", [])
        expected_allocations = expectations.get("expected_allocations", {})
        control_variant = experiment.get("control_variant")
        treatment_variant = experiment.get("treatment_variant")

        variant_contract_ok = (
            bool(control_variant)
            and bool(treatment_variant)
            and control_variant != treatment_variant
            and control_variant in expected_variants
            and treatment_variant in expected_variants
            and len(expected_variants) >= 2
        )

        eid = record(
            EvidenceSource.CONTRACT,
            "contract_variant_definition",
            "Variant definitions and roles were assessed from the contract.",
            {
                "control": control_variant,
                "treatment": treatment_variant,
                "expected_variants": expected_variants,
            },
        )

        finding(
            "contract_variant_definition",
            FindingStatus.PASS if variant_contract_ok else FindingStatus.FAIL,
            FindingSeverity.INFO if variant_contract_ok else FindingSeverity.HIGH,
            "Contract variant definitions are consistent"
            if variant_contract_ok
            else "Contract variant definitions are inconsistent",
            "Contract identifies distinct control and treatment variants."
            if variant_contract_ok
            else "The contract does not consistently identify its control and treatment variants.",
            observed={
                "control": control_variant,
                "treatment": treatment_variant,
                "expected_variants": expected_variants,
            },
            evidence_ids=[eid],
        )

        allocations_valid = (
            isinstance(expected_allocations, dict)
            and set(expected_allocations) == set(expected_variants)
            and abs(sum(expected_allocations.values()) - 100.0) <= 1e-6
            and all(
                isinstance(pct, (int, float)) and 0 <= pct <= 100
                for pct in expected_allocations.values()
            )
        )

        eid = record(
            EvidenceSource.CONTRACT,
            "contract_allocation_definition",
            "Allocation declarations were checked for internal consistency.",
            expected_allocations,
        )
        finding(
            "contract_allocation_definition",
            FindingStatus.PASS if allocations_valid else FindingStatus.FAIL,
            FindingSeverity.INFO if allocations_valid else FindingSeverity.HIGH,
            "Contract allocations are internally consistent"
            if allocations_valid
            else "Contract allocation declarations are inconsistent",
            "Contract allocation percentages sum to 100 and match its variants."
            if allocations_valid
            else "Contract allocations do not satisfy the contract's own consistency requirements.",
            expected=100.0,
            observed=(
                sum(expected_allocations.values())
                if isinstance(expected_allocations, dict)
                else None
            ),
            evidence_ids=[eid],
        )

        # ---------------------------------------------------------
        # Management API feature lookup
        # ---------------------------------------------------------
        management_feature = None
        management_state = None

        if management_client is None:
            mark_unverified(
                "management_feature_exists",
                "Management API unavailable",
                "The Management API client was not available.",
                "Configure a read-only Management API connection.",
            )
        elif not project_id or not feature_name:
            mark_unverified(
                "management_feature_exists",
                "Feature lookup unavailable",
                "The contract binding is insufficient for feature lookup.",
            )
        else:
            try:
                result = management_client.list_features(project_id)
                matches = [
                    item for item in result.items
                    if _feature_name(item) == feature_name
                ]

                if len(matches) != 1:
                    eid = record(
                        EvidenceSource.MANAGEMENT_API,
                        "management_feature_exists",
                        "Feature lookup returned a non-unique result.",
                        {"matches": len(matches)},
                    )
                    finding(
                        "management_feature_exists",
                        FindingStatus.FAIL,
                        FindingSeverity.HIGH,
                        "Bound feature not found uniquely",
                        "The bound feature could not be uniquely identified in the allowed project.",
                        expected=feature_name,
                        observed=len(matches),
                        evidence_ids=[eid],
                    )
                else:
                    management_feature = matches[0]
                    eid = record(
                        EvidenceSource.MANAGEMENT_API,
                        "management_feature_exists",
                        "Bound feature was retrieved from the Management API.",
                        management_feature.model_dump(),
                    )
                    finding(
                        "management_feature_exists",
                        FindingStatus.PASS,
                        FindingSeverity.INFO,
                        "Bound feature exists",
                        "The bound feature was found in the allowed project.",
                        expected=feature_name,
                        observed=management_feature.name,
                        evidence_ids=[eid],
                    )

                    actual_type = management_feature.type
                    expected_type = "MULTIVARIATE"
                    type_ok = actual_type == expected_type
                    eid = record(
                        EvidenceSource.MANAGEMENT_API,
                        "feature_type",
                        "Feature type was retrieved and compared.",
                        actual_type,
                    )
                    finding(
                        "feature_type",
                        FindingStatus.PASS if type_ok else FindingStatus.FAIL,
                        FindingSeverity.INFO if type_ok else FindingSeverity.HIGH,
                        "Multivariate feature confirmed"
                        if type_ok
                        else "Feature type does not meet experiment requirement",
                        "Management API reports a multivariate feature."
                        if type_ok
                        else "The retrieved feature type is not MULTIVARIATE.",
                        expected=expected_type,
                        observed=actual_type,
                        evidence_ids=[eid],
                    )

            except Exception as exc:
                errors.append(f"Management lookup: {type(exc).__name__}")
                mark_unverified(
                    "management_feature_exists",
                    "Management lookup failed",
                    "Feature configuration could not be reliably retrieved.",
                    "Review the configured Management API connection.",
                    FindingSeverity.HIGH,
                )

        # ---------------------------------------------------------
        # Environment feature state
        # ---------------------------------------------------------
        if management_client is None or not project_id or not environment_id:
            mark_unverified(
                "environment_feature_state",
                "Environment state unavailable",
                "A bound project, environment and Management API client are required.",
            )
        elif management_feature is None:
            mark_unverified(
                "environment_feature_state",
                "Environment state not assessed",
                "Environment state was not assessed because the bound feature was not confirmed.",
            )
        else:
            try:
                result = management_client.get_allowed_environment_feature_states(
                    project_id,
                    environment_id,
                )
                matches = [
                    state
                    for state in result.items
                    if (
                        state.feature == management_feature.id
                        or (
                            isinstance(state.feature, dict)
                            and state.feature.get("id") == management_feature.id
                        )
                    )
                ]

                if len(matches) != 1:
                    eid = record(
                        EvidenceSource.MANAGEMENT_API,
                        "environment_feature_state",
                        "Environment feature-state lookup completed.",
                        {"matches": len(matches)},
                    )
                    finding(
                        "environment_feature_state",
                        FindingStatus.REVIEW,
                        FindingSeverity.HIGH,
                        "Environment state is ambiguous",
                        "A unique environment feature state was not returned.",
                        observed=len(matches),
                        evidence_ids=[eid],
                    )
                else:
                    management_state = matches[0]
                    observed_enabled = management_state.enabled
                    require_enabled = expectations.get(
                        "require_flag_enabled_in_environment", True
                    )
                    enabled_ok = (
                        observed_enabled is True
                        if require_enabled
                        else True
                    )

                    eid = record(
                        EvidenceSource.MANAGEMENT_API,
                        "environment_feature_state",
                        "Environment feature state was retrieved.",
                        management_state.model_dump(),
                    )
                    finding(
                        "environment_feature_state",
                        FindingStatus.PASS if enabled_ok else FindingStatus.FAIL,
                        FindingSeverity.INFO if enabled_ok else FindingSeverity.HIGH,
                        "Feature is enabled in the bound environment"
                        if enabled_ok
                        else "Feature is not enabled in the bound environment",
                        "The contract requires an enabled feature and the observed state is enabled."
                        if enabled_ok
                        else "The contract requires an enabled feature but the observed state is disabled.",
                        expected=True if require_enabled else "No enabled-state requirement",
                        observed=observed_enabled,
                        evidence_ids=[eid],
                    )

            except Exception as exc:
                errors.append(f"Environment state: {type(exc).__name__}")
                mark_unverified(
                    "environment_feature_state",
                    "Environment state lookup failed",
                    "Environment state could not be reliably retrieved.",
                    severity=FindingSeverity.HIGH,
                )

        # ---------------------------------------------------------
        # Edge visibility
        # ---------------------------------------------------------
        if edge_client is None:
            mark_unverified(
                "edge_visibility",
                "Edge visibility unavailable",
                "The Edge API client was not available.",
            )
        elif not feature_name:
            mark_unverified(
                "edge_visibility",
                "Edge lookup unavailable",
                "The contract does not provide a feature name.",
            )
        else:
            try:
                edge_flags = edge_client.get_environment_flags()
                matches = [
                    flag for flag in edge_flags
                    if getattr(flag.feature, "name", None) == feature_name
                ]

                if len(matches) != 1:
                    eid = record(
                        EvidenceSource.EDGE_API,
                        "edge_visibility",
                        "Edge lookup completed.",
                        {"matches": len(matches)},
                    )
                    finding(
                        "edge_visibility",
                        FindingStatus.FAIL,
                        FindingSeverity.HIGH,
                        "Bound feature not uniquely visible through Edge",
                        "The feature was not uniquely returned by the Edge API.",
                        expected=feature_name,
                        observed=len(matches),
                        evidence_ids=[eid],
                    )
                else:
                    flag = matches[0]
                    eid = record(
                        EvidenceSource.EDGE_API,
                        "edge_visibility",
                        "Bound feature was retrieved through the Edge API.",
                        flag.model_dump(),
                    )
                    finding(
                        "edge_visibility",
                        FindingStatus.PASS,
                        FindingSeverity.INFO,
                        "Feature is Edge-visible",
                        "The feature was retrieved through the Edge API.",
                        observed={
                            "enabled": flag.enabled,
                            "value": flag.feature_state_value,
                        },
                        evidence_ids=[eid],
                    )
            except Exception as exc:
                errors.append(f"Edge lookup: {type(exc).__name__}")
                mark_unverified(
                    "edge_visibility",
                    "Edge lookup failed",
                    "The feature could not be reliably retrieved from Edge.",
                    severity=FindingSeverity.HIGH,
                )

        # ---------------------------------------------------------
        # Checks that current sources cannot establish authoritatively
        # ---------------------------------------------------------
        # Inspect variation configuration only when the Management API
        # feature object provides an explicitly interpretable representation.
        variation_check = "live_variation_configuration"
        raw_variations = None
        if management_feature is not None:
            raw_variations = (
                getattr(management_feature, "variations", None)
                or getattr(management_feature, "multivariate", None)
            )

        expected_variants = expectations.get("expected_variants", [])
        expected_allocations = expectations.get("expected_allocations", {})
        observed_variations = None

        def parse_variations(raw):
            if isinstance(raw, dict):
                for container_key in ("variations", "variants", "multivariate"):
                    nested = raw.get(container_key)
                    if nested is not None:
                        parsed = parse_variations(nested)
                        if parsed is not None:
                            return parsed
                raw = [raw]
            if not isinstance(raw, list) or not raw:
                return None

            parsed = {}
            for item in raw:
                if not isinstance(item, dict):
                    return None
                key = next(
                    (
                        item[name]
                        for name in ("variant_key", "key", "name")
                        if isinstance(item.get(name), str)
                    ),
                    None,
                )
                percentage = next(
                    (
                        item[name]
                        for name in ("percentage", "allocation_percentage", "allocation", "weight")
                        if isinstance(item.get(name), (int, float))
                        and not isinstance(item.get(name), bool)
                    ),
                    None,
                )
                if key is None or percentage is None or key in parsed:
                    return None
                parsed[key] = percentage
            return parsed or None

        observed_variations = parse_variations(raw_variations)

        if observed_variations is None:
            mark_unverified(
                variation_check,
                "Live variation configuration unverified",
                "The retrieved feature did not contain variation data in a supported, authoritative key-and-percentage format.",
                "Verify variation keys and allocation percentages from authoritative configuration evidence.",
            )
        else:
            valid = (
                isinstance(expected_allocations, dict)
                and set(observed_variations) == set(expected_allocations)
                and all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and 0 <= value <= 100
                    for value in observed_variations.values()
                )
                and abs(sum(observed_variations.values()) - 100.0) <= 1e-6
                and all(
                    abs(
                        observed_variations[key] - expected_allocations[key]
                    ) <= 1e-6
                    for key in expected_allocations
                )
            )
            eid = record(
                EvidenceSource.MANAGEMENT_API,
                variation_check,
                "Live variation keys and allocation percentages were compared against the contract.",
                observed_variations,
            )
            finding(
                variation_check,
                FindingStatus.PASS if valid else FindingStatus.FAIL,
                FindingSeverity.INFO if valid else FindingSeverity.HIGH,
                "Live variation configuration matches contract"
                if valid
                else "Live variation configuration differs from contract",
                "Observed variation keys and percentages match the contract."
                if valid
                else "Observed variation keys or percentages do not match the contract.",
                expected=expected_allocations,
                observed=observed_variations,
                evidence_ids=[eid],
                recommendation=None
                if valid
                else "Review the experiment contract and live feature variation configuration.",
            )

        mark_unverified(
            "assignment_consistency",
            "Assignment consistency unverified",
            "Available configuration APIs cannot establish participant assignment consistency.",
            "Inspect assignment and identity-level experiment telemetry.",
        )

        mark_unverified(
            "metric_instrumentation",
            "Metric instrumentation unverified",
            "Contract metric declarations do not prove event collection or metric instrumentation.",
            "Verify event instrumentation and data collection.",
        )

        mark_unverified(
            "exposure_conversion_relationship",
            "Exposure and conversion relationship unverified",
            "Available APIs do not establish a valid exposure-to-conversion relationship.",
            "Verify exposure and conversion event identity linkage and measurement rules.",
        )

        # ---------------------------------------------------------
        # Deterministic custom-rule evaluation
        # ---------------------------------------------------------
        custom_rule_evaluation = evaluate_custom_rules(
            expectations.get("custom_rules", []),
            experiment,
            expectations,
        )

        custom_status_mapping = {
            "pass": FindingStatus.PASS,
            "fail": FindingStatus.FAIL,
            "review": FindingStatus.REVIEW,
            "unverified": FindingStatus.UNVERIFIED,
        }

        custom_severity_mapping = {
            "pass": FindingSeverity.INFO,
            "fail": FindingSeverity.HIGH,
            "review": FindingSeverity.MEDIUM,
            "unverified": FindingSeverity.MEDIUM,
        }

        for result in custom_rule_evaluation.results:
            status_value = result.status.value
            custom_check_name = f"custom_rule:{result.rule_id}"

            eid = record(
                EvidenceSource.DETERMINISTIC,
                custom_check_name,
                result.evidence_description,
                {
                    "rule_id": result.rule_id,
                    "rule_type": result.rule_type,
                    "status": status_value,
                    "expected": result.expected,
                    "observed": result.observed,
                },
            )

            finding(
                check_name=custom_check_name,
                status=custom_status_mapping[status_value],
                severity=custom_severity_mapping[status_value],
                title=f"Custom rule {result.rule_id}: {status_value.upper()}",
                explanation=result.explanation,
                expected=result.expected,
                observed=result.observed,
                evidence_ids=[eid],
                recommendation=result.recommendation,
            )

            if status_value == "unverified":
                unverified.append(custom_check_name)

        # ---------------------------------------------------------
        # Readiness
        # ---------------------------------------------------------
        has_failures = any(f.status == FindingStatus.FAIL for f in findings)
        has_review = any(f.status == FindingStatus.REVIEW for f in findings)
        has_unverified = any(f.status == FindingStatus.UNVERIFIED for f in findings)

        if has_failures:
            readiness = InvestigationReadiness.NOT_READY
        elif has_review:
            readiness = InvestigationReadiness.REVIEW_REQUIRED
        elif has_unverified:
            readiness = InvestigationReadiness.INCOMPLETE
        else:
            readiness = InvestigationReadiness.READY

        passed = sum(f.status == FindingStatus.PASS for f in findings)
        failed = sum(f.status == FindingStatus.FAIL for f in findings)
        reviewed = sum(f.status == FindingStatus.REVIEW for f in findings)
        unverified_count = sum(f.status == FindingStatus.UNVERIFIED for f in findings)

        summary = (
            f"Investigation completed: {passed} passed, {failed} failed, "
            f"{reviewed} review-required, {unverified_count} unverified. "
            f"Readiness: {readiness.value.upper()}."
        )

        return InvestigationReport(
            contract_id=contract_id,
            contract_version=contract_version,
            readiness=readiness,
            started_at=started_at,
            completed_at=_utc_now(),
            findings=findings,
            evidence=evidence,
            summary=summary,
            unverified_checks=sorted(set(unverified)),
            errors=errors,
        )