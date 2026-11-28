import pytest

from app.services.workflow.engine import WorkflowEngine
from app.services.workflow.models import IntegrityWorkflow, WorkflowState


def make_workflow(**overrides):
    data = {
        "contract_id": "contract-1",
        "initial_investigation_id": "investigation-1",
        "current_investigation_id": "investigation-1",
    }
    data.update(overrides)
    return IntegrityWorkflow(**data)


def test_complete_workflow_lifecycle():
    workflow = make_workflow(
        lifecycle_state=WorkflowState.PROPOSALS_PENDING_REVIEW,
        proposal_ids=["proposal-1", "proposal-2"],
        accepted_proposal_ids=["proposal-1"],
        rejected_proposal_ids=["proposal-2"],
    )

    WorkflowEngine.review_complete(workflow)
    assert workflow.lifecycle_state == WorkflowState.REVIEW_COMPLETE

    WorkflowEngine.record_remediation(workflow, "Updated configuration externally.")
    assert workflow.lifecycle_state == WorkflowState.REMEDIATION_RECORDED

    WorkflowEngine.complete_reinvestigation(workflow, "investigation-2")
    assert workflow.lifecycle_state == WorkflowState.REINVESTIGATION_COMPLETE

    WorkflowEngine.complete_verification(workflow, [])
    assert workflow.lifecycle_state == WorkflowState.VERIFIED

    WorkflowEngine.close(workflow)
    assert workflow.lifecycle_state == WorkflowState.CLOSED


def test_review_requires_decision_for_every_proposal():
    workflow = make_workflow(
        lifecycle_state=WorkflowState.PROPOSALS_PENDING_REVIEW,
        proposal_ids=["proposal-1", "proposal-2"],
        accepted_proposal_ids=["proposal-1"],
    )

    with pytest.raises(ValueError, match="Every proposal"):
        WorkflowEngine.review_complete(workflow)


def test_review_requires_at_least_one_proposal():
    workflow = make_workflow()

    with pytest.raises(ValueError, match="No proposals"):
        WorkflowEngine.review_complete(workflow)


def test_remediation_requires_accepted_proposal():
    workflow = make_workflow(
        lifecycle_state=WorkflowState.REVIEW_COMPLETE,
        proposal_ids=["proposal-1"],
        rejected_proposal_ids=["proposal-1"],
    )

    with pytest.raises(ValueError, match="No proposals were accepted"):
        WorkflowEngine.record_remediation(workflow, "No remediation.")


def test_remediation_requires_nonblank_notes():
    workflow = make_workflow(
        lifecycle_state=WorkflowState.REVIEW_COMPLETE,
        proposal_ids=["proposal-1"],
        accepted_proposal_ids=["proposal-1"],
    )

    with pytest.raises(ValueError, match="Remediation notes"):
        WorkflowEngine.record_remediation(workflow, "   ")


def test_reinvestigation_must_use_new_id():
    workflow = make_workflow(
        lifecycle_state=WorkflowState.REMEDIATION_RECORDED,
    )

    with pytest.raises(ValueError, match="must be a new investigation"):
        WorkflowEngine.complete_reinvestigation(workflow, "investigation-1")


def test_verification_preserves_unresolved_findings():
    workflow = make_workflow(
        lifecycle_state=WorkflowState.REINVESTIGATION_COMPLETE,
    )

    WorkflowEngine.complete_verification(workflow, ["finding-1"])

    assert workflow.lifecycle_state == WorkflowState.UNRESOLVED
    assert workflow.unresolved_finding_ids == ["finding-1"]


def test_cannot_close_before_verification():
    workflow = make_workflow()

    with pytest.raises(ValueError, match="cannot be closed"):
        WorkflowEngine.close(workflow)


def test_unresolved_workflow_can_be_closed():
    workflow = make_workflow(lifecycle_state=WorkflowState.UNRESOLVED)

    WorkflowEngine.close(workflow)

    assert workflow.lifecycle_state == WorkflowState.CLOSED
