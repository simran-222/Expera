from types import SimpleNamespace

from app.services.flagsmith.configuration_service import ConfigurationService


def make_contract():
    return SimpleNamespace(
        contract_id="contract-1",
        flagsmith_binding=SimpleNamespace(
            project_id="project-1",
            environment_id="environment-1",
            feature_name="checkout",
        ),
        integrity_expectations=SimpleNamespace(
            require_flag_enabled_in_environment=True,
        ),
        experiment_definition=SimpleNamespace(
            model_dump=lambda **kwargs: {"hypothesis": "test"},
        ),
    )


def test_inspect_live_records_feature_and_enabled_state():
    contract = make_contract()
    feature = SimpleNamespace(id=7, name="checkout")
    state = SimpleNamespace(feature=7, enabled=True)

    client = SimpleNamespace(
        list_features=lambda project_id: SimpleNamespace(items=[feature]),
        get_allowed_environment_feature_states=lambda project_id, environment_id: (
            SimpleNamespace(items=[state])
        ),
    )

    result = ConfigurationService().inspect_live(contract, client)

    assert result["observations"]["feature"] == "checkout"
    assert result["observations"]["enabled"] is True
    assert result["evidence_metadata"]["feature_match_count"] == 1
    assert result["evidence_metadata"]["environment_state_match_count"] == 1
    assert result["read_only"] is True
    assert result["observation_source"] == "flagsmith_management_api"


def test_inspect_live_does_not_invent_observations_when_feature_missing():
    contract = make_contract()

    client = SimpleNamespace(
        list_features=lambda project_id: SimpleNamespace(items=[]),
        get_allowed_environment_feature_states=lambda *args: (
            SimpleNamespace(items=[])
        ),
    )

    result = ConfigurationService().inspect_live(contract, client)

    assert result["observations"] == {}
    assert result["evidence_metadata"]["feature_match_count"] == 0
    assert result["read_only"] is True
    assert result["ready_for_integrity_investigation"] is False
