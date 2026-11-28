"""Deterministic evaluation of explicitly supported custom rules."""

from typing import Any

from app.services.custom_rules.models import (
    CustomRuleEvaluation,
    CustomRuleResult,
    CustomRuleStatus,
)


SUPPORTED_RULE_TYPES = {
    "require_owner",
    "require_identity_requirement",
    "require_event",
}


def evaluate_custom_rules(
    rules: list[dict[str, Any]],
    experiment: dict[str, Any],
    expectations: dict[str, Any],
) -> CustomRuleEvaluation:
    """Evaluate supported declaration-level rules without external side effects."""

    results: list[CustomRuleResult] = []

    for index, rule in enumerate(rules, start=1):
        rule_id = rule.get("rule_id", f"custom_rule_{index}")
        rule_type = rule.get("rule_type")
        description = rule.get("description", "")

        if rule_type not in SUPPORTED_RULE_TYPES:
            results.append(
                CustomRuleResult(
                    rule_id=rule_id,
                    rule_type=str(rule_type or "advisory"),
                    status=CustomRuleStatus.UNVERIFIED,
                    explanation=(
                        "This rule is not supported by the deterministic "
                        "custom-rule evaluator."
                    ),
                    observed=description,
                    evidence_description=(
                        "The rule definition was received, but no supported "
                        "evaluation semantics exist for it."
                    ),
                    recommendation=(
                        "Use a supported rule type or review this advisory "
                        "requirement manually."
                    ),
                )
            )
            continue

        if rule_type == "require_owner":
            observed = experiment.get("owner")
            passed = isinstance(observed, str) and bool(observed.strip())
            expected = "A designated experiment owner"

        elif rule_type == "require_identity_requirement":
            required_value = rule.get("value")
            observed_values = expectations.get("identity_requirements", [])
            passed = (
                isinstance(required_value, str)
                and required_value in observed_values
            )
            observed = observed_values
            expected = required_value

        else:  # require_event
            required_value = rule.get("value")
            observed_values = expectations.get("required_events", [])
            passed = (
                isinstance(required_value, str)
                and required_value in observed_values
            )
            observed = observed_values
            expected = required_value

        results.append(
            CustomRuleResult(
                rule_id=rule_id,
                rule_type=rule_type,
                status=(
                    CustomRuleStatus.PASS
                    if passed
                    else CustomRuleStatus.FAIL
                ),
                explanation=(
                    "The declared requirement is satisfied."
                    if passed
                    else "The declared requirement is not satisfied."
                ),
                expected=expected,
                observed=observed,
                evidence_description=(
                    "The requirement was evaluated against persisted "
                    "contract declarations."
                ),
                recommendation=(
                    None
                    if passed
                    else "Update the experiment contract to satisfy this rule."
                ),
            )
        )

    return CustomRuleEvaluation(results=results)
