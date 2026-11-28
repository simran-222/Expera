import sqlite3

from app.db.database import init_db, create_connection
from app.services.workflow.models import (
    IntegrityWorkflow,
    WorkflowEvent,
    WorkflowEventType,
    WorkflowState,
)
from app.services.workflow.repository import WorkflowRepository


def make_database(tmp_path):
    path = init_db(str(tmp_path / "workflow-test.db"))
    conn = create_connection(str(path))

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
    return conn


def test_workflow_create_get_and_list(tmp_path):
    conn = make_database(tmp_path)
    try:
        repository = WorkflowRepository(conn)
        workflow = IntegrityWorkflow(
            contract_id="contract-1",
            initial_investigation_id="investigation-1",
            current_investigation_id="investigation-1",
        )

        repository.create(workflow)

        assert repository.get(workflow.workflow_id) == workflow
        assert repository.list_by_contract("contract-1") == [workflow]
        assert repository.get("missing-workflow") is None
    finally:
        conn.close()


def test_workflow_update_persists_state(tmp_path):
    conn = make_database(tmp_path)
    try:
        repository = WorkflowRepository(conn)
        workflow = IntegrityWorkflow(
            contract_id="contract-1",
            initial_investigation_id="investigation-1",
            current_investigation_id="investigation-1",
        )
        repository.create(workflow)

        workflow.lifecycle_state = WorkflowState.UNRESOLVED
        workflow.unresolved_finding_ids = ["finding-1"]
        repository.update(workflow)

        stored = repository.get(workflow.workflow_id)
        assert stored.lifecycle_state == WorkflowState.UNRESOLVED
        assert stored.unresolved_finding_ids == ["finding-1"]
    finally:
        conn.close()


def test_workflow_events_are_persisted_in_order(tmp_path):
    conn = make_database(tmp_path)
    try:
        repository = WorkflowRepository(conn)
        workflow = IntegrityWorkflow(
            contract_id="contract-1",
            initial_investigation_id="investigation-1",
            current_investigation_id="investigation-1",
        )
        repository.create(workflow)

        event = WorkflowEvent(
            workflow_id=workflow.workflow_id,
            event_type=WorkflowEventType.CREATED,
            payload={"source": "test"},
        )
        repository.add_event(event)

        events = repository.list_events(workflow.workflow_id)
        assert len(events) == 1
        assert events[0]["event_type"] == "CREATED"
        assert events[0]["payload"] == {"source": "test"}
        assert events[0]["event_id"] == event.event_id
    finally:
        conn.close()
