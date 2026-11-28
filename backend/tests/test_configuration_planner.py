from types import SimpleNamespace

from app.services.flagsmith.configuration_planner import FlagsmithConfigurationPlanner


def make_contract():
    binding = SimpleNamespace(
        project_id=42,
        environment_id="env-1",
        feature_name="checkout_test",
    )
    experiment = SimpleNamespace(
        model_dump=lambda mode: {"control": "baseline", "mode": mode},
    )
    expectations = SimpleNamespace(
        require_flag_enabled_in_environment=True,
    )
    return SimpleNamespace(
        contract_id="contract-1",
        flagsmith_binding=binding,
        experiment_definition=experiment,
        integrity_expectations=expectations,
    )


def test_planner_uses_persisted_contract_fields():
    plan = FlagsmithConfigurationPlanner.prepare(make_contract())
    assert plan["contract_id"] == "contract-1"
    assert plan["project_id"] == 42
    assert plan["environment_id"] == "env-1"
    assert plan["feature_name"] == "checkout_test"
    assert plan["configuration_status"] == "prepared_not_applied"


def test_planner_preserves_expected_values():
    plan = FlagsmithConfigurationPlanner.prepare(make_contract())
    values = {item["key"]: item["expected_value"] for item in plan["items"]}
    assert values["feature"] == "checkout_test"
    assert values["project"] == 42
    assert values["environment"] == "env-1"
    assert values["enabled"] is True
    assert values["experiment"]["mode"] == "json"


def test_planner_explicitly_does_not_modify_flagsmith():
    plan = FlagsmithConfigurationPlanner.prepare(make_contract())
    assert "No external Flagsmith configuration was modified." in plan["notice"]
    assert plan["configuration_status"] == "prepared_not_applied"
