"""Models for the experiment integrity workflow lifecycle."""

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowState(str, Enum):
    INVESTIGATION_COMPLETE = "INVESTIGATION_COMPLETE"
    PROPOSALS_PENDING_REVIEW = "PROPOSALS_PENDING_REVIEW"
    REVIEW_COMPLETE = "REVIEW_COMPLETE"
    REMEDIATION_RECORDED = "REMEDIATION_RECORDED"
    REINVESTIGATION_COMPLETE = "REINVESTIGATION_COMPLETE"
    VERIFIED = "VERIFIED"
    UNRESOLVED = "UNRESOLVED"
    CLOSED = "CLOSED"


class WorkflowEventType(str, Enum):
    CREATED = "CREATED"
    CONFIGURATION_INSPECTION_RECORDED = "CONFIGURATION_INSPECTION_RECORDED"
    PROPOSALS_GENERATED = "PROPOSALS_GENERATED"
    PROPOSAL_ACCEPTED = "PROPOSAL_ACCEPTED"
    PROPOSAL_REJECTED = "PROPOSAL_REJECTED"
    REVIEW_COMPLETED = "REVIEW_COMPLETED"
    ACTION_CANDIDATE_CREATED = "ACTION_CANDIDATE_CREATED"
    ACTION_APPROVED = "ACTION_APPROVED"
    ACTION_SIMULATED = "ACTION_SIMULATED"
    ACTION_VERIFICATION_RECORDED = "ACTION_VERIFICATION_RECORDED"
    REMEDIATION_RECORDED = "REMEDIATION_RECORDED"
    REINVESTIGATION_COMPLETED = "REINVESTIGATION_COMPLETED"
    VERIFICATION_COMPLETED = "VERIFICATION_COMPLETED"
    CLOSED = "CLOSED"


class WorkflowEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    workflow_id: str
    event_type: WorkflowEventType
    payload: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class IntegrityWorkflow(BaseModel):
    workflow_id: str = Field(default_factory=lambda: str(uuid4()))
    contract_id: str
    initial_investigation_id: str
    current_investigation_id: str
    lifecycle_state: WorkflowState = WorkflowState.INVESTIGATION_COMPLETE
    proposal_ids: list[str] = Field(default_factory=list)
    accepted_proposal_ids: list[str] = Field(default_factory=list)
    rejected_proposal_ids: list[str] = Field(default_factory=list)
    remediation_notes: str | None = None
    remediation_recorded_at: datetime | None = None
    verification_investigation_id: str | None = None
    unresolved_finding_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class WorkflowCreateRequest(BaseModel):
    investigation_id: str


class ProposalDecisionRequest(BaseModel):
    decision: str


class RemediationRecordRequest(BaseModel):
    notes: str = Field(min_length=3, max_length=5000)


class WorkflowCloseRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)

