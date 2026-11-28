"""Regression tests for experiment contract model integrity."""

import pytest
from pydantic import ValidationError

from app.services.contracts.models import ExperimentDefinition, VariantAllocation


def make_definition(allocations):
    return ExperimentDefinition(
        hypothesis="Redesign improves checkout conversion.",
        control_variant="original_checkout",
        treatment_variant="redesigned_checkout",
        allocations=allocations,
    )


def test_control_and_treatment_roles_match_declared_variants():
    definition = make_definition([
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
    ])

    assert definition.control_variant == "original_checkout"
    assert definition.treatment_variant == "redesigned_checkout"


def test_rejects_both_variants_assigned_control_role():
    with pytest.raises(ValidationError):
        make_definition([
            VariantAllocation(
                variant_key="original_checkout",
                role="control",
                allocation_percentage=50,
            ),
            VariantAllocation(
                variant_key="redesigned_checkout",
                role="control",
                allocation_percentage=50,
            ),
        ])


def test_rejects_swapped_variant_roles():
    with pytest.raises(ValidationError):
        make_definition([
            VariantAllocation(
                variant_key="original_checkout",
                role="treatment",
                allocation_percentage=50,
            ),
            VariantAllocation(
                variant_key="redesigned_checkout",
                role="control",
                allocation_percentage=50,
            ),
        ])
