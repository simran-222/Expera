"""Orchestration service for the experiment integrity workflow."""

from typing import Any

from app.core.config import Settings
from app.api.flagsmith import _build_edge_client, _build_management_client
from app.services.contracts.repository import ContractRepository
from app.services.investigation.engine import InvestigationEngine
from app.services.investigation.models import FindingStatus
from app.services.investigation.repository import InvestigationRepository
from app.services.proposals.engine import generate_proposals
from app.services.proposals.repository import ProposalRepository
from app.services.proposals.models import ProposalStatus
from app.services.workflow.engine import WorkflowEngine
from app.services.workflow.models import (
    IntegrityWorkflow,
    WorkflowEvent,
    WorkflowEventType,
    WorkflowState,
)
from app.services.workflow.repository import WorkflowRepository
from app.services.execution.repository import ExecutionRepository
from app.services.execution.action_builder import build_approved_action_candidate
from app.services.execution.authorization import (
    approve_action as authorize_action_approval,
    validate_workflow_approval,
)


class WorkflowService:
    """Coordinate investigation, proposal review and verification."""

    def __init__(self, conn: Any, settings: Settings):
        self.conn = conn
        self.settings = settings
        self.workflows = WorkflowRepository(conn)
        self.investigations = InvestigationRepository(conn)
        self.contracts = ContractRepository(conn)
        self.proposals = ProposalRepository(conn)
        self.actions = ExecutionRepository(conn)

    def _event(
        self,
        workflow: IntegrityWorkflow,
        event_type: WorkflowEventType,
        payload: dict | None = None,
    ) -> None:
        self.workflows.add_event(
            WorkflowEvent(
                workflow_id=workflow.workflow_id,
                event_type=event_type,
                payload=payload or {},
            )
        )

    def start(self, investigation_id: str) -> IntegrityWorkflow:
        report = self.investigations.get_by_id(investigation_id)

        if report is None:
            raise ValueError("Investigation not found.")

        if isinstance(report, dict):
            from app.services.investigation.models import InvestigationReport
            report = InvestigationReport.model_validate(report)

        generation = generate_proposals(report)
        persisted = self.proposals.save_many(generation.proposals)

        unresolved_without_proposals = [
            finding.id
            for finding in report.findings
            if finding.status != FindingStatus.PASS
            and finding.id in generation.skipped_finding_ids
        ]

        if persisted:
            initial_state = WorkflowState.PROPOSALS_PENDING_REVIEW
        elif unresolved_without_proposals:
            initial_state = WorkflowState.UNRESOLVED
        else:
            initial_state = WorkflowState.VERIFIED

        workflow = IntegrityWorkflow(
            contract_id=report.contract_id,
            initial_investigation_id=report.id,
            current_investigation_id=report.id,
            verification_investigation_id=(
                report.id if not persisted else None
            ),
            lifecycle_state=initial_state,
            proposal_ids=[proposal.id for proposal in persisted],
            unresolved_finding_ids=unresolved_without_proposals,
        )

        self.workflows.create(workflow)
        self._event(
            workflow,
            WorkflowEventType.CREATED,
            {"investigation_id": report.id},
        )

        if persisted:
            self._event(
                workflow,
                WorkflowEventType.PROPOSALS_GENERATED,
                {"proposal_ids": workflow.proposal_ids},
            )

        return workflow

    def get(self, workflow_id: str) -> IntegrityWorkflow:
        workflow = self.workflows.get(workflow_id)

        if workflow is None:
            raise ValueError("Workflow not found.")

        return workflow

    def decide(
        self,
        workflow_id: str,
        proposal_id: str,
        decision: str,
    ) -> IntegrityWorkflow:
        workflow = self.get(workflow_id)

        if workflow.lifecycle_state != WorkflowState.PROPOSALS_PENDING_REVIEW:
            raise ValueError("Workflow is not awaiting proposal review.")

        if proposal_id not in workflow.proposal_ids:
            raise ValueError("Proposal does not belong to this workflow.")

        decision = decision.strip().lower()

        if decision not in {"accept", "reject"}:
            raise ValueError("Decision must be accept or reject.")

        if proposal_id in workflow.accepted_proposal_ids:
            if decision == "accept":
                return workflow
            raise ValueError("This proposal has already been accepted.")

        if proposal_id in workflow.rejected_proposal_ids:
            if decision == "reject":
                return workflow
            raise ValueError("This proposal has already been rejected.")

        target = (
            ProposalStatus.ACCEPTED
            if decision == "accept"
            else ProposalStatus.REJECTED
        )

        proposal = self.proposals.update_status(proposal_id, target)

        if proposal is None:
            raise ValueError("Proposal not found.")

        if decision == "accept":
            if proposal_id not in workflow.accepted_proposal_ids:
                workflow.accepted_proposal_ids.append(proposal_id)

            event_type = WorkflowEventType.PROPOSAL_ACCEPTED
        else:
            if proposal_id not in workflow.rejected_proposal_ids:
                workflow.rejected_proposal_ids.append(proposal_id)

            event_type = WorkflowEventType.PROPOSAL_REJECTED

        self.workflows.update(workflow)
        self._event(workflow, event_type, {"proposal_id": proposal_id})

        if (
            set(workflow.accepted_proposal_ids)
            | set(workflow.rejected_proposal_ids)
        ) == set(workflow.proposal_ids):
            WorkflowEngine.review_complete(workflow)
            self.workflows.update(workflow)
            self._event(workflow, WorkflowEventType.REVIEW_COMPLETED)

        return workflow

    def record_remediation(
        self,
        workflow_id: str,
        notes: str,
    ) -> IntegrityWorkflow:
        workflow = self.get(workflow_id)

        WorkflowEngine.record_remediation(workflow, notes)
        self.workflows.update(workflow)

        self._event(
            workflow,
            WorkflowEventType.REMEDIATION_RECORDED,
            {"notes": notes.strip()},
        )

        return workflow

    def reinvestigate(self, workflow_id: str) -> IntegrityWorkflow:
        workflow = self.get(workflow_id)

        WorkflowEngine.require_state(
            workflow,
            WorkflowState.REMEDIATION_RECORDED,
        )

        contract = self.contracts.get_by_id(workflow.contract_id)

        if contract is None:
            raise ValueError("Workflow contract not found.")

        management_client = (
            _build_management_client(self.settings)
            if self.settings.has_management_credentials
            else None
        )
        edge_client = (
            _build_edge_client(self.settings)
            if self.settings.has_edge_credentials
            else None
        )

        engine = InvestigationEngine()

        if management_client and edge_client:
            with management_client, edge_client:
                report = engine.investigate(
                    contract,
                    management_client=management_client,
                    edge_client=edge_client,
                )
        elif management_client:
            with management_client:
                report = engine.investigate(
                    contract,
                    management_client=management_client,
                )
        elif edge_client:
            with edge_client:
                report = engine.investigate(
                    contract,
                    edge_client=edge_client,
                )
        else:
            report = engine.investigate(contract)

        self.investigations.save(report)

        WorkflowEngine.complete_reinvestigation(
            workflow,
            report.id,
        )

        self.workflows.update(workflow)

        self._event(
            workflow,
            WorkflowEventType.REINVESTIGATION_COMPLETED,
            {"investigation_id": report.id},
        )

        unresolved = [
            finding.id
            for finding in report.findings
            if finding.status.value != "pass"
        ]

        WorkflowEngine.complete_verification(workflow, unresolved)
        self.workflows.update(workflow)

        self._event(
            workflow,
            WorkflowEventType.VERIFICATION_COMPLETED,
            {
                "investigation_id": report.id,
                "unresolved_finding_ids": unresolved,
                "state": workflow.lifecycle_state.value,
            },
        )

        return workflow

    def close(self, workflow_id: str) -> IntegrityWorkflow:
        workflow = self.get(workflow_id)

        WorkflowEngine.close(workflow)
        self.workflows.update(workflow)

        self._event(workflow, WorkflowEventType.CLOSED)

        return workflow

    def events(self, workflow_id: str) -> list[dict]:
        workflow = self.get(workflow_id)
        return self.workflows.list_events(workflow.workflow_id)
    def simulate_approved_action(self, workflow_id: str, action_id: str):
        """Run an explicitly approved action through the simulation adapter."""
        from app.services.execution.models import ActionStatus
        from app.services.execution.simulator import SimulatedExecutionAdapter

        workflow = self.get(workflow_id)
        action = self.actions.get(action_id)

        if action is None:
            raise ValueError("Action not found.")

        if action.workflow_id != workflow.workflow_id:
            raise ValueError("Action does not belong to this workflow.")

        if action.status != ActionStatus.APPROVED:
            raise ValueError("Action must be approved before simulation.")

        result = SimulatedExecutionAdapter().execute(action)

        action.status = ActionStatus.SIMULATED
        action.execution_id = result.execution_id
        action.executed_at = result.created_at
        action.simulation_result = {
            "execution_id": result.execution_id,
            "action_id": result.action_id,
            "operation": result.operation,
            "target": result.target,
            "previous_value": result.previous_value,
            "requested_value": result.requested_value,
            "simulated": result.simulated,
            "message": result.message,
            "created_at": result.created_at.isoformat(),
        }
        action.updated_at = result.created_at
        self.actions.update(action)

        self._event(
            workflow,
            WorkflowEventType.ACTION_SIMULATED,
            action.simulation_result,
        )

        return action
    def inspect_live_configuration(self, workflow_id: str) -> dict:
        """Inspect bounded Flagsmith configuration using read-only access."""
        from app.services.flagsmith.configuration_service import ConfigurationService

        workflow = self.get(workflow_id)
        contract = self.contracts.get_by_id(workflow.contract_id)
        if contract is None:
            raise ValueError("Workflow contract not found.")

        client = _build_management_client(self.settings)
        with client:
            result = ConfigurationService().inspect_live(contract, client)

        self._event(
            workflow,
            WorkflowEventType.CONFIGURATION_INSPECTION_RECORDED,
            {
                "configuration_inspection": result["inspection"],
                "observation_source": result["observation_source"],
                "read_only": result["read_only"],
            },
        )
        return result
    def inspect_configuration(
        self,
        workflow_id: str,
        observed_configuration: dict,
    ) -> dict:
        """Prepare and inspect configuration for a workflow contract."""
        from app.services.flagsmith.configuration_service import (
            ConfigurationService,
        )

        workflow = self.get(workflow_id)
        contract = self.contracts.get_by_id(workflow.contract_id)

        if contract is None:
            raise ValueError("Workflow contract not found.")

        result = ConfigurationService().inspect(
            contract,
            observed_configuration,
        )

        self._event(
            workflow,
            WorkflowEventType.CONFIGURATION_INSPECTION_RECORDED,
            {
                "configuration_inspection": result["inspection"],
            },
        )

        return result

    def create_action_candidate(self, workflow_id: str, proposal_id: str):
        """Create a bounded action candidate from an accepted proposal."""
        from app.services.execution.models import ActionStatus

        workflow = self.get(workflow_id)

        if proposal_id not in workflow.accepted_proposal_ids:
            raise ValueError("Proposal must be accepted within this workflow.")

        proposal = self.proposals.get_by_id(proposal_id)
        if proposal is None:
            raise ValueError("Proposal not found.")

        contract = self.contracts.get_by_id(workflow.contract_id)
        if contract is None:
            raise ValueError("Workflow contract not found.")

        report = self.investigations.get_by_id(proposal.investigation_id)
        if report is None:
            raise ValueError("Linked investigation not found.")

        candidate = build_approved_action_candidate(
            workflow_id=workflow.workflow_id,
            contract=contract,
            report=report,
            proposal=proposal,
        )

        existing = self.actions.list_by_workflow(workflow.workflow_id)
        if any(item.proposal_id == proposal_id for item in existing):
            raise ValueError("An action candidate already exists for this proposal.")

        self.actions.create(candidate)
        self._event(
            workflow,
            WorkflowEventType.ACTION_CANDIDATE_CREATED,
            {
                "action_id": candidate.action_id,
                "proposal_id": proposal_id,
                "status": ActionStatus.PENDING_APPROVAL.value,
            },
        )
        return candidate

    def approve_action_candidate(
        self,
        workflow_id: str,
        action_id: str,
        approver_id: str,
    ):
        """Approve a candidate after checking workflow, proposal and boundary."""
        workflow = self.get(workflow_id)
        action = self.actions.get(action_id)

        if action is None:
            raise ValueError("Action candidate not found.")

        proposal = self.proposals.get_by_id(action.proposal_id)
        if proposal is None:
            raise ValueError("Associated proposal not found.")

        validate_workflow_approval(
            action,
            workflow=workflow,
            proposal=proposal,
        )

        contract = self.contracts.get_by_id(workflow.contract_id)
        if contract is None:
            raise ValueError("Workflow contract not found.")

        binding = contract.flagsmith_binding

        if proposal.investigation_id != workflow.current_investigation_id:
            raise ValueError(
                "Proposal investigation does not match the workflow's current investigation."
            )

        report = self.investigations.get_by_id(
            proposal.investigation_id
        )
        if report is None:
            raise ValueError("Current investigation not found.")

        if isinstance(report, dict):
            from app.services.investigation.models import InvestigationReport
            report = InvestigationReport.model_validate(report)

        linked_finding = next(
            (
                finding
                for finding in report.findings
                if finding.id == proposal.finding_id
            ),
            None,
        )
        if linked_finding is None:
            raise ValueError(
                "Proposal finding is not present in its linked investigation."
            )

        linked_evidence_ids = set(linked_finding.evidence_ids)

        feature_evidence = [
            item
            for item in report.evidence
            if item.id in linked_evidence_ids
            and item.check_name == "management_feature_exists"
            and item.source.value == "management_api"
            and isinstance(item.observed_value, dict)
            and item.observed_value.get("name") == binding.feature_name
        ]

        if len(feature_evidence) != 1:
            raise ValueError(
                "Approval requires exactly one independently verified bound-feature record."
            )

        verified_feature_id = feature_evidence[0].observed_value.get("id")
        if not isinstance(verified_feature_id, int) or verified_feature_id <= 0:
            raise ValueError("Verified feature evidence has an invalid feature ID.")

        if str(action.feature_id) != str(verified_feature_id):
            raise ValueError(
                "Action feature ID does not match independently verified feature evidence."
            )

        approved = authorize_action_approval(
            action,
            approver_id=approver_id,
            proposal_accepted=True,
            allowed_project_id=str(binding.project_id),
            allowed_environment_id=str(binding.environment_id),
            allowed_feature_id=str(verified_feature_id),
        )

        self.actions.update(approved)
        self._event(
            workflow,
            WorkflowEventType.ACTION_APPROVED,
            {
                "action_id": approved.action_id,
                "approver_id": approved.approved_by,
                "action_digest": approved.action_digest,
            },
        )
        return approved

    def verify_simulated_action(
        self,
        workflow_id: str,
        action_id: str,
        observed_configuration: dict,
    ) -> dict:
        """Independently assess a simulated action against observed configuration."""
        from app.services.execution.models import ActionStatus
        from app.services.flagsmith.configuration_service import (
            ConfigurationService,
        )

        workflow = self.get(workflow_id)
        action = self.actions.get(action_id)

        if action is None:
            raise ValueError("Action not found.")

        if action.workflow_id != workflow.workflow_id:
            raise ValueError("Action does not belong to this workflow.")

        if action.status != ActionStatus.SIMULATED:
            raise ValueError("Only simulated actions can be verified.")

        contract = self.contracts.get_by_id(workflow.contract_id)
        if contract is None:
            raise ValueError("Workflow contract not found.")

        inspection_result = ConfigurationService().inspect(
            contract,
            observed_configuration,
        )
        inspection = inspection_result["inspection"]

        verification = {
            "workflow_id": workflow.workflow_id,
            "action_id": action.action_id,
            "execution_id": action.execution_id,
            "verification_status": inspection["inspection_status"],
            "independent_observation": inspection,
            "simulation_is_not_a_live_change": True,
            "verified_at": __import__(
                "datetime"
            ).datetime.now(__import__("datetime").timezone.utc).isoformat(),
        }

        self._event(
            workflow,
            WorkflowEventType.ACTION_VERIFICATION_RECORDED,
            verification,
        )

        return verification

    def final_report(self, workflow_id: str) -> dict:
        """Assemble a persisted, evidence-linked workflow summary."""
        workflow = self.get(workflow_id)

        initial_report = self.investigations.get_by_id(
            workflow.initial_investigation_id
        )
        current_report = self.investigations.get_by_id(
            workflow.current_investigation_id
        )

        proposals = [
            self.proposals.get_by_id(proposal_id)
            for proposal_id in workflow.proposal_ids
        ]
        proposals = [item for item in proposals if item is not None]

        actions = self.actions.list_by_workflow(workflow_id)
        events = self.workflows.list_events(workflow_id)

        verification_events = [
            event
            for event in events
            if event["event_type"]
            == WorkflowEventType.ACTION_VERIFICATION_RECORDED.value
        ]

        simulated_actions = [
            action
            for action in actions
            if action.simulation_result is not None
        ]

        unresolved = list(workflow.unresolved_finding_ids)

        verification_outcomes = [
            event["payload"].get("verification_status")
            for event in verification_events
        ]
        latest_verification = (
            verification_outcomes[-1]
            if verification_outcomes
            else None
        )

        if latest_verification == "passed":
            verification_decision = "passed"
        elif latest_verification == "issues_found":
            verification_decision = "unresolved"
        elif latest_verification == "unverified":
            verification_decision = "incomplete"
        else:
            verification_decision = "not_performed"

        report = {
            "workflow_id": workflow.workflow_id,
            "contract_id": workflow.contract_id,
            "lifecycle_state": workflow.lifecycle_state.value,
            "created_at": workflow.created_at.isoformat(),
            "updated_at": workflow.updated_at.isoformat(),
            "investigations": {
                "initial": initial_report,
                "current": current_report,
                "verification_investigation_id": (
                    workflow.verification_investigation_id
                ),
            },
            "proposal_summary": {
                "total": len(proposals),
                "accepted_ids": workflow.accepted_proposal_ids,
                "rejected_ids": workflow.rejected_proposal_ids,
                "proposals": [
                    item.model_dump(mode="json") for item in proposals
                ],
            },
            "actions": [
                action.model_dump(mode="json") for action in actions
            ],
            "simulated_actions": [
                action.model_dump(mode="json")
                for action in simulated_actions
            ],
            "independent_action_verification_events": verification_events,
            "verification_decision": verification_decision,
            "latest_verification_status": latest_verification,
            "unresolved_finding_ids": unresolved,
            "audit_events": events,
            "execution_disclaimer": (
                "Simulated actions represent no external configuration change. "
                "Independent observations must be supplied separately. "
                "This report does not claim that live Flagsmith changes occurred."
            ),
            "report_status": (
                "unresolved"
                if unresolved or verification_decision == "unresolved"
                else "incomplete"
                if verification_decision in {"incomplete", "not_performed"}
                else "workflow_recorded"
            ),
        }

        return report


