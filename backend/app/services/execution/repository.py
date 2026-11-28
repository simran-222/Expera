import sqlite3
from datetime import datetime, timezone

from app.services.execution.models import ActionStatus, ApprovedAction


class ExecutionRepository:
    """Persist structured actions and their approval lifecycle."""

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS approved_actions (
                action_id TEXT PRIMARY KEY,
                workflow_id TEXT NOT NULL,
                proposal_id TEXT NOT NULL,
                status TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_actions_workflow
            ON approved_actions(workflow_id)
            """
        )
        self.connection.commit()

    def create(self, action: ApprovedAction) -> ApprovedAction:
        self.connection.execute(
            """
            INSERT INTO approved_actions (
                action_id, workflow_id, proposal_id, status,
                payload_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                action.action_id,
                action.workflow_id,
                action.proposal_id,
                action.status.value,
                action.model_dump_json(),
                action.created_at.isoformat(),
                action.updated_at.isoformat(),
            ),
        )
        self.connection.commit()
        return action

    def get(self, action_id: str) -> ApprovedAction | None:
        row = self.connection.execute(
            "SELECT payload_json FROM approved_actions WHERE action_id = ?",
            (action_id,),
        ).fetchone()

        if row is None:
            return None

        return ApprovedAction.model_validate_json(row[0])

    def update(self, action: ApprovedAction) -> ApprovedAction:
        cursor = self.connection.execute(
            """
            UPDATE approved_actions
            SET status = ?, payload_json = ?, updated_at = ?
            WHERE action_id = ?
            """,
            (
                action.status.value,
                action.model_dump_json(),
                action.updated_at.isoformat(),
                action.action_id,
            ),
        )
        self.connection.commit()

        if cursor.rowcount != 1:
            raise ValueError("Action does not exist.")

        return action

    def list_by_workflow(self, workflow_id: str) -> list[ApprovedAction]:
        rows = self.connection.execute(
            """
            SELECT payload_json FROM approved_actions
            WHERE workflow_id = ?
            ORDER BY created_at
            """,
            (workflow_id,),
        ).fetchall()

        return [
            ApprovedAction.model_validate_json(row[0])
            for row in rows
        ]


    def claim_for_execution(self, action_id: str) -> ApprovedAction:
        """Atomically claim an approved action for one execution attempt."""
        action = self.get(action_id)
        if action is None:
            raise ValueError("Action does not exist.")

        claimed = action.model_copy(
            update={
                "status": ActionStatus.EXECUTING,
                "updated_at": datetime.now(timezone.utc),
            }
        )

        cursor = self.connection.execute(
            """
            UPDATE approved_actions
            SET status = ?, payload_json = ?, updated_at = ?
            WHERE action_id = ? AND status = ?
            """,
            (
                claimed.status.value,
                claimed.model_dump_json(),
                claimed.updated_at.isoformat(),
                action_id,
                ActionStatus.APPROVED.value,
            ),
        )
        self.connection.commit()

        if cursor.rowcount != 1:
            raise ValueError(
                "Action is not approved or has already been claimed."
            )

        return claimed

