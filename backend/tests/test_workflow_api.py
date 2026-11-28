from fastapi.testclient import TestClient

from app.db.database import init_db, create_connection
from app.main import create_app
from app.api.workflow import router
from app.db.database import get_db


def test_workflow_api_returns_404_for_missing_workflow(tmp_path):
    db_path = init_db(str(tmp_path / "workflow-api-test.db"))
    conn = create_connection(str(db_path))

    app = create_app()

    def override_get_db():
        try:
            yield conn
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.get("/api/workflows/missing-workflow")

        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
        conn.close()


def test_workflow_api_returns_404_for_missing_workflow_events(tmp_path):
    db_path = init_db(str(tmp_path / "workflow-events-api-test.db"))
    conn = create_connection(str(db_path))

    app = create_app()

    def override_get_db():
        try:
            yield conn
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/workflows/missing-workflow/events"
            )

        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
        conn.close()

def test_workflow_api_retrieves_persisted_workflow_and_events(tmp_path):
    from app.services.workflow.models import (
        IntegrityWorkflow,
        WorkflowEvent,
        WorkflowEventType,
    )
    from app.services.workflow.repository import WorkflowRepository

    db_path = init_db(str(tmp_path / "workflow-retrieval-api-test.db"))
    conn = create_connection(str(db_path))

    conn.execute(
        """
        INSERT INTO integrity_contracts (
            contract_id, experiment_name, description, version,
            lifecycle_state, project_id, environment_id,
            feature_name, payload_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "contract-1", "Test experiment", "Test", 1,
            "ACTIVE", 1, "development", "test_flag",
            "{}", "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:00+00:00",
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
            "investigation-1", "contract-1", 1,
            "READY", "Test report", "{}",
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:01+00:00",
        ),
    )
    conn.commit()

    workflow = IntegrityWorkflow(
        contract_id="contract-1",
        initial_investigation_id="investigation-1",
        current_investigation_id="investigation-1",
    )
    repository = WorkflowRepository(conn)
    repository.create(workflow)

    event = WorkflowEvent(
        workflow_id=workflow.workflow_id,
        event_type=WorkflowEventType.CREATED,
        payload={"source": "integration-test"},
    )
    repository.add_event(event)

    app = create_app()

    def override_get_db():
        try:
            yield conn
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            workflow_response = client.get(
                f"/api/workflows/{workflow.workflow_id}"
            )
            events_response = client.get(
                f"/api/workflows/{workflow.workflow_id}/events"
            )

        assert workflow_response.status_code == 200
        assert workflow_response.json()["workflow_id"] == workflow.workflow_id

        assert events_response.status_code == 200
        events = events_response.json()
        assert len(events) == 1
        assert events[0]["event_type"] == "CREATED"
        assert events[0]["payload"] == {"source": "integration-test"}
    finally:
        app.dependency_overrides.clear()
        conn.close()

def test_workflow_api_rejects_unknown_proposal_decision(tmp_path):
    from app.services.workflow.models import IntegrityWorkflow

    db_path = init_db(str(tmp_path / "workflow-decision-api-test.db"))
    conn = create_connection(str(db_path))

    conn.execute(
        """
        INSERT INTO integrity_contracts (
            contract_id, experiment_name, description, version,
            lifecycle_state, project_id, environment_id,
            feature_name, payload_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "contract-1", "Test experiment", "Test", 1,
            "ACTIVE", 1, "development", "test_flag",
            "{}", "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:00+00:00",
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
            "investigation-1", "contract-1", 1,
            "READY", "Test report", "{}",
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:01+00:00",
        ),
    )
    conn.commit()

    workflow = IntegrityWorkflow(
        contract_id="contract-1",
        initial_investigation_id="investigation-1",
        current_investigation_id="investigation-1",
    )

    from app.services.workflow.repository import WorkflowRepository
    WorkflowRepository(conn).create(workflow)

    app = create_app()

    def override_get_db():
        try:
            yield conn
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            response = client.post(
                f"/api/workflows/{workflow.workflow_id}/proposals/missing-proposal/decision",
                json={"decision": "ACCEPT"},
            )

        assert response.status_code == 400
    finally:
        app.dependency_overrides.clear()
        conn.close()

def test_workflow_api_accepts_generated_proposal(tmp_path):
    from app.core.config import Settings
    from app.services.investigation.models import (
        EvidenceRecord,
        EvidenceSource,
        FindingSeverity,
        FindingStatus,
        InvestigationFinding,
        InvestigationReport,
        InvestigationReadiness,
    )

    db_path = init_db(str(tmp_path / "workflow-review-api-test.db"))
    conn = create_connection(str(db_path))

    conn.execute(
        """
        INSERT INTO integrity_contracts (
            contract_id, experiment_name, description, version,
            lifecycle_state, project_id, environment_id,
            feature_name, payload_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "contract-api-1", "Test experiment", "Test", 1,
            "ACTIVE", 1, "development", "test_flag",
            "{}", "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:00+00:00",
        ),
    )

    report = InvestigationReport(
        id="investigation-api-1",
        contract_id="contract-api-1",
        contract_version=1,
        readiness=InvestigationReadiness.REVIEW_REQUIRED,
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
        INSERT INTO investigation_reports (
            investigation_id, contract_id, contract_version,
            readiness, summary, report_json, started_at, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report.id, report.contract_id, report.contract_version,
            report.readiness.value, report.summary,
            report.model_dump_json(),
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:01+00:00",
        ),
    )
    conn.commit()

    app = create_app()

    def override_get_db():
        try:
            yield conn
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            create_response = client.post(
                "/api/workflows",
                json={"investigation_id": report.id},
            )

            assert create_response.status_code == 200
            workflow_data = create_response.json()
            workflow_id = workflow_data["workflow_id"]
            proposal_ids = workflow_data["proposal_ids"]

            assert len(proposal_ids) == 1
            proposal_id = proposal_ids[0]

            decision_response = client.post(
                f"/api/workflows/{workflow_id}/proposals/{proposal_id}/decision",
                json={"decision": "ACCEPT"},
            )

            assert decision_response.status_code == 200

            workflow_response = client.get(
                f"/api/workflows/{workflow_id}"
            )
            assert workflow_response.status_code == 200

            stored_workflow = workflow_response.json()
            assert proposal_id in stored_workflow["accepted_proposal_ids"]
    finally:
        app.dependency_overrides.clear()
        conn.close()

def test_workflow_api_rejects_and_persists_generated_proposal(tmp_path):
    from app.services.investigation.models import (
        EvidenceRecord,
        EvidenceSource,
        FindingSeverity,
        FindingStatus,
        InvestigationFinding,
        InvestigationReport,
        InvestigationReadiness,
    )

    db_path = init_db(str(tmp_path / "workflow-rejection-api-test.db"))
    conn = create_connection(str(db_path))

    conn.execute(
        """
        INSERT INTO integrity_contracts (
            contract_id, experiment_name, description, version,
            lifecycle_state, project_id, environment_id,
            feature_name, payload_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "contract-rejection-1", "Test experiment", "Test", 1,
            "ACTIVE", 1, "development", "test_flag",
            "{}", "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:00+00:00",
        ),
    )

    report = InvestigationReport(
        id="investigation-rejection-1",
        contract_id="contract-rejection-1",
        contract_version=1,
        readiness=InvestigationReadiness.REVIEW_REQUIRED,
        summary="Test investigation with an actionable finding.",
        findings=[
            InvestigationFinding(
                id="finding-rejection-1",
                check_name="feature_binding",
                status=FindingStatus.FAIL,
                severity=FindingSeverity.HIGH,
                title="Feature binding mismatch",
                explanation="The feature binding does not match expectations.",
                expected="checkout_redesign",
                observed="unexpected_feature",
                evidence_ids=["evidence-rejection-1"],
            )
        ],
        evidence=[
            EvidenceRecord(
                id="evidence-rejection-1",
                source=EvidenceSource.CONTRACT,
                check_name="feature_binding",
                description="Recorded feature binding evidence.",
                observed_value="unexpected_feature",
            )
        ],
    )

    conn.execute(
        """
        INSERT INTO investigation_reports (
            investigation_id, contract_id, contract_version,
            readiness, summary, report_json, started_at, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report.id, report.contract_id, report.contract_version,
            report.readiness.value, report.summary,
            report.model_dump_json(),
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:01+00:00",
        ),
    )
    conn.commit()

    app = create_app()

    def override_get_db():
        try:
            yield conn
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            create_response = client.post(
                "/api/workflows",
                json={"investigation_id": report.id},
            )

            assert create_response.status_code == 200
            workflow_data = create_response.json()
            workflow_id = workflow_data["workflow_id"]
            proposal_id = workflow_data["proposal_ids"][0]

            decision_response = client.post(
                f"/api/workflows/{workflow_id}/proposals/{proposal_id}/decision",
                json={"decision": "REJECT"},
            )

            assert decision_response.status_code == 200

            workflow_response = client.get(
                f"/api/workflows/{workflow_id}"
            )
            assert workflow_response.status_code == 200

            stored_workflow = workflow_response.json()
            assert proposal_id in stored_workflow["rejected_proposal_ids"]
            assert proposal_id not in stored_workflow["accepted_proposal_ids"]

            events_response = client.get(
                f"/api/workflows/{workflow_id}/events"
            )
            assert events_response.status_code == 200
            event_types = [
                event["event_type"] for event in events_response.json()
            ]
            assert "PROPOSAL_REJECTED" in event_types
    finally:
        app.dependency_overrides.clear()
        conn.close()
