from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ActionOperation(str, Enum):
    SET_ENABLED = "set_enabled"


class ActionStatus(str, Enum):
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    EXECUTING = "executing"
    REJECTED = "rejected"
    EXECUTED = "executed"
    SIMULATED = "simulated"
    FAILED = "failed"


class ApprovedAction(BaseModel):
    """A narrowly scoped Flagsmith action bound to explicit human approval."""

    action_id: str
    workflow_id: str
    proposal_id: str
    contract_id: str
    finding_id: str

    project_id: str
    environment_id: str
    feature_id: str
    feature_state_id: int

    operation: ActionOperation
    enabled: bool

    status: ActionStatus = ActionStatus.PENDING_APPROVAL

    action_digest: str | None = None
    approved_by: str | None = None
    approved_at: datetime | None = None

    executed_at: datetime | None = None
    execution_id: str | None = None
    failure_reason: str | None = None
    simulation_result: dict | None = None

    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


