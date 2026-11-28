"""FastAPI routes for Experiment Integrity Contracts."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.db.database import get_db
from app.api.flagsmith import _build_edge_client, _build_management_client
from app.services.flagsmith.management_client import FlagsmithManagementClient
from app.services.investigation.engine import InvestigationEngine
from app.services.investigation.repository import InvestigationRepository
from app.services.investigation.models import InvestigationReport
from app.services.contracts.demo import (
    DEMO_FEATURE_NAME,
    build_checkout_redesign_demo_contract,
)
from app.services.contracts.models import (
    ContractCreate,
    ContractRecord,
    ContractUpdate,
    ContractValidationResult,
    ContractWithLatestValidation,
)
from app.services.contracts.repository import ContractRepository
from app.services.contracts.validator import (
    enforce_contract_boundary,
    validate_contract,
)
from app.services.flagsmith.exceptions import (
    FlagsmithBoundaryError,
    FlagsmithConfigError,
    FlagsmithError,
)

router = APIRouter(tags=["contracts"])


def _raise_for_boundary_error(exc: FlagsmithError) -> None:
    if isinstance(exc, FlagsmithConfigError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message
        ) from exc
    if isinstance(exc, FlagsmithBoundaryError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=exc.message
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message
    ) from exc


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ContractRecord)
def create_contract(
    payload: ContractCreate,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ContractRecord:
    """Create and persist a new Experiment Integrity Contract."""
    try:
        enforce_contract_boundary(payload.flagsmith_binding, settings)
    except FlagsmithError as exc:
        _raise_for_boundary_error(exc)
    repo = ContractRepository(db)
    return repo.create(payload)


@router.get("", response_model=list[ContractWithLatestValidation])
def list_contracts(
    db: sqlite3.Connection = Depends(get_db),
) -> list[ContractWithLatestValidation]:
    """List all persisted Experiment Integrity Contracts with latest validation state."""
    repo = ContractRepository(db)
    contracts = repo.list_all()
    return [
        ContractWithLatestValidation(
            contract=c,
            latest_validation=repo.get_latest_validation(c.contract_id),
        )
        for c in contracts
    ]


@router.post(
    "/demo/checkout-redesign",
    response_model=ContractWithLatestValidation,
)
def ensure_checkout_redesign_demo_contract(
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ContractWithLatestValidation:
    """Create (or return existing) reproducible Checkout Redesign demo contract."""
    try:
        demo_payload = build_checkout_redesign_demo_contract(settings)
    except FlagsmithError as exc:
        _raise_for_boundary_error(exc)

    repo = ContractRepository(db)
    existing = repo.find_by_feature(
        demo_payload.flagsmith_binding.project_id,
        demo_payload.flagsmith_binding.environment_id,
        DEMO_FEATURE_NAME,
    )
    contract = existing if existing is not None else repo.create(demo_payload)
    latest = repo.get_latest_validation(contract.contract_id)
    return ContractWithLatestValidation(contract=contract, latest_validation=latest)


@router.get("/{contract_id}", response_model=ContractWithLatestValidation)
def get_contract(
    contract_id: str,
    db: sqlite3.Connection = Depends(get_db),
) -> ContractWithLatestValidation:
    """Retrieve a single contract by ID along with its latest validation result."""
    repo = ContractRepository(db)
    contract = repo.get_by_id(contract_id)
    if contract is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Contract not found."
        )
    return ContractWithLatestValidation(
        contract=contract,
        latest_validation=repo.get_latest_validation(contract_id),
    )


@router.post("/{contract_id}/investigate", response_model=InvestigationReport)
def investigate_contract(
    contract_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> InvestigationReport:
    """Run and persist an evidence-backed investigation."""
    repo = ContractRepository(db)
    contract = repo.get_by_id(contract_id)

    if contract is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contract not found.",
        )

    try:
        enforce_contract_boundary(contract.flagsmith_binding, settings)

        management_client = (
            _build_management_client(settings)
            if settings.has_management_credentials
            else None
        )
        edge_client = (
            _build_edge_client(settings)
            if settings.has_edge_credentials
            else None
        )

        engine = InvestigationEngine()

        if management_client and edge_client:
            with management_client, edge_client:
                report = engine.investigate(
                    contract,
                    management_client=management_client,
                    edge_client=edge_client,
                )
        elif management_client:
            with management_client:
                report = engine.investigate(
                    contract,
                    management_client=management_client,
                )
        elif edge_client:
            with edge_client:
                report = engine.investigate(
                    contract,
                    edge_client=edge_client,
                )
        else:
            report = engine.investigate(contract)

    except FlagsmithError as exc:
        _raise_for_boundary_error(exc)

    InvestigationRepository(db).save(report)
    return report


@router.get(
    "/{contract_id}/investigations",
)
def list_investigations(
    contract_id: str,
    db: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    """Retrieve investigation history for a contract."""
    contract_repo = ContractRepository(db)

    if contract_repo.get_by_id(contract_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contract not found.",
        )

    return InvestigationRepository(db).list_by_contract(contract_id)


@router.get(
    "/{contract_id}/investigations/{investigation_id}",
)
def get_investigation(
    contract_id: str,
    investigation_id: str,
    db: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve a specific investigation belonging to a contract."""
    contract_repo = ContractRepository(db)

    if contract_repo.get_by_id(contract_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contract not found.",
        )

    report = InvestigationRepository(db).get_by_id(investigation_id)

    if report is None or report.get("contract_id") != contract_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investigation not found.",
        )

    return report