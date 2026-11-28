from unittest.mock import MagicMock, patch

import pytest

from app.services.execution.models import ActionStatus
from app.services.workflow.service import WorkflowService


def make_service():
    service = WorkflowService.__new__(WorkflowService)
    service.get = MagicMock()
    service.actions = MagicMock()
    service.contracts = MagicMock()
    service._event = MagicMock()
    return service


def make_workflow():
    return MagicMock(
        workflow_id="workflow-1",
        contract_id="contract-1",
    )


def make_action(**overrides):
    action = MagicMock()
    action.action_id = "action-1"
    action.workflow_id = "workflow-1"
    action.execution_id = "execution-1"
    action.status = ActionStatus.SIMULATED

    for key, value in overrides.items():
        setattr(action, key, value)

    return action


def test_verification_records_independent_observation():
    service = make_service()
    workflow = make_workflow()
    action = make_action()
    contract = MagicMock()

    service.get.return_value = workflow
    service.actions.get.return_value = action
    service.contracts.get_by_id.return_value = contract

    inspection = {
        "inspection_status": "passed",
        "findings": [],
    }
    inspection_result = {"inspection": inspection}

    with patch(
        "app.services.flagsmith.configuration_service.ConfigurationService.inspect",
        return_value=inspection_result,
    ) as inspect:
        result = service.verify_simulated_action(
            "workflow-1",
            "action-1",
            {"independent": "observation"},
        )

    inspect.assert_called_once_with(
        contract,
        {"independent": "observation"},
    )

    assert result["workflow_id"] == "workflow-1"
    assert result["action_id"] == "action-1"
    assert result["execution_id"] == "execution-1"
    assert result["verification_status"] == "passed"
    assert result["independent_observation"] == inspection
    assert result["simulation_is_not_a_live_change"] is True
    assert result["verified_at"]

    service._event.assert_called_once()


def test_verification_records_issues_found_status():
    service = make_service()
    service.get.return_value = make_workflow()
    service.actions.get.return_value = make_action()
    service.contracts.get_by_id.return_value = MagicMock()

    inspection = {
        "inspection_status": "issues_found",
        "findings": ["issue-1"],
    }

    with patch(
        "app.services.flagsmith.configuration_service.ConfigurationService.inspect",
        return_value={"inspection": inspection},
    ):
        result = service.verify_simulated_action(
            "workflow-1",
            "action-1",
            {},
        )

    assert result["verification_status"] == "issues_found"
    assert result["independent_observation"]["findings"] == ["issue-1"]


def test_verification_rejects_missing_action():
    service = make_service()
    service.get.return_value = make_workflow()
    service.actions.get.return_value = None

    with pytest.raises(ValueError, match="Action not found"):
        service.verify_simulated_action("workflow-1", "missing", {})


def test_verification_rejects_action_from_another_workflow():
    service = make_service()
    service.get.return_value = make_workflow()
    service.actions.get.return_value = make_action(
        workflow_id="workflow-2"
    )

    with pytest.raises(ValueError, match="does not belong"):
        service.verify_simulated_action("workflow-1", "action-1", {})


def test_verification_rejects_non_simulated_action():
    service = make_service()
    service.get.return_value = make_workflow()
    service.actions.get.return_value = make_action(
        status=ActionStatus.APPROVED
    )

    with pytest.raises(ValueError, match="Only simulated actions"):
        service.verify_simulated_action("workflow-1", "action-1", {})


def test_verification_rejects_missing_contract():
    service = make_service()
    service.get.return_value = make_workflow()
    service.actions.get.return_value = make_action()
    service.contracts.get_by_id.return_value = None

    with pytest.raises(ValueError, match="contract not found"):
        service.verify_simulated_action("workflow-1", "action-1", {})
