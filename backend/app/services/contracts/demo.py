"""Reproducible Checkout Redesign demo contract builder."""

from app.core.config import Settings
from app.services.contracts.models import (
    ContractCreate,
    ContractLifecycleState,
    ExperimentDefinition,
    FlagsmithBinding,
    IntegrityExpectations,
    MetricsDefinition,
    VariantAllocation,
)
from app.services.flagsmith.exceptions import FlagsmithConfigError


DEMO_FEATURE_NAME = "checkout_redesign"


def build_checkout_redesign_demo_contract(settings: Settings) -> ContractCreate:
    """Build the reproducible Checkout Redesign Integrity Contract."""
    if not settings.has_boundary_config:
        raise FlagsmithConfigError(
            "Allowed Flagsmith project ID and environment ID must be configured to create the demo contract."
        )
    assert settings.flagsmith_project_id is not None
    assert settings.flagsmith_environment_id is not None

    return ContractCreate(
        experiment_name="Checkout Redesign",
        description=(
            "Integrity contract for the Checkout Redesign A/B experiment in the "
            "Development environment, verifying flag binding, 50/50 allocation, "
            "identity consistency, and exposure-to-completion instrumentation."
        ),
        lifecycle_state=ContractLifecycleState.ACTIVE,
        flagsmith_binding=FlagsmithBinding(
            project_id=settings.flagsmith_project_id,
            environment_id=settings.flagsmith_environment_id,
            feature_name=DEMO_FEATURE_NAME,
        ),
        experiment_definition=ExperimentDefinition(
            hypothesis=(
                "The redesigned checkout experience may improve checkout completion "
                "without compromising experiment assignment integrity."
            ),
            control_variant="original_checkout",
            treatment_variant="redesigned_checkout",
            allocations=[
                VariantAllocation(
                    variant_key="original_checkout",
                    role="control",
                    allocation_percentage=50.0,
                ),
                VariantAllocation(
                    variant_key="redesigned_checkout",
                    role="treatment",
                    allocation_percentage=50.0,
                ),
            ],
            owner="expera-demo",
        ),
        metrics=MetricsDefinition(
            primary_metric_name="checkout_completion",
            metric_event_name="checkout_completed",
            metric_definition=(
                "Proportion of exposed checkout sessions that emit a valid "
                "checkout_completed event."
            ),
            expected_measurement_behavior=(
                "Each exposed identity is attributed to one variant and counted at most "
                "once per checkout session."
            ),
        ),
        integrity_expectations=IntegrityExpectations(
            require_flag_exists=True,
            require_flag_enabled_in_environment=True,
            expected_variants=["original_checkout", "redesigned_checkout"],
            expected_allocations={
                "original_checkout": 50.0,
                "redesigned_checkout": 50.0,
            },
            require_assignment_consistency=True,
            identity_requirements=[
                "Non-empty stable user or session identifier required before flag evaluation",
                "Consistent deterministic bucketing across repeated evaluations for the same identity",
            ],
            required_events=[
                "experiment_exposed",
                "checkout_completed",
            ],
            required_evidence=[
                "flagsmith_management_feature_state",
                "flagsmith_edge_evaluation_snapshot",
                "exposure_event_payload",
                "metric_event_payload",
            ],
            exposure_metric_relationship=(
                "experiment_exposed must be recorded prior to checkout_completed for the "
                "same stable identity and feature_name='checkout_redesign'."
            ),
            detect_configuration_drift=True,
            custom_rules=[
                {
                    "rule_id": "no_unapproved_prod_mutation",
                    "description": "Experiment must remain scoped to Development during integrity evaluation.",
                }
            ],
        ),
    )
