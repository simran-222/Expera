"""Structured models for EXPERA investigations and evidence."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FindingSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class FindingStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    REVIEW = "review"
    UNVERIFIED = "unverified"


class EvidenceSource(str, Enum):
    CONTRACT = "contract"
    MANAGEMENT_API = "management_api"
    EDGE_API = "edge_api"
    DETERMINISTIC = "deterministic"
    MISSING = "missing"


class InvestigationReadiness(str, Enum):
    READY = "ready"
    NOT_READY = "not_ready"
    REVIEW_REQUIRED = "review_required"
    INCOMPLETE = "incomplete"


class EvidenceRecord(BaseModel):
    """A traceable observation; never stores API credentials."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    source: EvidenceSource
    check_name: str
    observed_at: datetime = Field(default_factory=utc_now)
    description: str
    observed_value: Any = None
    reference: str | None = None


class InvestigationFinding(BaseModel):
    """A single evidence-backed integrity finding."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    check_name: str
    status: FindingStatus
    severity: FindingSeverity
    title: str
    explanation: str
    expected: Any = None
    observed: Any = None
    evidence_ids: list[str] = Field(default_factory=list)
    recommendation: str | None = None


class InvestigationReport(BaseModel):
    """Complete deterministic investigation output."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    contract_id: str
    contract_version: int
    readiness: InvestigationReadiness
    started_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None
    findings: list[InvestigationFinding] = Field(default_factory=list)
    evidence: list[EvidenceRecord] = Field(default_factory=list)
    summary: str = ""
    unverified_checks: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)