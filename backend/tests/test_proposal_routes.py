"""Integration tests for EXPERA corrective proposal routes."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.database import create_connection
from app.main import create_app
from app.services.investigation.models import (
    EvidenceRecord,
    EvidenceSource,
    FindingSeverity,
    FindingStatus,
    InvestigationFinding,
    InvestigationReadiness,
    InvestigationReport,
)


def seed_investigation(db_path: str) -> InvestigationReport:
    """Create a persisted contract and investigation for API tests."""

    conn = create_connection(db_path)

    report = InvestigationReport(
        id="investigation-api-1",
        contract_id="contract-api-1",
        contract_version=1,
        readiness=InvestigationReadiness.REVIEW_REQUIRED,
        completed_at=datetime.now(timezone.utc),
        summary="Test investigation with an actionable finding.",
        findings=[
            InvestigationFinding(
                id="finding-api-1",
                check_name="feature_binding",
                status=FindingStatus.FAIL,
                severity=FindingSeverity.HIGH,
                title="Feature binding mismatch",
                explanation="The feature binding does not match expectations.",
                expected="checkout_redesign",
                observed="unexpected_feature",
                evidence_ids=["evidence-api-1"],
            )
        ],
        evidence=[
            EvidenceRecord(
                id="evidence-api-1",
                source=EvidenceSource.CONTRACT,
                check_name="feature_binding",
                description="Recorded feature binding evidence.",
                observed_value="unexpected_feature",
            )
        ],
    )

    conn.execute(
        """
        INSERT INTO integrity_contracts (
            contract_id, experiment_name, description, version,
            lifecycle_state, project_id, environment_id, feature_name,
            payload_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report.contract_id, "API test", "Test contract", 1,
            "draft", 1, "env-api-1", "checkout_redesign",
            "{}", "2026-01-01", "2026-01-01",
        ),
    )

    conn.execute(
        """
        INSERT INTO investigation_reports (
            investigation_id, contract_id, contract_version,
            readiness, summary, report_json, started_at, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report.id,
            report.contract_id,
            report.contract_version,
            report.readiness.value,
            report.summary,
            report.model_dump_json(),
            report.started_at.isoformat(),
            report.completed_at.isoformat(),
        ),
    )

    conn.commit()
    conn.close()

    return report


def create_test_client(tmp_path: Path, monkeypatch):
    """Create an application using an isolated temporary database."""

    db_path = str(tmp_path / "proposal_routes.db")
    isolated = Settings(
        _env_file=None,
        database_path=db_path,
    )

    monkeypatch.setattr("app.main.get_settings", lambda: isolated)
    monkeypatch.setattr("app.db.database.get_settings", lambda: isolated)
    monkeypatch.setattr("app.api.proposals.get_db", __import__(
        "app.db.database", fromlist=["get_db"]
    ).get_db)

    get_settings.cache_clear()

    return TestClient(create_app()), db_path


def test_generate_proposals_from_saved_investigation(
    tmp_path: Path,
    monkeypatch,
):
    """The API generates proposals linked to persisted investigation evidence."""

    client, db_path = create_test_client(tmp_path, monkeypatch)

    with client:
        report = seed_investigation(db_path)

        response = client.post(
            f"/api/proposals/from-investigation/{report.id}"
        )

        assert response.status_code == 201

        data = response.json()
        assert data["investigation_id"] == report.id
        assert data["contract_id"] == report.contract_id
        assert len(data["proposals"]) == 1

        proposal = data["proposals"][0]
        assert proposal["finding_id"] == "finding-api-1"
        assert proposal["investigation_id"] == report.id
        assert proposal["contract_id"] == report.contract_id
        assert proposal["proposal_type"] == "correction"
        assert proposal["status"] == "proposed"
        assert "evidence-api-1" in proposal["evidence_refs"]
        assert "advisory only" in proposal["risk"].lower()

def test_proposal_generation_is_idempotent(tmp_path, monkeypatch):
    """Repeated generation must reuse persisted proposals."""
    client, db_path = create_test_client(tmp_path, monkeypatch)

    with client:
        report = seed_investigation(db_path)
        endpoint = f"/api/proposals/from-investigation/{report.id}"

        first = client.post(endpoint)
        second = client.post(endpoint)

        assert first.status_code == 201
        assert second.status_code == 201

        first_proposal = first.json()["proposals"][0]
        second_proposal = second.json()["proposals"][0]

        assert first_proposal["id"] == second_proposal["id"]
        assert first_proposal["status"] == second_proposal["status"]

        listed = client.get(
            f"/api/proposals/investigation/{report.id}"
        )
        assert listed.status_code == 200
        assert len(listed.json()) == 1



def test_proposal_status_update_through_api(tmp_path, monkeypatch):
    """Proposal status changes must persist and be retrievable."""
    client, db_path = create_test_client(tmp_path, monkeypatch)

    with client:
        report = seed_investigation(db_path)
        response = client.post(
            f"/api/proposals/from-investigation/{report.id}"
        )
        assert response.status_code == 201

        proposal_id = response.json()["proposals"][0]["id"]

        updated = client.patch(
            f"/api/proposals/{proposal_id}/status",
            json={"status": "accepted"},
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "accepted"

        retrieved = client.get(f"/api/proposals/{proposal_id}")
        assert retrieved.status_code == 200
        assert retrieved.json()["status"] == "accepted"

