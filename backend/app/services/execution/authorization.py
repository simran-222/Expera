import hashlib
import json

from app.services.execution.models import (
    ActionStatus,
    ApprovedAction,
)


def calculate_action_digest(action: ApprovedAction) -> str:
    """Create a stable digest of the immutable action details."""
    payload = {
        "action_id": action.action_id,
        "workflow_id": action.workflow_id,
        "proposal_id": action.proposal_id,
        "contract_id": action.contract_id,
        "finding_id": action.finding_id,
        "project_id": action.project_id,
        "environment_id": action.environment_id,
        "feature_id": action.feature_id,
        "feature_state_id": action.feature_state_id,
        "operation": action.operation.value,
        "enabled": action.enabled,
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def approve_action(
    action: ApprovedAction,
    *,
    approver_id: str,
    proposal_accepted: bool,
    allowed_project_id: str,
    allowed_environment_id: str,
    allowed_feature_id: str,
) -> ApprovedAction:
    """Approve only an accepted proposal targeting the contract boundary."""
    if action.status != ActionStatus.PENDING_APPROVAL:
        raise ValueError("Action is not pending approval.")

    if not approver_id.strip():
        raise ValueError("An authenticated approver identity is required.")

    if not proposal_accepted:
        raise ValueError("The associated proposal has not been accepted.")

    if (
        action.project_id != allowed_project_id
        or action.environment_id != allowed_environment_id
        or action.feature_id != allowed_feature_id
    ):
        raise ValueError("Action target is outside the contract boundary.")

    return action.model_copy(
        update={
            "status": ActionStatus.APPROVED,
            "approved_by": approver_id,
            "approved_at": action.updated_at.__class__.now(
                action.updated_at.tzinfo
            ),
            "action_digest": calculate_action_digest(action),
        }
    )


def authorize_execution(action: ApprovedAction) -> None:
    """Reject execution unless the exact approved action remains unchanged."""
    if action.status != ActionStatus.APPROVED:
        raise ValueError("Action has not been approved for execution.")

    if not action.approved_by or not action.approved_at:
        raise ValueError("Approval record is incomplete.")

    if not action.action_digest:
        raise ValueError("Approval digest is missing.")

    if calculate_action_digest(action) != action.action_digest:
        raise ValueError("Action changed after approval.")

def validate_workflow_approval(
    action: ApprovedAction,
    *,
    workflow,
    proposal,
) -> None:
    """Bind an action to its persisted workflow and accepted proposal."""
    if workflow.workflow_id != action.workflow_id:
        raise ValueError("Action belongs to a different workflow.")

    if action.proposal_id not in workflow.accepted_proposal_ids:
        raise ValueError("Workflow has not accepted this proposal.")

    if proposal.id != action.proposal_id:
        raise ValueError("Proposal ID does not match the action.")

    if proposal.contract_id != action.contract_id:
        raise ValueError("Proposal contract does not match the action.")

    if proposal.status.value != "accepted":
        raise ValueError("Proposal is not in the accepted state.")

    if workflow.lifecycle_state.value not in {
        "REVIEW_COMPLETE",
        "REMEDIATION_RECORDED",
    }:
        raise ValueError("Workflow is not ready for approved actions.")
