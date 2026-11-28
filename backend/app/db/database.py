"""SQLite connection infrastructure and schema initialization for EXPERA."""

from collections.abc import Generator
from pathlib import Path
import sqlite3

from app.core.config import get_settings


def resolve_database_path(db_path: str | None = None) -> Path:
    """Resolve the SQLite file path and ensure its parent directory exists."""
    raw_path = db_path or get_settings().database_path
    path = Path(raw_path)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[2] / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def create_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Create a configured SQLite connection."""
    resolved = resolve_database_path(db_path)
    conn = sqlite3.connect(resolved, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: str | None = None) -> Path:
    """Initialize SQLite storage, ensure tables exist, and verify connectivity."""
    resolved = resolve_database_path(db_path)
    conn = create_connection(str(resolved))
    try:
        conn.execute("SELECT 1;").fetchone()
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS integrity_contracts (
                contract_id TEXT PRIMARY KEY,
                experiment_name TEXT NOT NULL,
                description TEXT NOT NULL,
                version INTEGER NOT NULL,
                lifecycle_state TEXT NOT NULL,
                project_id INTEGER NOT NULL,
                environment_id TEXT NOT NULL,
                feature_name TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS contract_validations (
                validation_id TEXT PRIMARY KEY,
                contract_id TEXT NOT NULL,
                contract_version INTEGER NOT NULL,
                readiness_state TEXT NOT NULL,
                validation_mode TEXT NOT NULL,
                flagsmith_live_available INTEGER NOT NULL,
                flag_exists_in_flagsmith INTEGER,
                summary TEXT NOT NULL,
                checks_json TEXT NOT NULL,
                validated_at TEXT NOT NULL,
                FOREIGN KEY (contract_id)
                    REFERENCES integrity_contracts(contract_id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS investigation_reports (
                investigation_id TEXT PRIMARY KEY,
                contract_id TEXT NOT NULL,
                contract_version INTEGER NOT NULL,
                readiness TEXT NOT NULL,
                summary TEXT NOT NULL,
                report_json TEXT NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                FOREIGN KEY (contract_id)
                    REFERENCES integrity_contracts(contract_id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_investigation_reports_contract
                ON investigation_reports(contract_id, started_at DESC);

            CREATE TABLE IF NOT EXISTS experiment_plans (
                plan_id TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                lifecycle_state TEXT NOT NULL,
                source_input_json TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                contract_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_experiment_plans_state
                ON experiment_plans(lifecycle_state);

            CREATE INDEX IF NOT EXISTS idx_experiment_plans_updated
                ON experiment_plans(updated_at DESC);

            CREATE TABLE IF NOT EXISTS integrity_workflows (
    workflow_id TEXT PRIMARY KEY,
    contract_id TEXT NOT NULL,
    initial_investigation_id TEXT NOT NULL,
    current_investigation_id TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (contract_id)
        REFERENCES integrity_contracts(contract_id)
        ON DELETE CASCADE,
    FOREIGN KEY (initial_investigation_id)
        REFERENCES investigation_reports(investigation_id),
    FOREIGN KEY (current_investigation_id)
        REFERENCES investigation_reports(investigation_id)
);

CREATE INDEX IF NOT EXISTS idx_workflows_contract
    ON integrity_workflows(contract_id);

CREATE INDEX IF NOT EXISTS idx_workflows_state
    ON integrity_workflows(lifecycle_state);

CREATE TABLE IF NOT EXISTS workflow_events (
    event_id TEXT PRIMARY KEY,
    workflow_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (workflow_id)
        REFERENCES integrity_workflows(workflow_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_workflow_events_workflow
    ON workflow_events(workflow_id);

CREATE TABLE IF NOT EXISTS corrective_proposals (
                proposal_id TEXT PRIMARY KEY,
                investigation_id TEXT NOT NULL,
                contract_id TEXT NOT NULL,
                finding_id TEXT NOT NULL,
                proposal_type TEXT NOT NULL,
                status TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (investigation_id, finding_id),
                FOREIGN KEY (investigation_id)
                    REFERENCES investigation_reports(investigation_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (contract_id)
                    REFERENCES integrity_contracts(contract_id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_proposals_investigation
                ON corrective_proposals(investigation_id);

            CREATE INDEX IF NOT EXISTS idx_proposals_contract
                ON corrective_proposals(contract_id);

            CREATE INDEX IF NOT EXISTS idx_proposals_status
                ON corrective_proposals(status);

            CREATE TABLE IF NOT EXISTS approved_actions (
                action_id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                proposal_id TEXT NOT NULL,
                status TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (workflow_id)
                    REFERENCES integrity_workflows(workflow_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (proposal_id)
                    REFERENCES corrective_proposals(proposal_id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_actions_workflow
                ON approved_actions(workflow_id);
            """
        )
        conn.commit()
    finally:
        conn.close()
    return resolved


def check_db_connection(db_path: str | None = None) -> bool:
    """Return True if SQLite responds to a lightweight health query."""
    try:
        conn = create_connection(db_path)
        try:
            row = conn.execute("SELECT 1;").fetchone()
            return row is not None and row[0] == 1
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def get_db() -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection for FastAPI route dependencies."""
    conn = create_connection()
    try:
        yield conn
    finally:
        conn.close()