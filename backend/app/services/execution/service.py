from datetime import datetime, timezone
from uuid import uuid4

from app.services.execution.authorization import (
    authorize_execution,
    validate_workflow_approval,
)
from app.services.execution.flagsmith_client import (
    FlagsmithExecutionClient,
)
from app.services.execution.models import (
    ActionStatus,
    ApprovedAction,
)
from app.services.execution.repository import ExecutionRepository


class ActionExecutionService:
    """Execute only persisted, human-approved Flagsmith actions."""

    def __init__(
        self,
        repository: ExecutionRepository,
        client: FlagsmithExecutionClient,
    ):
        self.repository = repository
        self.client = client

    def execute(
        self,
        action_id: str,
        *,
        workflow,
        proposal,
        environment_api_key: str,
        allowed_project_id: str,
        allowed_environment_id: str,
        allowed_feature_id: str,
    ) -> ApprovedAction:
        action = self.repository.get(action_id)

        if action is None:
            raise ValueError("Approved action was not found.")

        validate_workflow_approval(
            action,
            workflow=workflow,
            proposal=proposal,
        )

        if (
            action.project_id != allowed_project_id
            or action.environment_id != allowed_environment_id
            or action.feature_id != allowed_feature_id
        ):
            raise ValueError("Action target differs from contract boundary.")

        authorize_execution(action)

        claimed = self.repository.claim_for_execution(action_id)

        try:
            if action.operation.value != "set_enabled":
                raise ValueError("Unsupported execution operation.")

            verified_state = self.client.set_enabled(
                environment_api_key=environment_api_key,
                feature_state_id=action.feature_state_id,
                expected_feature_id=int(action.feature_id),
                enabled=action.enabled,
            )

            completed = claimed.model_copy(
                update={
                    "status": ActionStatus.EXECUTED,
                    "execution_id": str(uuid4()),
                    "executed_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc),
                    "failure_reason": None,
                }
            )
            self.repository.update(completed)
            return completed

        except Exception as exc:
            failed = claimed.model_copy(
                update={
                    "status": ActionStatus.FAILED,
                    "failure_reason": str(exc)[:500],
                    "updated_at": datetime.now(timezone.utc),
                }
            )
            self.repository.update(failed)
            raise
