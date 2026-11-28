"""SQLite repository for persisted investigation reports."""

import json
import sqlite3
from typing import Any


class InvestigationRepository:
    """Persist and retrieve investigation reports."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def save(self, report: Any) -> None:
        """Persist a completed investigation report."""
        payload = (
            report.id,
            report.contract_id,
            report.contract_version,
            report.readiness.value
            if hasattr(report.readiness, "value")
            else report.readiness,
            report.summary,
            report.model_dump_json(),
            report.started_at.isoformat(),
            report.completed_at.isoformat(),
        )

        self.conn.execute(
            """
            INSERT INTO investigation_reports (
                investigation_id,
                contract_id,
                contract_version,
                readiness,
                summary,
                report_json,
                started_at,
                completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            payload,
        )
        self.conn.commit()

    def get_by_id(self, investigation_id: str) -> dict[str, Any] | None:
        """Retrieve a report by investigation ID."""
        row = self.conn.execute(
            """
            SELECT report_json
            FROM investigation_reports
            WHERE investigation_id = ?
            """,
            (investigation_id,),
        ).fetchone()

        if row is None:
            return None

        return json.loads(row["report_json"])

    def list_by_contract(
        self,
        contract_id: str,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Retrieve investigation history for a contract."""
        rows = self.conn.execute(
            """
            SELECT report_json
            FROM investigation_reports
            WHERE contract_id = ?
            ORDER BY started_at DESC
            LIMIT ?
            """,
            (contract_id, limit),
        ).fetchall()

        return [json.loads(row["report_json"]) for row in rows]