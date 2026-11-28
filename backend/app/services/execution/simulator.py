"""Safe simulated execution adapter for approved EXPERA actions."""

from datetime import datetime, timezone
from uuid import uuid4

from app.services.execution.models import ApprovedAction, ActionOperation


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SimulatedExecutionResult:
    """Structured result of a simulated corrective action."""

    def __init__(
        self,
        execution_id: str,
        action_id: str,
        operation: str,
        target: str,
        previous_value: bool,
        requested_value: bool,
        simulated: bool,
        message: str,
        created_at: datetime,
    ):
        self.execution_id = execution_id
        self.action_id = action_id
        self.operation = operation
        self.target = target
        self.previous_value = previous_value
        self.requested_value = requested_value
        self.simulated = simulated
        self.message = message
        self.created_at = created_at


class SimulatedExecutionAdapter:
    """Simulate an approved, narrowly scoped corrective action."""

    def execute(self, action: ApprovedAction) -> SimulatedExecutionResult:
        if action.operation != ActionOperation.SET_ENABLED:
            raise ValueError("Unsupported simulated operation.")

        if action.status.value != "approved":
            raise ValueError("Only approved actions can be simulated.")

        return SimulatedExecutionResult(
            execution_id=str(uuid4()),
            action_id=action.action_id,
            operation=action.operation.value,
            target=(
                f"project={action.project_id}, "
                f"environment={action.environment_id}, "
                f"feature={action.feature_id}, "
                f"feature_state={action.feature_state_id}"
            ),
            previous_value=not action.enabled,
            requested_value=action.enabled,
            simulated=True,
            message="Action simulated successfully. No external configuration was modified.",
            created_at=utc_now(),
        )
