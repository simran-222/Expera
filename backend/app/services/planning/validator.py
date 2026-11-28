"""Deterministic validation of EXPERA experiment plans."""

from app.services.planning.models import (
    ExperimentPlan,
    PlanIssue,
    PlanIssueSeverity,
    PlanLifecycleState,
)


def validate_experiment_plan(plan: ExperimentPlan) -> ExperimentPlan:
    """Validate generated plan requirements without performing live checks."""

    issues: list[PlanIssue] = []

    required_check_categories = [
        "feature exists",
        "feature visibility",
        "variant",
        "allocation",
        "assignment consistency",
        "instrumentation",
        "evidence",
        "configuration drift",
    ]

    checks_text = " ".join(plan.proposed_integrity_checks).lower()

    for category in required_check_categories:
        if category.lower() not in checks_text:
            issues.append(
                PlanIssue(
                    code="MISSING_INTEGRITY_CHECK",
                    severity=PlanIssueSeverity.ERROR,
                    message=f"Required integrity check category is missing: {category}.",
                    field="proposed_integrity_checks",
                )
            )

    if not plan.proposed_identity_requirements:
        issues.append(
            PlanIssue(
                code="MISSING_IDENTITY_REQUIREMENTS",
                severity=PlanIssueSeverity.ERROR,
                message="At least one identity requirement must be defined.",
                field="proposed_identity_requirements",
            )
        )

    if not plan.proposed_required_events:
        issues.append(
            PlanIssue(
                code="MISSING_REQUIRED_EVENTS",
                severity=PlanIssueSeverity.ERROR,
                message="At least one required event must be defined.",
                field="proposed_required_events",
            )
        )

    if len(plan.proposed_required_events) != len(
        set(plan.proposed_required_events)
    ):
        issues.append(
            PlanIssue(
                code="DUPLICATE_REQUIRED_EVENTS",
                severity=PlanIssueSeverity.ERROR,
                message="Required event names must be unique.",
                field="proposed_required_events",
            )
        )

    if not plan.proposed_required_evidence:
        issues.append(
            PlanIssue(
                code="MISSING_REQUIRED_EVIDENCE",
                severity=PlanIssueSeverity.ERROR,
                message="At least one required evidence source must be defined.",
                field="proposed_required_evidence",
            )
        )

    relationship = plan.proposed_exposure_metric_relationship
    if not relationship or not relationship.strip():
        issues.append(
            PlanIssue(
                code="MISSING_EXPOSURE_METRIC_RELATIONSHIP",
                severity=PlanIssueSeverity.ERROR,
                message="The exposure-to-metric relationship must be explicitly defined.",
                field="proposed_exposure_metric_relationship",
            )
        )

    source = plan.source_input

    if source.metric_event_name not in plan.proposed_required_events:
        issues.append(
            PlanIssue(
                code="PRIMARY_METRIC_EVENT_MISSING",
                severity=PlanIssueSeverity.ERROR,
                message="The primary metric event is not included in required events.",
                field="proposed_required_events",
            )
        )

    if source.control_variant == source.treatment_variant:
        issues.append(
            PlanIssue(
                code="DUPLICATE_VARIANTS",
                severity=PlanIssueSeverity.ERROR,
                message="Control and treatment variants must be distinct.",
            )
        )

    if abs(
        source.control_allocation + source.treatment_allocation - 100.0
    ) > 1e-6:
        issues.append(
            PlanIssue(
                code="ALLOCATION_TOTAL_INVALID",
                severity=PlanIssueSeverity.ERROR,
                message="Variant allocations must total 100%.",
            )
        )

    errors = [
        issue
        for issue in issues
        if issue.severity == PlanIssueSeverity.ERROR
    ]

    plan.issues = [
        issue
        for issue in plan.issues
        if issue.code not in {
            "PLAN_VALIDATION_COMPLETED",
            "PLAN_VALIDATION_FAILED",
        }
    ] + issues

    if errors:
        plan.lifecycle_state = PlanLifecycleState.INVALID
        plan.issues.append(
            PlanIssue(
                code="PLAN_VALIDATION_FAILED",
                severity=PlanIssueSeverity.ERROR,
                message=f"Plan validation failed with {len(errors)} error(s).",
            )
        )
    else:
        plan.lifecycle_state = PlanLifecycleState.VALID
        plan.issues.append(
            PlanIssue(
                code="PLAN_VALIDATION_COMPLETED",
                severity=PlanIssueSeverity.INFO,
                message=(
                    "Plan passed deterministic structural validation. "
                    "Live Flagsmith configuration and instrumentation remain unverified."
                ),
            )
        )

    return plan