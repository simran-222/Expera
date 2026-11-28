from uuid import uuid4

from app.services.execution.models import (
    ActionOperation,
    ActionStatus,
    ApprovedAction,
)
from app.services.investigation.models import (
    EvidenceSource,
    FindingStatus,
    InvestigationReport,
)
from app.services.proposals.models import (
    CorrectiveProposal,
    ProposalStatus,
    ProposalType,
)


def build_approved_action_candidate(
    *,
    workflow_id: str,
    contract,
    report: InvestigationReport,
    proposal: CorrectiveProposal,
) -> ApprovedAction:
    """Build a narrowly scoped, pending action from accepted evidence."""

    binding = contract.flagsmith_binding
    expectations = contract.integrity_expectations

    if proposal.status != ProposalStatus.ACCEPTED:
        raise ValueError("Only accepted proposals can produce action candidates.")

    if proposal.proposal_type != ProposalType.CORRECTION:
        raise ValueError("Review and verification proposals are not executable.")

    if proposal.check_name != "environment_feature_state":
        raise ValueError("This finding type has no supported automated action.")

    if proposal.contract_id != contract.contract_id:
        raise ValueError("Proposal does not belong to the supplied contract.")

    if report.contract_id != contract.contract_id:
        raise ValueError("Investigation does not belong to the supplied contract.")

    if proposal.investigation_id != report.id:
        raise ValueError("Proposal and investigation do not match.")

    if expectations.require_flag_enabled_in_environment is not True:
        raise ValueError("The contract does not require the feature to be enabled.")

    finding_matches = [
        item
        for item in report.findings
        if item.id == proposal.finding_id
    ]
    if len(finding_matches) != 1:
        raise ValueError("The proposal must reference exactly one finding.")

    finding = finding_matches[0]
    if finding.status != FindingStatus.FAIL:
        raise ValueError("Only failed findings can produce action candidates.")

    if finding.check_name != "environment_feature_state":
        raise ValueError("Finding type is not eligible for this action.")

    linked_evidence = [
        item
        for item in report.evidence
        if item.id in proposal.evidence_refs
        and item.id in finding.evidence_ids
        and item.check_name == "environment_feature_state"
        and item.source == EvidenceSource.MANAGEMENT_API
    ]

    if len(linked_evidence) != 1:
        raise ValueError("Exactly one linked Management API evidence record is required.")

    observed = linked_evidence[0].observed_value
    if not isinstance(observed, dict):
        raise ValueError("Management API evidence has an invalid structure.")

    state_id = observed.get("id")
    feature = observed.get("feature")
    environment_id = observed.get("environment")
    enabled = observed.get("enabled")

    if isinstance(feature, dict):
        state_feature_id = feature.get("id")
    else:
        state_feature_id = feature

    feature_evidence = [
        item
        for item in report.evidence
        if item.check_name == "management_feature_exists"
        and item.source == EvidenceSource.MANAGEMENT_API
        and isinstance(item.observed_value, dict)
        and item.observed_value.get("name") == binding.feature_name
    ]

    if len(feature_evidence) != 1:
        raise ValueError(
            "Exactly one independently retrieved bound-feature record is required."
        )

    confirmed_feature = feature_evidence[0].observed_value
    feature_id = confirmed_feature.get("id")
    feature_name = confirmed_feature.get("name")

    if feature_name != binding.feature_name:
        raise ValueError(
            "Management API feature name does not match the contract binding."
        )

    if state_feature_id != feature_id:
        raise ValueError(
            "Environment-state evidence does not match the independently retrieved feature."
        )

    if not isinstance(state_id, int) or state_id <= 0:
        raise ValueError("Evidence does not contain a valid feature-state ID.")

    if not isinstance(feature_id, int) or feature_id <= 0:
        raise ValueError("Evidence does not contain a valid feature ID.")

    if not isinstance(environment_id, int):
        raise ValueError("Evidence does not contain a valid environment ID.")

    if enabled is not False:
        raise ValueError("The evidence does not establish a disabled feature state.")

    try:
        bound_environment_id = int(binding.environment_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("The contract environment ID is not a valid integer.") from exc

    if environment_id != bound_environment_id:
        raise ValueError("Evidence environment does not match the contract binding.")

    if finding.observed is not False or finding.expected is not True:
        raise ValueError("Finding expected/observed values do not support enabling.")

    return ApprovedAction(
        action_id=str(uuid4()),
        workflow_id=workflow_id,
        proposal_id=proposal.id,
        contract_id=contract.contract_id,
        finding_id=finding.id,
        project_id=binding.project_id,
        environment_id=binding.environment_id,
        feature_id=str(feature_id),
        feature_state_id=state_id,
        operation=ActionOperation.SET_ENABLED,
        enabled=True,
        status=ActionStatus.PENDING_APPROVAL,
    )
