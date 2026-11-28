"""Regression tests for secondary metric validation."""

import pytest
from pydantic import ValidationError

from app.services.contracts.models import SecondaryMetric


def test_accepts_valid_secondary_metric():
    metric = SecondaryMetric(
        name="Cart abandonment",
        event_name="cart_abandoned",
        definition="Percentage of users abandoning their carts.",
    )
    assert metric.event_name == "cart_abandoned"


@pytest.mark.parametrize("field", ["name", "event_name", "definition"])
def test_rejects_whitespace_only_fields(field):
    payload = {
        "name": "Cart abandonment",
        "event_name": "cart_abandoned",
        "definition": "Percentage of users abandoning their carts.",
    }
    payload[field] = "   "

    with pytest.raises(ValidationError):
        SecondaryMetric(**payload)


def test_normalizes_secondary_metric_fields():
    metric = SecondaryMetric(
        name="  Cart abandonment  ",
        event_name="  cart_abandoned  ",
        definition="  Abandonment rate.  ",
    )
    assert metric.name == "Cart abandonment"
    assert metric.event_name == "cart_abandoned"
    assert metric.definition == "Abandonment rate."
