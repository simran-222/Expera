"""Structured corrective proposals derived from EXPERA investigations."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ProposalType(str, Enum):
    CORRECTION = "correction"
    REVIEW = "review"
    VERIFICATION = "verification"


class ProposalStatus(str, Enum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    RESOLVED = "resolved"


class CorrectiveProposal(BaseModel):
    """Traceable, non-executable proposal derived from a finding."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    investigation_id: str
    contract_id: str
    finding_id: str
    check_name: str
    proposal_type: ProposalType
    status: ProposalStatus = ProposalStatus.PROPOSED

    title: str
    problem: str
    action: str
    rationale: str
    verification_plan: list[str] = Field(default_factory=list)
    risk: str

    evidence_refs: list[str] = Field(default_factory=list)
    expected: Any = None
    observed: Any = None

    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ProposalGenerationResult(BaseModel):
    """Result of generating proposals from an investigation."""

    investigation_id: str
    contract_id: str
    proposals: list[CorrectiveProposal] = Field(default_factory=list)
    skipped_finding_ids: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=utc_now)
