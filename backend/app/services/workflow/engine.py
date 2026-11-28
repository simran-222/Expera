"""State-transition enforcement for integrity workflows."""

from app.services.workflow.models import (
    IntegrityWorkflow,
    WorkflowState,
)


class WorkflowEngine:
    """Enforce permitted workflow lifecycle transitions."""

    @staticmethod
    def require_state(
        workflow: IntegrityWorkflow,
        expected: WorkflowState,
    ) -> None:
        if workflow.lifecycle_state != expected:
            raise ValueError(
                f"Workflow is in {workflow.lifecycle_state.value}; "
                f"expected {expected.value}."
            )

    @staticmethod
    def review_complete(workflow: IntegrityWorkflow) -> IntegrityWorkflow:
        if workflow.lifecycle_state not in {
            WorkflowState.PROPOSALS_PENDING_REVIEW,
            WorkflowState.INVESTIGATION_COMPLETE,
        }:
            raise ValueError("Workflow is not awaiting proposal review.")

        if not workflow.proposal_ids:
            raise ValueError("No proposals exist to review.")

        if (
            set(workflow.accepted_proposal_ids)
            | set(workflow.rejected_proposal_ids)
        ) != set(workflow.proposal_ids):
            raise ValueError("Every proposal must have a recorded decision.")

        workflow.lifecycle_state = WorkflowState.REVIEW_COMPLETE
        return workflow

    @staticmethod
    def record_remediation(
        workflow: IntegrityWorkflow,
        notes: str,
    ) -> IntegrityWorkflow:
        WorkflowEngine.require_state(
            workflow,
            WorkflowState.REVIEW_COMPLETE,
        )

        if not workflow.accepted_proposal_ids:
            raise ValueError("No proposals were accepted for remediation.")

        if not notes.strip():
            raise ValueError("Remediation notes are required.")

        workflow.remediation_notes = notes.strip()
        workflow.remediation_recorded_at = workflow.updated_at
        workflow.lifecycle_state = WorkflowState.REMEDIATION_RECORDED
        return workflow

    @staticmethod
    def complete_reinvestigation(
        workflow: IntegrityWorkflow,
        investigation_id: str,
    ) -> IntegrityWorkflow:
        WorkflowEngine.require_state(
            workflow,
            WorkflowState.REMEDIATION_RECORDED,
        )

        if investigation_id == workflow.current_investigation_id:
            raise ValueError("Re-investigation must be a new investigation.")

        workflow.current_investigation_id = investigation_id
        workflow.verification_investigation_id = investigation_id
        workflow.lifecycle_state = WorkflowState.REINVESTIGATION_COMPLETE
        return workflow

    @staticmethod
    def complete_verification(
        workflow: IntegrityWorkflow,
        unresolved_finding_ids: list[str],
    ) -> IntegrityWorkflow:
        WorkflowEngine.require_state(
            workflow,
            WorkflowState.REINVESTIGATION_COMPLETE,
        )

        workflow.unresolved_finding_ids = unresolved_finding_ids

        workflow.lifecycle_state = (
            WorkflowState.UNRESOLVED
            if unresolved_finding_ids
            else WorkflowState.VERIFIED
        )

        return workflow

    @staticmethod
    def close(workflow: IntegrityWorkflow) -> IntegrityWorkflow:
        if workflow.lifecycle_state not in {
            WorkflowState.VERIFIED,
            WorkflowState.UNRESOLVED,
        }:
            raise ValueError("Workflow cannot be closed at this stage.")

        workflow.lifecycle_state = WorkflowState.CLOSED
        return workflow
