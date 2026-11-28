"""Regression tests for experiment date validation."""

import pytest
from pydantic import ValidationError

from app.services.contracts.models import ExperimentDefinition, VariantAllocation


def make_definition(start_date=None, end_date=None):
    return ExperimentDefinition(
        hypothesis="Redesign improves checkout conversion.",
        control_variant="original_checkout",
        treatment_variant="redesigned_checkout",
        allocations=[
            VariantAllocation(
                variant_key="original_checkout",
                role="control",
                allocation_percentage=50,
            ),
            VariantAllocation(
                variant_key="redesigned_checkout",
                role="treatment",
                allocation_percentage=50,
            ),
        ],
        start_date=start_date,
        end_date=end_date,
    )


def test_accepts_valid_iso_dates():
    definition = make_definition("2026-11-27", "2026-12-05")
    assert definition.start_date == "2026-11-27"


def test_rejects_invalid_start_date():
    with pytest.raises(ValidationError):
        make_definition("2026-13-40", "2026-12-05")


def test_rejects_invalid_end_date():
    with pytest.raises(ValidationError):
        make_definition("2026-11-27", "not-a-date")


def test_rejects_end_date_before_start_date():
    with pytest.raises(ValidationError):
        make_definition("2026-12-05", "2026-11-27")


def test_dates_remain_optional():
    definition = make_definition()
    assert definition.start_date is None
    assert definition.end_date is None
