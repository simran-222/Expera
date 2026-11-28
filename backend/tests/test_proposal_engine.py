"""Tests for deterministic proposal generation."""

from app.services.investigation.models import (
    FindingSeverity,
    FindingStatus,
    InvestigationFinding,
    InvestigationReadiness,
    InvestigationReport,
)
from app.services.proposals.engine import generate_proposals
from app.services.proposals.models import ProposalType


def build_finding(
    check_name: str,
    status: FindingStatus,
    *,
    finding_id: str,
) -> InvestigationFinding:
    return InvestigationFinding(
        id=finding_id,
        check_name=check_name,
        status=status,
        severity=FindingSeverity.MEDIUM,
        title=f"Test finding: {check_name}",
        explanation=f"Test explanation for {check_name}.",
        expected="expected-value",
        observed="observed-value",
        evidence_ids=["evidence-1", "evidence-2"],
    )


def build_report(findings: list[InvestigationFinding]) -> InvestigationReport:
    return InvestigationReport(
        id="investigation-test-1",
        contract_id="contract-test-1",
        contract_version=1,
        readiness=InvestigationReadiness.REVIEW_REQUIRED,
        findings=findings,
    )


def test_fail_generates_correction_proposal():
    finding = build_finding(
        "feature_binding",
        FindingStatus.FAIL,
        finding_id="finding-fail",
    )

    result = generate_proposals(build_report([finding]))

    assert len(result.proposals) == 1
    proposal = result.proposals[0]
    assert proposal.proposal_type == ProposalType.CORRECTION
    assert proposal.finding_id == finding.id
    assert proposal.action
    assert proposal.evidence_refs == finding.evidence_ids


def test_review_generates_review_proposal():
    finding = build_finding(
        "feature_binding",
        FindingStatus.REVIEW,
        finding_id="finding-review",
    )

    result = generate_proposals(build_report([finding]))

    assert len(result.proposals) == 1
    proposal = result.proposals[0]
    assert proposal.proposal_type == ProposalType.REVIEW
    assert "Review the recorded feature binding" in proposal.action


def test_unverified_generates_verification_proposal():
    finding = build_finding(
        "live_variation_configuration",
        FindingStatus.UNVERIFIED,
        finding_id="finding-unverified",
    )

    result = generate_proposals(build_report([finding]))

    assert len(result.proposals) == 1
    proposal = result.proposals[0]
    assert proposal.proposal_type == ProposalType.VERIFICATION
    assert "authoritative evidence" in proposal.action.lower()


def test_pass_finding_is_skipped():
    finding = build_finding(
        "feature_binding",
        FindingStatus.PASS,
        finding_id="finding-pass",
    )

    result = generate_proposals(build_report([finding]))

    assert result.proposals == []
    assert finding.id in result.skipped_finding_ids


def test_unknown_check_is_skipped():
    finding = build_finding(
        "unknown_check",
        FindingStatus.FAIL,
        finding_id="finding-unknown",
    )

    result = generate_proposals(build_report([finding]))

    assert result.proposals == []
    assert finding.id in result.skipped_finding_ids


def test_proposal_preserves_investigation_and_evidence_links():
    finding = build_finding(
        "feature_binding",
        FindingStatus.FAIL,
        finding_id="finding-linked",
    )
    report = build_report([finding])

    result = generate_proposals(report)
    proposal = result.proposals[0]

    assert proposal.investigation_id == report.id
    assert proposal.contract_id == report.contract_id
    assert proposal.finding_id == finding.id
    assert proposal.evidence_refs == finding.evidence_ids
    assert proposal.expected == finding.expected
    assert proposal.observed == finding.observed


def test_mixed_findings_are_processed_deterministically():
    findings = [
        build_finding("feature_binding", FindingStatus.FAIL, finding_id="f1"),
        build_finding("feature_binding", FindingStatus.REVIEW, finding_id="f2"),
        build_finding("feature_binding", FindingStatus.PASS, finding_id="f3"),
        build_finding("unknown_check", FindingStatus.FAIL, finding_id="f4"),
    ]

    result = generate_proposals(build_report(findings))

    assert [p.finding_id for p in result.proposals] == ["f1", "f2"]
    assert result.skipped_finding_ids == ["f3", "f4"]
