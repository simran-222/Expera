"""API routes for integrity workflow lifecycle."""

from typing import Any

import sqlite3
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException

from app.core.config import Settings, get_settings
from app.db.database import get_db
from app.services.workflow.models import (
    WorkflowCreateRequest,
    ProposalDecisionRequest,
    RemediationRecordRequest,
)
from app.services.workflow.service import WorkflowService


router = APIRouter(prefix="/api/workflows", tags=["workflows"])


class ActionCandidateRequest(BaseModel):
    proposal_id: str


class ActionApprovalRequest(BaseModel):
    approver_id: str = Field(min_length=1, max_length=120)


def _service(
    db: sqlite3.Connection,
    settings: Settings,
) -> WorkflowService:
    return WorkflowService(db, settings)


@router.post("")
def create_workflow(
    request: WorkflowCreateRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        workflow = _service(db, settings).start(request.investigation_id)
        return workflow.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{workflow_id}")
def get_workflow(
    workflow_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        workflow = _service(db, settings).get(workflow_id)
        return workflow.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{workflow_id}/events")
def get_workflow_events(
    workflow_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    try:
        return _service(db, settings).events(workflow_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{workflow_id}/proposals/{proposal_id}/decision")
def decide_proposal(
    workflow_id: str,
    proposal_id: str,
    request: ProposalDecisionRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        workflow = _service(db, settings).decide(
            workflow_id,
            proposal_id,
            request.decision,
        )
        return workflow.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{workflow_id}/actions/candidate")
def create_action_candidate(
    workflow_id: str,
    request: ActionCandidateRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        action = _service(db, settings).create_action_candidate(
            workflow_id,
            request.proposal_id,
        )
        return action.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{workflow_id}/actions/{action_id}/approve")
def approve_action(
    workflow_id: str,
    action_id: str,
    request: ActionApprovalRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        action = _service(db, settings).approve_action_candidate(
            workflow_id,
            action_id,
            approver_id=request.approver_id,
        )
        return action.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{workflow_id}/remediation")
def record_remediation(
    workflow_id: str,
    request: RemediationRecordRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        workflow = _service(db, settings).record_remediation(
            workflow_id,
            request.notes,
        )
        return workflow.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{workflow_id}/reinvestigate")
def reinvestigate(
    workflow_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        workflow = _service(db, settings).reinvestigate(workflow_id)
        return workflow.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{workflow_id}/close")
def close_workflow(
    workflow_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        workflow = _service(db, settings).close(workflow_id)
        return workflow.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.post("/{workflow_id}/actions/{action_id}/simulate")
def simulate_action(
    workflow_id: str,
    action_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        action = _service(db, settings).simulate_approved_action(
            workflow_id,
            action_id,
        )
        return action.model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

class ConfigurationInspectionRequest(BaseModel):
    observed_configuration: dict


@router.post("/{workflow_id}/configuration/inspect")
def inspect_configuration(
    workflow_id: str,
    request: ConfigurationInspectionRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        result = _service(db, settings).inspect_configuration(
            workflow_id,
            request.observed_configuration,
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

class ActionVerificationRequest(BaseModel):
    observed_configuration: dict



@router.post("/{workflow_id}/configuration/inspect-live")
def inspect_live_configuration(
    workflow_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        return _service(db, settings).inspect_live_configuration(workflow_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
@router.post("/{workflow_id}/actions/{action_id}/verify")
def verify_simulated_action(
    workflow_id: str,
    action_id: str,
    request: ActionVerificationRequest,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        return _service(db, settings).verify_simulated_action(
            workflow_id,
            action_id,
            request.observed_configuration,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/{workflow_id}/report")
def final_workflow_report(
    workflow_id: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    try:
        return _service(db, settings).final_report(workflow_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


