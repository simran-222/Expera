"""Deterministic experiment plan generation for EXPERA."""

from app.services.planning.models import (
    ExperimentPlan,
    ExperimentPlanInput,
    PlanIssue,
    PlanIssueSeverity,
    PlanLifecycleState,
)


def generate_experiment_plan(
    data: ExperimentPlanInput,
) -> ExperimentPlan:
    """Generate a structured integrity plan from explicit developer inputs."""

    checks = [
        "Verify the feature exists in the bound Flagsmith project.",
        "Verify feature visibility and state in the bound environment.",
        "Verify that the experiment variants are explicitly defined.",
        "Verify that expected variant allocations match the experiment plan.",
        "Evaluate assignment consistency requirements.",
        "Evaluate exposure and primary-metric instrumentation requirements.",
        "Evaluate evidence availability for each integrity check.",
        "Evaluate configuration drift against the experiment plan.",
    ]

    identity_requirements = [
        "A stable user or session identity must exist before flag evaluation.",
        "Repeated evaluations for the same identity must remain consistent.",
    ]

    required_events = [
        "experiment_exposed",
        data.metric_event_name,
    ]

    required_evidence = [
        "flagsmith_management_feature_state",
        "flagsmith_edge_evaluation_snapshot",
        "exposure_event_payload",
        "primary_metric_event_payload",
    ]

    exposure_metric_relationship = (
        f"{required_events[0]} must be associated with the same stable identity "
        f"and experiment feature before {data.metric_event_name} is attributed."
    )

    summary = (
        f"EXPERA generated a deterministic integrity plan for '{data.experiment_name}'. "
        f"The experiment is bound to Flagsmith feature '{data.feature_name}', with "
        f"{data.control_variant} as control ({data.control_allocation:.1f}%) and "
        f"{data.treatment_variant} as treatment ({data.treatment_allocation:.1f}%). "
        f"The primary metric is '{data.primary_metric_name}' "
        f"using event '{data.metric_event_name}'. "
        "These are planned expectations, not live-verified configuration."
    )

    issues = [
        PlanIssue(
            code="LIVE_CONFIGURATION_NOT_VERIFIED",
            severity=PlanIssueSeverity.INFO,
            message=(
                "Plan generation does not verify live Flagsmith configuration. "
                "Live verification occurs through the contract investigation workflow."
            ),
        ),
        PlanIssue(
            code="INSTRUMENTATION_NOT_VERIFIED",
            severity=PlanIssueSeverity.INFO,
            message=(
                "Metric and exposure instrumentation requirements are planned but "
                "have not been verified against implementation or event data."
            ),
        ),
    ]

    return ExperimentPlan(
        lifecycle_state=PlanLifecycleState.DRAFT,
        source_input=data,
        generated_summary=summary,
        proposed_integrity_checks=checks,
        proposed_identity_requirements=identity_requirements,
        proposed_required_events=required_events,
        proposed_required_evidence=required_evidence,
        proposed_exposure_metric_relationship=exposure_metric_relationship,
        issues=issues,
    )