"""Deterministic generation of evidence-linked corrective proposals."""

from app.services.investigation.models import (
    FindingStatus,
    InvestigationReport,
)
from app.services.proposals.models import (
    CorrectiveProposal,
    ProposalGenerationResult,
    ProposalType,
)
from app.services.proposals.templates import get_template


def generate_proposals(
    report: InvestigationReport,
) -> ProposalGenerationResult:
    """Generate deterministic proposals from investigation findings."""

    proposals: list[CorrectiveProposal] = []
    skipped: list[str] = []

    type_mapping = {
        FindingStatus.FAIL: ProposalType.CORRECTION,
        FindingStatus.REVIEW: ProposalType.REVIEW,
        FindingStatus.UNVERIFIED: ProposalType.VERIFICATION,
    }

    action_field_mapping = {
        ProposalType.CORRECTION: "correction",
        ProposalType.REVIEW: "review",
        ProposalType.VERIFICATION: "verification",
    }

    for finding in report.findings:
        if finding.status == FindingStatus.PASS:
            skipped.append(finding.id)
            continue

        proposal_type = type_mapping.get(finding.status)
        if proposal_type is None:
            skipped.append(finding.id)
            continue

        template = get_template(finding.check_name)

        if template is not None:
            problem = finding.explanation
            action = template[action_field_mapping[proposal_type]]
            title = template["title"]
            verification_plan = template["verification_steps"]
            rationale = (
                f"Generated from the investigation finding "
                f"{finding.check_name} with status "
                f"{finding.status.value.upper()}. "
                f"This proposal is based on the recorded finding "
                f"and its linked evidence."
            )

        elif (
            finding.check_name.startswith("custom_rule:")
            and finding.status == FindingStatus.UNVERIFIED
        ):
            problem = finding.explanation
            observed_instruction = (
                finding.observed
                if isinstance(finding.observed, str)
                and finding.observed.strip()
                else finding.recommendation
                or "Manually evaluate the stated requirement."
            )
            action = (
                f"Manually verify the requirement: {observed_instruction} "
                "Record authoritative evidence and reassess this finding."
            )
            title = f"Verify custom requirement: {finding.check_name.split(':', 1)[1]}"
            verification_plan = [
                "Review the original custom-rule requirement.",
                "Perform the verification outside EXPERA using an authoritative source.",
                "Record the result and supporting evidence.",
                "Run a new investigation to independently reassess the requirement.",
            ]
            rationale = (
                "This custom rule is unverified because EXPERA does not have "
                "deterministic evaluation semantics for it. This proposal "
                "requests manual verification and does not assert that the "
                "requirement has failed."
            )

        else:
            skipped.append(finding.id)
            continue

        proposal = CorrectiveProposal(
            investigation_id=report.id,
            contract_id=report.contract_id,
            finding_id=finding.id,
            check_name=finding.check_name,
            proposal_type=proposal_type,
            title=title,
            problem=problem,
            action=action,
            rationale=rationale,
            verification_plan=verification_plan,
            risk=(
                "This proposal is advisory only. No configuration "
                "changes are executed. Review the source evidence "
                "and approve any external action separately."
            ),
            evidence_refs=finding.evidence_ids,
            expected=finding.expected,
            observed=finding.observed,
        )
        proposals.append(proposal)

    return ProposalGenerationResult(
        investigation_id=report.id,
        contract_id=report.contract_id,
        proposals=proposals,
        skipped_finding_ids=skipped,
    )
