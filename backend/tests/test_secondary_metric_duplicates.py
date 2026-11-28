"""Regression tests for duplicate secondary metrics."""

import pytest
from pydantic import ValidationError

from app.services.contracts.models import MetricsDefinition, SecondaryMetric


def make_metrics(secondary_metrics):
    return MetricsDefinition(
        primary_metric_name="Checkout conversion",
        metric_event_name="checkout_completed",
        metric_definition="Completed checkouts divided by eligible users.",
        expected_measurement_behavior="Higher is better.",
        secondary_metrics=secondary_metrics,
    )


def metric(name, event_name):
    return SecondaryMetric(
        name=name,
        event_name=event_name,
        definition="A secondary experiment metric.",
    )


def test_accepts_distinct_secondary_metrics():
    result = make_metrics([
        metric("Cart abandonment", "cart_abandoned"),
        metric("Payment errors", "payment_error"),
    ])
    assert len(result.secondary_metrics) == 2


def test_rejects_duplicate_secondary_metric_names():
    with pytest.raises(ValidationError):
        make_metrics([
            metric("Cart abandonment", "cart_abandoned"),
            metric("Cart abandonment", "cart_abandoned_v2"),
        ])


def test_rejects_duplicate_secondary_metric_event_names():
    with pytest.raises(ValidationError):
        make_metrics([
            metric("Cart abandonment", "cart_abandoned"),
            metric("Payment errors", "cart_abandoned"),
        ])
