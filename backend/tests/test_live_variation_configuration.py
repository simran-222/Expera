from types import SimpleNamespace

from app.services.investigation.engine import InvestigationEngine
from app.services.investigation.models import FindingStatus


def make_contract():
    return SimpleNamespace(
        contract_id="variation-test",
        version=1,
        flagsmith_binding={
            "project_id": 1,
            "environment_id": "environment-1",
            "feature_name": "checkout",
        },
        experiment_definition={
            "control_variant": "control",
            "treatment_variant": "treatment",
            "owner": "tester",
        },
        metrics={
            "primary_metric_name": "metric",
            "metric_event_name": "conversion",
        },
        integrity_expectations={
            "expected_variants": ["control", "treatment"],
            "expected_allocations": {"control": 50.0, "treatment": 50.0},
            "identity_requirements": ["user_id"],
            "required_events": ["conversion"],
            "required_evidence": [],
            "exposure_metric_relationship": "Exposure precedes conversion.",
            "custom_rules": [],
        },
    )


def make_client(variations):
    feature = SimpleNamespace(
        id=7,
        name="checkout",
        type="MULTIVARIATE",
        variations=variations,
        multivariate=None,
        model_dump=lambda: {
            "id": 7,
            "name": "checkout",
            "type": "MULTIVARIATE",
            "variations": variations,
        },
    )
    state = SimpleNamespace(
        id=1,
        feature=7,
        enabled=True,
        feature_state_value=None,
        model_dump=lambda: {"id": 1, "feature": 7, "enabled": True},
    )
    return SimpleNamespace(
        list_features=lambda project_id: SimpleNamespace(items=[feature]),
        get_allowed_environment_feature_states=lambda project_id, environment_id: (
            SimpleNamespace(items=[state])
        ),
    )


def get_finding(report, check_name):
    return next(f for f in report.findings if f.check_name == check_name)


def test_live_variations_matching_contract_pass():
    variations = [
        {"name": "control", "percentage": 50},
        {"name": "treatment", "percentage": 50},
    ]
    report = InvestigationEngine().investigate(
        make_contract(), management_client=make_client(variations)
    )
    finding = get_finding(report, "live_variation_configuration")
    assert finding.status == FindingStatus.PASS


def test_live_variations_mismatching_allocations_fail():
    variations = [
        {"name": "control", "percentage": 70},
        {"name": "treatment", "percentage": 30},
    ]
    report = InvestigationEngine().investigate(
        make_contract(), management_client=make_client(variations)
    )
    finding = get_finding(report, "live_variation_configuration")
    assert finding.status == FindingStatus.FAIL


def test_unsupported_live_variations_remain_unverified():
    report = InvestigationEngine().investigate(
        make_contract(),
        management_client=make_client({"unexpected": "format"}),
    )
    finding = get_finding(report, "live_variation_configuration")
    assert finding.status == FindingStatus.UNVERIFIED
    assert "live_variation_configuration" in report.unverified_checks
