"""SQLite repository for corrective proposals."""

import json
import sqlite3
from typing import Any

from app.services.proposals.models import CorrectiveProposal


class ProposalRepository:
    """Persist and retrieve investigation-linked proposals."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def save_many(
        self,
        proposals: list[CorrectiveProposal],
    ) -> list[CorrectiveProposal]:
        """Persist proposals idempotently and return persisted records."""

        if not proposals:
            return []

        for proposal in proposals:
            self.conn.execute(
                """
                INSERT OR IGNORE INTO corrective_proposals (
                    proposal_id,
                    investigation_id,
                    contract_id,
                    finding_id,
                    proposal_type,
                    status,
                    payload_json,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    proposal.id,
                    proposal.investigation_id,
                    proposal.contract_id,
                    proposal.finding_id,
                    proposal.proposal_type.value,
                    proposal.status.value,
                    proposal.model_dump_json(),
                    proposal.created_at.isoformat(),
                    proposal.updated_at.isoformat(),
                ),
            )

        self.conn.commit()

        persisted: list[CorrectiveProposal] = []
        for proposal in proposals:
            record = self.get_by_investigation_and_finding(
                proposal.investigation_id,
                proposal.finding_id,
            )
            if record is not None:
                persisted.append(record)

        return persisted

    def get_by_id(
        self,
        proposal_id: str,
    ) -> CorrectiveProposal | None:
        """Retrieve a proposal by its ID."""

        row = self.conn.execute(
            """
            SELECT payload_json
            FROM corrective_proposals
            WHERE proposal_id = ?
            """,
            (proposal_id,),
        ).fetchone()

        if row is None:
            return None

        return CorrectiveProposal.model_validate(
            json.loads(row["payload_json"])
        )

    def get_by_investigation_and_finding(
        self,
        investigation_id: str,
        finding_id: str,
    ) -> CorrectiveProposal | None:
        """Retrieve the proposal for a specific investigation finding."""

        row = self.conn.execute(
            """
            SELECT payload_json
            FROM corrective_proposals
            WHERE investigation_id = ? AND finding_id = ?
            """,
            (investigation_id, finding_id),
        ).fetchone()

        if row is None:
            return None

        return CorrectiveProposal.model_validate(
            json.loads(row["payload_json"])
        )

    def update_status(
        self,
        proposal_id: str,
        new_status: Any,
    ) -> CorrectiveProposal | None:
        """Update proposal status while enforcing lifecycle transitions."""

        from app.services.proposals.models import ProposalStatus

        proposal = self.get_by_id(proposal_id)
        if proposal is None:
            return None

        target = ProposalStatus(new_status)

        allowed_transitions = {
            ProposalStatus.PROPOSED: {
                ProposalStatus.ACCEPTED,
                ProposalStatus.REJECTED,
            },
            ProposalStatus.ACCEPTED: {
                ProposalStatus.RESOLVED,
                ProposalStatus.REJECTED,
            },
            ProposalStatus.REJECTED: set(),
            ProposalStatus.RESOLVED: set(),
        }

        if target not in allowed_transitions[proposal.status]:
            raise ValueError(
                f"Invalid proposal status transition: "
                f"{proposal.status.value} -> {target.value}"
            )

        from datetime import datetime, timezone

        proposal.status = target
        proposal.updated_at = datetime.now(timezone.utc)

        self.conn.execute(
            """
            UPDATE corrective_proposals
            SET status = ?, payload_json = ?, updated_at = ?
            WHERE proposal_id = ?
            """,
            (
                proposal.status.value,
                proposal.model_dump_json(),
                proposal.updated_at.isoformat(),
                proposal_id,
            ),
        )
        self.conn.commit()

        return proposal

    def list_by_investigation(
        self,
        investigation_id: str,
    ) -> list[CorrectiveProposal]:
        """Retrieve proposals associated with an investigation."""

        rows = self.conn.execute(
            """
            SELECT payload_json
            FROM corrective_proposals
            WHERE investigation_id = ?
            ORDER BY created_at ASC, proposal_id ASC
            """,
            (investigation_id,),
        ).fetchall()

        return [
            CorrectiveProposal.model_validate(json.loads(row["payload_json"]))
            for row in rows
        ]

    def list_by_contract(
        self,
        contract_id: str,
    ) -> list[CorrectiveProposal]:
        """Retrieve proposals associated with a contract."""

        rows = self.conn.execute(
            """
            SELECT payload_json
            FROM corrective_proposals
            WHERE contract_id = ?
            ORDER BY created_at DESC
            """,
            (contract_id,),
        ).fetchall()

        return [
            CorrectiveProposal.model_validate(json.loads(row["payload_json"]))
            for row in rows
        ]
