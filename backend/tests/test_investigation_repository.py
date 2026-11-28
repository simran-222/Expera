from datetime import datetime, timezone

from app.db.database import create_connection, init_db
from app.services.investigation.models import (
    EvidenceRecord,
    EvidenceSource,
    FindingSeverity,
    FindingStatus,
    InvestigationFinding,
    InvestigationReadiness,
    InvestigationReport,
)
from app.services.investigation.repository import InvestigationRepository


def make_report(contract_id, started_at):
    evidence = EvidenceRecord(
        source=EvidenceSource.DETERMINISTIC,
        check_name="test_check",
        description="Test evidence.",
        observed_value={"verified": True},
    )

    finding = InvestigationFinding(
        check_name="test_check",
        status=FindingStatus.PASS,
        severity=FindingSeverity.INFO,
        title="Test passed",
        explanation="The test finding passed.",
        observed={"verified": True},
        evidence_ids=[evidence.id],
    )

    return InvestigationReport(
        contract_id=contract_id,
        contract_version=1,
        readiness=InvestigationReadiness.READY,
        started_at=started_at,
        completed_at=started_at,
        findings=[finding],
        evidence=[evidence],
        summary="Test investigation completed.",
        unverified_checks=[],
        errors=[],
    )


def make_repository(db_path, contract_ids):
    init_db(str(db_path))
    conn = create_connection(str(db_path))

    for contract_id in contract_ids:
        conn.execute(
            """
            INSERT INTO integrity_contracts (
                contract_id,
                experiment_name,
                description,
                version,
                lifecycle_state,
                project_id,
                environment_id,
                feature_name,
                payload_json,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                contract_id,
                "Test Experiment",
                "Repository test fixture",
                1,
                "draft",
                1,
                "test-environment",
                "test-feature",
                "{}",
                "2026-11-27T00:00:00+00:00",
                "2026-11-27T00:00:00+00:00",
            ),
        )

    conn.commit()
    return conn, InvestigationRepository(conn)


def test_investigation_round_trip_preserves_findings_and_evidence(tmp_path):
    conn, repo = make_repository(
        tmp_path / "round_trip.db", ["contract-a"]
    )
    timestamp = datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc)
    report = make_report("contract-a", timestamp)

    repo.save(report)
    retrieved = repo.get_by_id(report.id)

    assert retrieved is not None
    assert retrieved["contract_id"] == report.contract_id
    assert retrieved["contract_version"] == report.contract_version
    assert retrieved["readiness"] == report.readiness.value
    assert retrieved["summary"] == report.summary
    assert retrieved["findings"][0]["check_name"] == "test_check"
    assert retrieved["findings"][0]["status"] == FindingStatus.PASS.value
    assert retrieved["evidence"][0]["check_name"] == "test_check"
    assert retrieved["evidence"][0]["observed_value"] == {"verified": True}
    assert (
        retrieved["findings"][0]["evidence_ids"][0]
        == retrieved["evidence"][0]["id"]
    )
    conn.close()


def test_investigation_history_is_newest_first(tmp_path):
    conn, repo = make_repository(
        tmp_path / "history.db", ["contract-a"]
    )

    older = make_report(
        "contract-a",
        datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc),
    )
    newer = make_report(
        "contract-a",
        datetime(2026, 11, 27, 11, 0, tzinfo=timezone.utc),
    )

    repo.save(older)
    repo.save(newer)

    history = repo.list_by_contract("contract-a")

    assert len(history) == 2
    assert history[0]["id"] == newer.id
    assert history[1]["id"] == older.id
    conn.close()


def test_investigation_history_is_isolated_by_contract(tmp_path):
    conn, repo = make_repository(
        tmp_path / "isolation.db", ["contract-a", "contract-b"]
    )

    report_a = make_report(
        "contract-a",
        datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc),
    )
    report_b = make_report(
        "contract-b",
        datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc),
    )

    repo.save(report_a)
    repo.save(report_b)

    history_a = repo.list_by_contract("contract-a")
    history_b = repo.list_by_contract("contract-b")

    assert len(history_a) == 1
    assert len(history_b) == 1
    assert history_a[0]["contract_id"] == "contract-a"
    assert history_b[0]["contract_id"] == "contract-b"
    conn.close()
