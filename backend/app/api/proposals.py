"""API routes for EXPERA corrective proposals."""

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.db.database import get_db
from app.services.investigation.models import InvestigationReport
from app.services.investigation.repository import InvestigationRepository
from app.services.proposals.engine import generate_proposals
from app.services.proposals.models import ProposalStatus
from app.services.proposals.repository import ProposalRepository


router = APIRouter()


class ProposalStatusUpdate(BaseModel):
    """Request to transition a proposal to another lifecycle status."""

    status: ProposalStatus


@router.post(
    "/from-investigation/{investigation_id}",
    status_code=status.HTTP_201_CREATED,
)
def create_proposals_from_investigation(
    investigation_id: str,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Generate and persist advisory proposals from a saved investigation."""

    investigation_repository = InvestigationRepository(conn)
    proposal_repository = ProposalRepository(conn)

    try:
        stored_report = investigation_repository.get_by_id(
            investigation_id
        )
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve investigation report.",
        ) from exc

    if stored_report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Investigation report not found.",
        )

    try:
        report = InvestigationReport.model_validate(stored_report)
        generated = generate_proposals(report)
        persisted = proposal_repository.save_many(generated.proposals)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist corrective proposals.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Investigation report could not be processed.",
        ) from exc

    return generated.model_copy(update={"proposals": persisted})


@router.get("/investigation/{investigation_id}")
def list_investigation_proposals(
    investigation_id: str,
    conn: sqlite3.Connection = Depends(get_db),
):
    """List persisted proposals belonging to an investigation."""

    repository = ProposalRepository(conn)

    try:
        proposals = repository.list_by_investigation(investigation_id)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve investigation proposals.",
        ) from exc

    return proposals


@router.get("/{proposal_id}")
def get_proposal(
    proposal_id: str,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Retrieve an individual corrective proposal."""

    repository = ProposalRepository(conn)

    try:
        proposal = repository.get_by_id(proposal_id)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve corrective proposal.",
        ) from exc

    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Corrective proposal not found.",
        )

    return proposal


@router.patch("/{proposal_id}/status")
def update_proposal_status(
    proposal_id: str,
    data: ProposalStatusUpdate,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Transition a proposal through its controlled lifecycle."""

    repository = ProposalRepository(conn)

    try:
        proposal = repository.update_status(
            proposal_id,
            data.status,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update corrective proposal.",
        ) from exc

    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Corrective proposal not found.",
        )

    return proposal
