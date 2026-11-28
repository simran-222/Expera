from types import SimpleNamespace

from app.services.investigation.engine import InvestigationEngine
from app.services.investigation.models import (
    FindingStatus,
    InvestigationReadiness,
)


def make_contract(custom_rules):
    return SimpleNamespace(
        contract_id="custom-rule-test",
        version=1,
        flagsmith_binding={
            "project_id": 1,
            "environment_id": "test-environment",
            "feature_name": "test-feature",
        },
        experiment_definition={
            "control_variant": "control",
            "treatment_variant": "treatment",
            "owner": "test-owner",
        },
        metrics={
            "primary_metric_name": "test-metric",
            "metric_event_name": "test-event",
        },
        integrity_expectations={
            "expected_variants": ["control", "treatment"],
            "expected_allocations": {
                "control": 50.0,
                "treatment": 50.0,
            },
            "identity_requirements": ["user_id"],
            "required_events": ["test-event"],
            "required_evidence": ["test-evidence"],
            "exposure_metric_relationship": "Exposure precedes conversion.",
            "custom_rules": custom_rules,
        },
    )


def test_custom_rule_pass_is_integrated_into_investigation():
    contract = make_contract(
        [
            {
                "rule_id": "owner-required",
                "rule_type": "require_owner",
                "description": "An experiment owner must be defined.",
            }
        ]
    )

    report = InvestigationEngine().investigate(contract)

    custom_findings = [
        finding
        for finding in report.findings
        if finding.check_name == "custom_rule:owner-required"
    ]

    assert len(custom_findings) == 1
    assert custom_findings[0].status == FindingStatus.PASS
    assert len(custom_findings[0].evidence_ids) == 1
    assert any(
        evidence.id == custom_findings[0].evidence_ids[0]
        for evidence in report.evidence
    )


def test_custom_rule_fail_affects_investigation_readiness():
    contract = make_contract(
        [
            {
                "rule_id": "required-identity",
                "rule_type": "require_identity_requirement",
                "description": "The contract must require user_id.",
                "value": "missing_identity",
            }
        ]
    )

    report = InvestigationEngine().investigate(contract)

    custom_findings = [
        finding
        for finding in report.findings
        if finding.check_name == "custom_rule:required-identity"
    ]

    assert len(custom_findings) == 1
    assert custom_findings[0].status == FindingStatus.FAIL
    assert report.readiness == InvestigationReadiness.NOT_READY


def test_legacy_advisory_rule_is_unverified_and_tracked():
    contract = make_contract(
        [
            {
                "rule_id": "legacy-advisory",
                "description": "A legacy advisory rule requires manual review.",
            }
        ]
    )

    report = InvestigationEngine().investigate(contract)

    custom_findings = [
        finding
        for finding in report.findings
        if finding.check_name == "custom_rule:legacy-advisory"
    ]

    assert len(custom_findings) == 1
    assert custom_findings[0].status == FindingStatus.UNVERIFIED
    assert "custom_rule:legacy-advisory" in report.unverified_checks
