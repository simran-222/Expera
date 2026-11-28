import pytest

from app.services.custom_rules.evaluator import evaluate_custom_rules
from app.services.custom_rules.models import CustomRuleStatus


@pytest.fixture
def experiment():
    return {"owner": "Experiment Team"}


@pytest.fixture
def expectations():
    return {
        "identity_requirements": ["user_id"],
        "required_events": ["checkout_completed"],
    }


def test_require_owner_passes(experiment, expectations):
    result = evaluate_custom_rules(
        [{"rule_id": "owner", "rule_type": "require_owner"}],
        experiment,
        expectations,
    )
    assert result.results[0].status == CustomRuleStatus.PASS


def test_require_owner_fails_when_missing(expectations):
    result = evaluate_custom_rules(
        [{"rule_id": "owner", "rule_type": "require_owner"}],
        {},
        expectations,
    )
    assert result.results[0].status == CustomRuleStatus.FAIL


def test_require_identity_requirement_passes(experiment, expectations):
    result = evaluate_custom_rules(
        [
            {
                "rule_id": "identity",
                "rule_type": "require_identity_requirement",
                "value": "user_id",
            }
        ],
        experiment,
        expectations,
    )
    assert result.results[0].status == CustomRuleStatus.PASS


def test_require_identity_requirement_fails(experiment, expectations):
    result = evaluate_custom_rules(
        [
            {
                "rule_id": "identity",
                "rule_type": "require_identity_requirement",
                "value": "session_id",
            }
        ],
        experiment,
        expectations,
    )
    assert result.results[0].status == CustomRuleStatus.FAIL


def test_require_event_passes(experiment, expectations):
    result = evaluate_custom_rules(
        [
            {
                "rule_id": "event",
                "rule_type": "require_event",
                "value": "checkout_completed",
            }
        ],
        experiment,
        expectations,
    )
    assert result.results[0].status == CustomRuleStatus.PASS


def test_require_event_fails(experiment, expectations):
    result = evaluate_custom_rules(
        [
            {
                "rule_id": "event",
                "rule_type": "require_event",
                "value": "payment_completed",
            }
        ],
        experiment,
        expectations,
    )
    assert result.results[0].status == CustomRuleStatus.FAIL


def test_unsupported_rule_is_unverified(experiment, expectations):
    result = evaluate_custom_rules(
        [
            {
                "rule_id": "advisory",
                "rule_type": "unknown_rule",
                "description": "An unsupported rule.",
            }
        ],
        experiment,
        expectations,
    )
    assert result.results[0].status == CustomRuleStatus.UNVERIFIED


def test_empty_rule_list_returns_empty_results(experiment, expectations):
    result = evaluate_custom_rules([], experiment, expectations)
    assert result.results == []
