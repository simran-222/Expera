"""API routes for EXPERA experiment planning."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import Settings, get_settings
from app.db.database import get_db
from app.services.contracts.models import (
    ContractCreate,
    ContractLifecycleState,
    ExperimentDefinition,
    FlagsmithBinding,
    IntegrityExpectations,
    MetricsDefinition,
    VariantAllocation,
)
from app.services.contracts.repository import ContractRepository
from app.services.contracts.validator import enforce_contract_boundary
from app.services.flagsmith.exceptions import FlagsmithError
from app.services.planning.models import (
    ExperimentPlan,
    ExperimentPlanInput,
    PlanLifecycleState,
)
from app.services.planning.planner import generate_experiment_plan
from app.services.planning.repository import ExperimentPlanRepository
from app.services.planning.validator import validate_experiment_plan


router = APIRouter()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_plan(
    data: ExperimentPlanInput,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Generate, validate, and persist an experiment plan."""

    plan = generate_experiment_plan(data)
    plan = validate_experiment_plan(plan)

    repository = ExperimentPlanRepository(conn)

    try:
        saved_plan = repository.create(plan)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist experiment plan.",
        ) from exc

    return saved_plan


@router.get("")
def list_plans(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    conn: sqlite3.Connection = Depends(get_db),
):
    """List persisted experiment plans."""

    repository = ExperimentPlanRepository(conn)

    try:
        plans = repository.list(limit=limit, offset=offset)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve experiment plans.",
        ) from exc

    return plans


@router.get("/{plan_id}")
def get_plan(
    plan_id: str,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Retrieve a persisted experiment plan."""

    repository = ExperimentPlanRepository(conn)

    try:
        plan = repository.get(plan_id)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve experiment plan.",
        ) from exc

    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experiment plan not found.",
        )

    return plan


@router.post("/{plan_id}/convert")
def convert_plan_to_contract(
    plan_id: str,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Convert a validated experiment plan into an integrity contract."""

    plan_repository = ExperimentPlanRepository(conn)
    contract_repository = ContractRepository(conn)

    plan = plan_repository.get(plan_id)

    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experiment plan not found.",
        )

    # Idempotency: an already converted plan returns its existing contract.
    if plan.lifecycle_state == PlanLifecycleState.CONVERTED:
        if not plan.contract_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Plan is marked converted but has no contract ID.",
            )

        existing_contract = contract_repository.get_by_id(plan.contract_id)

        if existing_contract is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Converted plan references a missing contract.",
            )

        return {
            "plan": plan,
            "contract": existing_contract,
            "already_converted": True,
        }

    if plan.lifecycle_state != PlanLifecycleState.VALID:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Only VALID plans can be converted. "
                f"Current state: {plan.lifecycle_state.value}"
            ),
        )

    source = plan.source_input

    contract_payload = ContractCreate(
        experiment_name=source.experiment_name,
        description=source.description,
        lifecycle_state=ContractLifecycleState.DRAFT,
        flagsmith_binding=FlagsmithBinding(
            project_id=source.project_id,
            environment_id=source.environment_id,
            feature_name=source.feature_name,
        ),
        experiment_definition=ExperimentDefinition(
            hypothesis=source.hypothesis,
            control_variant=source.control_variant,
            treatment_variant=source.treatment_variant,
            allocations=[
                VariantAllocation(
                    variant_key=source.control_variant,
                    role="control",
                    allocation_percentage=source.control_allocation,
                ),
                VariantAllocation(
                    variant_key=source.treatment_variant,
                    role="treatment",
                    allocation_percentage=source.treatment_allocation,
                ),
            ],
            owner=source.owner,
        ),
        metrics=MetricsDefinition(
            primary_metric_name=source.primary_metric_name,
            metric_event_name=source.metric_event_name,
            metric_definition=source.metric_definition,
            expected_measurement_behavior=(
                source.expected_measurement_behavior
            ),
        ),
        integrity_expectations=IntegrityExpectations(
            expected_variants=[
                source.control_variant,
                source.treatment_variant,
            ],
            expected_allocations={
                source.control_variant: source.control_allocation,
                source.treatment_variant: source.treatment_allocation,
            },
            identity_requirements=plan.proposed_identity_requirements,
            required_events=plan.proposed_required_events,
            required_evidence=plan.proposed_required_evidence,
            exposure_metric_relationship=(
                plan.proposed_exposure_metric_relationship
                or "Exposure and metric events must be associated "
                "with the same experiment identity."
            ),
            custom_rules=[
                {"rule": check}
                for check in plan.proposed_integrity_checks
            ],
        ),
    )

    # Enforce the same configured project/environment boundary
    # used by the existing contract API.
    try:
        enforce_contract_boundary(
            contract_payload.flagsmith_binding,
            settings,
        )
    except FlagsmithError as exc:
        if exc.status_code == 403:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=exc.message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc

    try:
        conn.execute("BEGIN")

        contract = contract_repository.create(
            contract_payload, commit=False
        )

        plan.lifecycle_state = PlanLifecycleState.CONVERTED
        plan.contract_id = contract.contract_id

        plan_repository.update(plan, commit=False)

        conn.commit()

    except sqlite3.Error as exc:
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist plan conversion.",
        ) from exc

    except ValueError as exc:
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update converted plan.",
        ) from exc

    return {
        "plan": plan,
        "contract": contract,
        "already_converted": False,
    }