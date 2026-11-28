from unittest.mock import MagicMock
import pytest
from app.services.workflow.service import WorkflowService


@pytest.mark.parametrize(
    ("verification_status", "expected_decision", "expected_report_status"),
    [
        ("passed", "passed", "workflow_recorded"),
        ("issues_found", "unresolved", "unresolved"),
        ("unverified", "incomplete", "incomplete"),
        (None, "not_performed", "incomplete"),
    ],
)
def test_final_report_verification_decisions(
    verification_status, expected_decision, expected_report_status
):
    service = WorkflowService.__new__(WorkflowService)
    service.investigations = MagicMock()
    service.proposals = MagicMock()
    service.actions = MagicMock()
    service.workflows = MagicMock()

    workflow = MagicMock()
    workflow.workflow_id = "workflow-1"
    workflow.contract_id = "contract-1"
    workflow.lifecycle_state.value = "COMPLETED"
    workflow.created_at.isoformat.return_value = "created"
    workflow.updated_at.isoformat.return_value = "updated"
    workflow.initial_investigation_id = "investigation-1"
    workflow.current_investigation_id = "investigation-1"
    workflow.verification_investigation_id = None
    workflow.proposal_ids = []
    workflow.accepted_proposal_ids = []
    workflow.rejected_proposal_ids = []
    workflow.unresolved_finding_ids = []

    service.get = MagicMock(return_value=workflow)
    service.investigations.get_by_id.return_value = None
    service.proposals.get_by_id.return_value = None
    service.actions.list_by_workflow.return_value = []

    events = []
    if verification_status is not None:
        events.append(
            {
                "event_type": "ACTION_VERIFICATION_RECORDED",
                "payload": {"verification_status": verification_status},
            }
        )

    service.workflows.list_events.return_value = events

    report = service.final_report("workflow-1")

    assert report["verification_decision"] == expected_decision
    assert report["latest_verification_status"] == verification_status
    assert report["report_status"] == expected_report_status

def test_final_report_preserves_audit_events_simulated_actions_and_disclaimer():
    service = WorkflowService.__new__(WorkflowService)
    service.investigations = MagicMock()
    service.proposals = MagicMock()
    service.actions = MagicMock()
    service.workflows = MagicMock()

    workflow = MagicMock()
    workflow.workflow_id = "workflow-1"
    workflow.contract_id = "contract-1"
    workflow.lifecycle_state.value = "COMPLETED"
    workflow.created_at.isoformat.return_value = "created"
    workflow.updated_at.isoformat.return_value = "updated"
    workflow.initial_investigation_id = "investigation-1"
    workflow.current_investigation_id = "investigation-1"
    workflow.verification_investigation_id = None
    workflow.proposal_ids = []
    workflow.accepted_proposal_ids = []
    workflow.rejected_proposal_ids = []
    workflow.unresolved_finding_ids = []

    service.get = MagicMock(return_value=workflow)
    service.investigations.get_by_id.return_value = None
    service.proposals.get_by_id.return_value = None

    simulated_action = MagicMock()
    simulated_action.simulation_result = {"simulated": True}
    simulated_action.model_dump.return_value = {"action_id": "action-1"}
    service.actions.list_by_workflow.return_value = [simulated_action]

    audit_events = [
        {
            "event_type": "ACTION_SIMULATED",
            "payload": {"action_id": "action-1"},
        },
        {
            "event_type": "ACTION_VERIFICATION_RECORDED",
            "payload": {"verification_status": "passed"},
        },
    ]
    service.workflows.list_events.return_value = audit_events

    report = service.final_report("workflow-1")

    assert report["audit_events"] == audit_events
    assert report["simulated_actions"] == [{"action_id": "action-1"}]
    assert len(report["independent_action_verification_events"]) == 1
    assert "no external configuration change" in report["execution_disclaimer"]
    assert "does not claim that live Flagsmith changes occurred" in report["execution_disclaimer"]

def test_final_report_preserves_unresolved_findings_after_passed_verification():
    service = WorkflowService.__new__(WorkflowService)
    service.investigations = MagicMock()
    service.proposals = MagicMock()
    service.actions = MagicMock()
    service.workflows = MagicMock()

    workflow = MagicMock()
    workflow.workflow_id = "workflow-1"
    workflow.contract_id = "contract-1"
    workflow.lifecycle_state.value = "COMPLETED"
    workflow.created_at.isoformat.return_value = "created"
    workflow.updated_at.isoformat.return_value = "updated"
    workflow.initial_investigation_id = "investigation-1"
    workflow.current_investigation_id = "investigation-1"
    workflow.verification_investigation_id = None
    workflow.proposal_ids = []
    workflow.accepted_proposal_ids = []
    workflow.rejected_proposal_ids = []
    workflow.unresolved_finding_ids = ["finding-1", "finding-2"]

    service.get = MagicMock(return_value=workflow)
    service.investigations.get_by_id.return_value = None
    service.proposals.get_by_id.return_value = None
    service.actions.list_by_workflow.return_value = []
    service.workflows.list_events.return_value = [
        {
            "event_type": "ACTION_VERIFICATION_RECORDED",
            "payload": {"verification_status": "passed"},
        }
    ]

    report = service.final_report("workflow-1")

    assert report["unresolved_finding_ids"] == ["finding-1", "finding-2"]
    assert report["verification_decision"] == "passed"
    assert report["report_status"] == "unresolved"
