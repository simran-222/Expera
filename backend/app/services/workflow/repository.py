"""SQLite repository for integrity workflow lifecycle records."""

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app.services.workflow.models import (
    IntegrityWorkflow,
    WorkflowEvent,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowRepository:
    """Persist and retrieve workflows and their audit events."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(self, workflow: IntegrityWorkflow) -> IntegrityWorkflow:
        payload = workflow.model_dump(mode="json")

        self.conn.execute(
            """
            INSERT INTO integrity_workflows (
                workflow_id,
                contract_id,
                initial_investigation_id,
                current_investigation_id,
                lifecycle_state,
                payload_json,
                created_at,
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                workflow.workflow_id,
                workflow.contract_id,
                workflow.initial_investigation_id,
                workflow.current_investigation_id,
                workflow.lifecycle_state.value,
                json.dumps(payload),
                workflow.created_at.isoformat(),
                workflow.updated_at.isoformat(),
            ),
        )
        self.conn.commit()
        return workflow

    def get(self, workflow_id: str) -> IntegrityWorkflow | None:
        row = self.conn.execute(
            """
            SELECT payload_json
            FROM integrity_workflows
            WHERE workflow_id = ?
            """,
            (workflow_id,),
        ).fetchone()

        if row is None:
            return None

        return IntegrityWorkflow.model_validate_json(row["payload_json"])

    def list_by_contract(self, contract_id: str) -> list[IntegrityWorkflow]:
        rows = self.conn.execute(
            """
            SELECT payload_json
            FROM integrity_workflows
            WHERE contract_id = ?
            ORDER BY created_at DESC
            """,
            (contract_id,),
        ).fetchall()

        return [
            IntegrityWorkflow.model_validate_json(row["payload_json"])
            for row in rows
        ]

    def update(self, workflow: IntegrityWorkflow) -> IntegrityWorkflow:
        workflow.updated_at = _utc_now()

        payload = workflow.model_dump(mode="json")

        cursor = self.conn.execute(
            """
            UPDATE integrity_workflows
            SET current_investigation_id = ?,
                lifecycle_state = ?,
                payload_json = ?,
                updated_at = ?
            WHERE workflow_id = ?
            """,
            (
                workflow.current_investigation_id,
                workflow.lifecycle_state.value,
                json.dumps(payload),
                workflow.updated_at.isoformat(),
                workflow.workflow_id,
            ),
        )

        if cursor.rowcount != 1:
            self.conn.rollback()
            raise ValueError("Workflow not found during update.")

        self.conn.commit()
        return workflow

    def add_event(self, event: WorkflowEvent) -> WorkflowEvent:
        self.conn.execute(
            """
            INSERT INTO workflow_events (
                event_id,
                workflow_id,
                event_type,
                payload_json,
                created_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                event.event_id,
                event.workflow_id,
                event.event_type.value,
                json.dumps(event.payload),
                event.created_at.isoformat(),
            ),
        )
        self.conn.commit()
        return event

    def list_events(self, workflow_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT event_id, workflow_id, event_type,
                   payload_json, created_at
            FROM workflow_events
            WHERE workflow_id = ?
            ORDER BY created_at ASC
            """,
            (workflow_id,),
        ).fetchall()

        return [
            {
                "event_id": row["event_id"],
                "workflow_id": row["workflow_id"],
                "event_type": row["event_type"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]
