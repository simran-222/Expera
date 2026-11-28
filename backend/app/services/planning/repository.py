"""SQLite repository for persisted EXPERA experiment plans."""

import json
import sqlite3
from datetime import datetime, timezone

from app.services.planning.models import ExperimentPlan


def _utc_now() -> str:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


class ExperimentPlanRepository:
    """Persist and retrieve experiment plans."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(self, plan: ExperimentPlan) -> ExperimentPlan:
        """Persist a newly generated experiment plan."""
        now = _utc_now()

        plan.created_at = now
        plan.updated_at = now

        payload = plan.model_dump(mode="json")
        source_input = plan.source_input.model_dump(mode="json")

        self.conn.execute(
            """
            INSERT INTO experiment_plans (
                plan_id,
                version,
                lifecycle_state,
                source_input_json,
                payload_json,
                contract_id,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(plan.plan_id),
                plan.version,
                plan.lifecycle_state.value,
                json.dumps(source_input),
                json.dumps(payload),
                plan.contract_id,
                now,
                now,
            ),
        )
        self.conn.commit()

        return plan

    def get(self, plan_id: str) -> ExperimentPlan | None:
        """Retrieve an experiment plan by ID."""
        row = self.conn.execute(
            """
            SELECT payload_json
            FROM experiment_plans
            WHERE plan_id = ?
            """,
            (plan_id,),
        ).fetchone()

        if row is None:
            return None

        return ExperimentPlan.model_validate(
            json.loads(row["payload_json"])
        )

    def list(self, limit: int = 50, offset: int = 0) -> list[ExperimentPlan]:
        """Return experiment plans ordered by most recently updated."""
        rows = self.conn.execute(
            """
            SELECT payload_json
            FROM experiment_plans
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()

        return [
            ExperimentPlan.model_validate(json.loads(row["payload_json"]))
            for row in rows
        ]

    def update(
        self, plan: ExperimentPlan, *, commit: bool = True
    ) -> ExperimentPlan:
        """Update an existing experiment plan."""
        existing = self.conn.execute(
            """
            SELECT created_at
            FROM experiment_plans
            WHERE plan_id = ?
            """,
            (str(plan.plan_id),),
        ).fetchone()

        if existing is None:
            raise ValueError(f"Experiment plan not found: {plan.plan_id}")

        now = _utc_now()
        plan.created_at = existing["created_at"]
        plan.updated_at = now

        payload = plan.model_dump(mode="json")
        source_input = plan.source_input.model_dump(mode="json")

        cursor = self.conn.execute(
            """
            UPDATE experiment_plans
            SET version = ?,
                lifecycle_state = ?,
                source_input_json = ?,
                payload_json = ?,
                contract_id = ?,
                updated_at = ?
            WHERE plan_id = ?
            """,
            (
                plan.version,
                plan.lifecycle_state.value,
                json.dumps(source_input),
                json.dumps(payload),
                plan.contract_id,
                now,
                str(plan.plan_id),
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError(f"Failed to update experiment plan: {plan.plan_id}")

        if commit:
            self.conn.commit()
        return plan