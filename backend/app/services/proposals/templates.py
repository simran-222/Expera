"""Deterministic, status-specific proposal templates."""

from typing import Any


TEMPLATES: dict[str, dict[str, Any]] = {
    "feature_binding": {
        "title": "Review experiment feature binding",
        "correction": "Align the contract binding with the intended Flagsmith project, environment and feature.",
        "review": "Review the recorded feature binding and determine whether it matches the intended experiment.",
        "verification": "Verify the project, environment and feature binding using authoritative evidence.",
        "verification_steps": [
            "Confirm the project, environment and feature identifiers.",
            "Re-run the investigation and verify the binding check.",
        ],
    },
    "contract_variant_definition": {
        "title": "Reconcile variant definitions",
        "correction": "Review the control and treatment definitions so they are distinct and consistently declared.",
        "review": "Review the recorded variant definitions and assess whether they meet the experiment requirements.",
        "verification": "Obtain authoritative evidence confirming the live variant definitions.",
        "verification_steps": [
            "Confirm both variant keys are explicitly defined.",
            "Re-run contract validation.",
        ],
    },
    "contract_allocation_definition": {
        "title": "Reconcile declared variant allocations",
        "correction": "Review the declared allocations so they correspond to the variants and total 100 percent.",
        "review": "Review the allocation declaration and determine whether it is internally consistent.",
        "verification": "Verify the declared allocations against authoritative configuration evidence.",
        "verification_steps": [
            "Confirm allocation keys match the declared variants.",
            "Confirm allocation percentages total 100 percent.",
            "Re-run contract validation.",
        ],
    },
    "management_feature_exists": {
        "title": "Verify the bound feature",
        "correction": "Review the feature reference against the allowed Flagsmith project.",
        "review": "Review the evidence concerning feature existence and uniqueness.",
        "verification": "Verify that the feature exists and is uniquely identifiable within the allowed project.",
        "verification_steps": [
            "Confirm the feature exists and is uniquely identified in the allowed project.",
            "Re-run the investigation.",
        ],
    },
    "feature_type": {
        "title": "Review feature type",
        "correction": "Review whether the bound feature uses the multivariate type required by the contract.",
        "review": "Review the available feature-type evidence against the contract requirement.",
        "verification": "Verify the feature type using authoritative configuration evidence.",
        "verification_steps": [
            "Confirm the feature type using authoritative configuration evidence.",
            "Re-run the investigation.",
        ],
    },
    "environment_feature_state": {
        "title": "Review environment feature state",
        "correction": "Review the feature state in the contract-bound environment against the declared requirement.",
        "review": "Review the observed environment-specific state and determine whether further validation is required.",
        "verification": "Verify the feature state in the contract-bound environment against authoritative evidence.",
        "verification_steps": [
            "Confirm the environment-specific feature state.",
            "Re-run the environment-state investigation check.",
        ],
    },
    "edge_visibility": {
        "title": "Verify Edge feature visibility",
        "correction": "Review Edge visibility and the environment-specific feature response.",
        "review": "Review the Edge visibility evidence and determine whether the observation is conclusive.",
        "verification": "Verify the bound feature's visibility through the appropriate Edge response.",
        "verification_steps": [
            "Confirm the bound feature is uniquely visible through Edge.",
            "Re-run the Edge visibility check.",
        ],
    },
    "live_variation_configuration": {
        "title": "Obtain authoritative variation evidence",
        "correction": "Obtain authoritative evidence of live variation keys and allocations; current observations are insufficient.",
        "review": "Review the available variation evidence and identify what remains unconfirmed.",
        "verification": "Obtain authoritative evidence for live variation keys and allocations, then compare against the contract.",
        "verification_steps": [
            "Obtain an authoritative source for live variation keys and weights.",
            "Compare the observed values against the contract.",
        ],
    },
    "assignment_consistency": {
        "title": "Verify participant assignment consistency",
        "correction": "Inspect assignment telemetry to establish consistency across experiment identities and sessions.",
        "review": "Review the available assignment evidence and determine whether it supports consistency.",
        "verification": "Verify assignment consistency using identity-linked assignment evidence.",
        "verification_steps": [
            "Review identity-linked assignment evidence.",
            "Verify assignment consistency against the experiment requirements.",
        ],
    },
    "metric_instrumentation": {
        "title": "Verify metric instrumentation",
        "correction": "Inspect metric event instrumentation and collection evidence for the declared primary metric.",
        "review": "Review the metric instrumentation evidence and determine whether collection is sufficiently demonstrated.",
        "verification": "Verify instrumentation and collection evidence for the declared primary metric.",
        "verification_steps": [
            "Verify the declared metric event is instrumented.",
            "Confirm collection evidence for the metric.",
        ],
    },
    "exposure_conversion_relationship": {
        "title": "Verify exposure and conversion linkage",
        "correction": "Inspect exposure and conversion event linkage and identity consistency.",
        "review": "Review the available exposure and conversion linkage evidence for completeness.",
        "verification": "Verify exposure and conversion linkage using consistent experiment identity evidence.",
        "verification_steps": [
            "Verify exposure and conversion events are associated with the same experiment identity.",
            "Confirm the relationship meets the declared measurement rules.",
        ],
    },
}


def get_template(check_name: str) -> dict[str, Any] | None:
    """Return a predefined template for a recognized investigation check."""
    return TEMPLATES.get(check_name)
