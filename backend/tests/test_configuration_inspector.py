import pytest

from app.services.flagsmith.configuration_inspector import ConfigurationInspector


def make_plan():
    return {
        "contract_id": "contract-1",
        "items": [
            {
                "key": "feature",
                "category": "feature",
                "expected_value": "checkout_test",
            },
            {
                "key": "enabled",
                "category": "feature_state",
                "expected_value": True,
            },
        ],
    }


def test_inspection_passes_matching_observations():
    result = ConfigurationInspector.inspect(
        make_plan(),
        {"feature": "checkout_test", "enabled": True},
    )
    assert result["inspection_status"] == "passed"
    assert result["passed"] == 2
    assert result["failed"] == 0
    assert result["unverified"] == 0


def test_inspection_reports_mismatch():
    result = ConfigurationInspector.inspect(
        make_plan(),
        {"feature": "wrong", "enabled": True},
    )
    assert result["inspection_status"] == "issues_found"
    assert result["failed"] == 1


def test_inspection_reports_missing_observation():
    result = ConfigurationInspector.inspect(
        make_plan(),
        {"feature": "checkout_test"},
    )
    assert result["inspection_status"] == "unverified"
    assert result["unverified"] == 1


@pytest.mark.parametrize("plan", [None, [], {"items": None}, {"items": "invalid"}])
def test_inspection_rejects_invalid_plan(plan):
    with pytest.raises(ValueError):
        ConfigurationInspector.inspect(plan, {})


@pytest.mark.parametrize("item", [None, {}, {"key": "feature"}])
def test_inspection_rejects_malformed_items(item):
    with pytest.raises(ValueError):
        ConfigurationInspector.inspect({"items": [item]}, {})


def test_inspection_rejects_non_dictionary_observations():
    with pytest.raises(ValueError):
        ConfigurationInspector.inspect(make_plan(), None)
