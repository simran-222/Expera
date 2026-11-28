from types import SimpleNamespace

import pytest

from app.services.execution.authorization import (
    approve_action,
    authorize_execution,
    calculate_action_digest,
    validate_workflow_approval,
)
from app.services.execution.models import ApprovedAction, ActionOperation, ActionStatus
from app.services.execution.simulator import SimulatedExecutionAdapter


def make_action(**overrides):
    data = {
        "action_id": "action-1",
        "workflow_id": "workflow-1",
        "proposal_id": "proposal-1",
        "contract_id": "contract-1",
        "finding_id": "finding-1",
        "project_id": "project-1",
        "environment_id": "environment-1",
        "feature_id": "feature-1",
        "feature_state_id": 101,
        "operation": ActionOperation.SET_ENABLED,
        "enabled": True,
    }
    data.update(overrides)
    return ApprovedAction(**data)


def approve(action=None, **kwargs):
    action = action or make_action()
    defaults = {
        "approver_id": "reviewer-1",
        "proposal_accepted": True,
        "allowed_project_id": "project-1",
        "allowed_environment_id": "environment-1",
        "allowed_feature_id": "feature-1",
    }
    defaults.update(kwargs)
    return approve_action(action, **defaults)


def test_approval_creates_digest_and_approval_record():
    action = approve()

    assert action.status == ActionStatus.APPROVED
    assert action.approved_by == "reviewer-1"
    assert action.approved_at is not None
    assert action.action_digest == calculate_action_digest(action)


def test_approval_rejects_non_pending_action():
    action = make_action(status=ActionStatus.REJECTED)

    with pytest.raises(ValueError, match="not pending"):
        approve(action)


def test_approval_requires_approver_identity():
    with pytest.raises(ValueError, match="approver identity"):
        approve(approver_id=" ")


def test_approval_requires_accepted_proposal():
    with pytest.raises(ValueError, match="not been accepted"):
        approve(proposal_accepted=False)


@pytest.mark.parametrize(
    "field,value",
    [
        ("allowed_project_id", "other-project"),
        ("allowed_environment_id", "other-environment"),
        ("allowed_feature_id", "other-feature"),
    ],
)
def test_approval_enforces_contract_target_boundary(field, value):
    with pytest.raises(ValueError, match="contract boundary"):
        approve(**{field: value})


def test_authorization_accepts_unchanged_approved_action():
    action = approve()

    authorize_execution(action)


def test_authorization_detects_action_tampering():
    action = approve()
    tampered = action.model_copy(update={"enabled": False})

    with pytest.raises(ValueError, match="changed after approval"):
        authorize_execution(tampered)


def test_authorization_rejects_unapproved_action():
    with pytest.raises(ValueError, match="has not been approved"):
        authorize_execution(make_action())


def test_authorization_rejects_missing_digest():
    action = approve()
    action.action_digest = None

    with pytest.raises(ValueError, match="digest is missing"):
        authorize_execution(action)


def test_workflow_approval_validation_accepts_valid_binding():
    action = approve()

    workflow = SimpleNamespace(
        workflow_id="workflow-1",
        accepted_proposal_ids=["proposal-1"],
        lifecycle_state=SimpleNamespace(value="REVIEW_COMPLETE"),
    )
    proposal = SimpleNamespace(
        id="proposal-1",
        contract_id="contract-1",
        status=SimpleNamespace(value="accepted"),
    )

    validate_workflow_approval(action, workflow=workflow, proposal=proposal)


@pytest.mark.parametrize(
    "workflow_changes,proposal_changes,error",
    [
        ({"workflow_id": "other"}, {}, "different workflow"),
        ({"accepted_proposal_ids": []}, {}, "has not accepted"),
        ({}, {"id": "other"}, "Proposal ID"),
        ({}, {"contract_id": "other"}, "contract"),
        ({}, {"status": SimpleNamespace(value="rejected")}, "not in the accepted"),
        (
            {"lifecycle_state": SimpleNamespace(value="DRAFT")},
            {},
            "not ready",
        ),
    ],
)
def test_workflow_approval_validation_rejects_invalid_binding(
    workflow_changes, proposal_changes, error
):
    action = approve()

    workflow = SimpleNamespace(
        workflow_id="workflow-1",
        accepted_proposal_ids=["proposal-1"],
        lifecycle_state=SimpleNamespace(value="REVIEW_COMPLETE"),
    )
    proposal = SimpleNamespace(
        id="proposal-1",
        contract_id="contract-1",
        status=SimpleNamespace(value="accepted"),
    )

    for key, value in workflow_changes.items():
        setattr(workflow, key, value)

    for key, value in proposal_changes.items():
        setattr(proposal, key, value)

    with pytest.raises(ValueError, match=error):
        validate_workflow_approval(action, workflow=workflow, proposal=proposal)


def test_simulator_executes_only_approved_action():
    action = approve()
    authorize_execution(action)

    result = SimulatedExecutionAdapter().execute(action)

    assert result.simulated is True
    assert result.action_id == action.action_id
    assert result.requested_value is True
    assert result.previous_value is False
    assert "No external configuration was modified" in result.message


def test_simulator_rejects_unapproved_action():
    with pytest.raises(ValueError, match="Only approved actions"):
        SimulatedExecutionAdapter().execute(make_action())
