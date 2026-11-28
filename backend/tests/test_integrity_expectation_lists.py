"""Regression tests for integrity expectation list validation."""

import pytest
from pydantic import ValidationError

from app.services.contracts.models import IntegrityExpectations


def make_expectations(**overrides):
    payload = {
        "expected_variants": ["original_checkout", "redesigned_checkout"],
        "expected_allocations": {
            "original_checkout": 50,
            "redesigned_checkout": 50,
        },
        "identity_requirements": ["user_id"],
        "required_events": ["checkout_completed"],
        "required_evidence": ["experiment_dashboard"],
        "exposure_metric_relationship": "Exposure precedes conversion.",
    }
    payload.update(overrides)
    return IntegrityExpectations(**payload)


@pytest.mark.parametrize(
    "field",
    ["identity_requirements", "required_events", "required_evidence"],
)
def test_normalizes_list_entries(field):
    result = make_expectations(**{field: ["  entry_one  ", "  entry_two  "]})
    assert getattr(result, field) == ["entry_one", "entry_two"]


@pytest.mark.parametrize(
    "field",
    ["identity_requirements", "required_events", "required_evidence"],
)
def test_rejects_duplicate_list_entries(field):
    with pytest.raises(ValidationError):
        make_expectations(**{field: ["entry_one", "entry_one"]})


@pytest.mark.parametrize(
    "field",
    ["identity_requirements", "required_events", "required_evidence"],
)
def test_rejects_duplicates_after_normalization(field):
    with pytest.raises(ValidationError):
        make_expectations(**{field: ["  entry_one ", "entry_one"]})


def test_rejects_whitespace_only_list_entries(field="required_events"):
    with pytest.raises(ValidationError):
        make_expectations(**{field: ["   "]})
@pytest.mark.parametrize(
    "rule,expected",
    [
        (
            {"rule_id": "example_rule", "description": "A descriptive rule."},
            {"rule_id": "example_rule", "description": "A descriptive rule."},
        ),
        (
            {"rule": "A planner-generated advisory check."},
            {
                "rule_id": "planner_check_1",
                "description": "A planner-generated advisory check.",
            },
        ),
    ],
)
def test_accepts_existing_custom_rule_formats(rule, expected):
    result = make_expectations(custom_rules=[rule])
    assert result.custom_rules == [expected]


def test_custom_rules_default_to_empty_list():
    result = make_expectations()
    assert result.custom_rules == []


def test_rejects_non_dictionary_custom_rule():
    with pytest.raises(ValidationError):
        make_expectations(custom_rules=["not a dictionary"])
@pytest.mark.parametrize(
    "rule",
    [
        {
            "rule_id": "owner_rule",
            "rule_type": "require_owner",
            "description": "An experiment owner must be designated.",
        },
        {
            "rule_id": "event_rule",
            "rule_type": "require_event",
            "value": "checkout_completed",
            "description": "Checkout completion must be declared.",
        },
        {
            "rule_id": "identity_rule",
            "rule_type": "require_identity_requirement",
            "value": "user_id",
            "description": "A user identity requirement must be declared.",
        },
    ],
)
def test_preserves_structured_custom_rule_fields(rule):
    result = make_expectations(custom_rules=[rule])
    assert result.custom_rules == [rule]


def test_rejects_value_without_rule_type():
    with pytest.raises(ValidationError):
        make_expectations(
            custom_rules=[
                {
                    "rule_id": "invalid_rule",
                    "description": "Invalid rule definition.",
                    "value": "checkout_completed",
                }
            ]
        )


def test_rejects_blank_structured_rule_value():
    with pytest.raises(ValidationError):
        make_expectations(
            custom_rules=[
                {
                    "rule_id": "invalid_rule",
                    "rule_type": "require_event",
                    "description": "Invalid rule definition.",
                    "value": "   ",
                }
            ]
        )

@pytest.mark.parametrize(
    "rule_type",
    [
        "arbitrary_rule",
        "execute_command",
        "unknown",
    ],
)
def test_rejects_unsupported_structured_rule_type(rule_type):
    with pytest.raises(ValidationError):
        make_expectations(
            custom_rules=[
                {
                    "rule_id": "unsupported",
                    "rule_type": rule_type,
                    "description": "Unsupported rule.",
                }
            ]
        )


@pytest.mark.parametrize(
    "rule_type",
    [
        "require_event",
        "require_identity_requirement",
    ],
)
def test_rejects_structured_rule_missing_required_value(rule_type):
    with pytest.raises(ValidationError):
        make_expectations(
            custom_rules=[
                {
                    "rule_id": "missing_value",
                    "rule_type": rule_type,
                    "description": "A rule requiring a value.",
                }
            ]
        )


def test_require_owner_rejects_unnecessary_value():
    with pytest.raises(ValidationError):
        make_expectations(
            custom_rules=[
                {
                    "rule_id": "owner",
                    "rule_type": "require_owner",
                    "description": "An owner is required.",
                    "value": "unexpected",
                }
            ]
        )
