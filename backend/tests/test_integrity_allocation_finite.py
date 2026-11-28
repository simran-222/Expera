"""Regression tests for finite integrity allocation values."""

import pytest
from pydantic import ValidationError

from app.services.contracts.models import IntegrityExpectations


def make_expectations(allocations):
    return IntegrityExpectations(
        expected_variants=["original_checkout", "redesigned_checkout"],
        expected_allocations=allocations,
        identity_requirements=["user_id"],
        required_events=["checkout_completed"],
        required_evidence=["experiment_dashboard"],
        exposure_metric_relationship="Exposure precedes conversion.",
    )


def test_accepts_finite_allocations():
    result = make_expectations({
        "original_checkout": 50,
        "redesigned_checkout": 50,
    })
    assert sum(result.expected_allocations.values()) == 100


@pytest.mark.parametrize(
    "invalid_value",
    [float("nan"), float("inf"), float("-inf")],
)
def test_rejects_non_finite_allocation_values(invalid_value):
    with pytest.raises(ValidationError):
        make_expectations({
            "original_checkout": invalid_value,
            "redesigned_checkout": 50,
        })
