"""Structured results for deterministic custom-rule evaluation."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class CustomRuleStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    REVIEW = "review"
    UNVERIFIED = "unverified"


class CustomRuleResult(BaseModel):
    """Result of evaluating one explicit custom rule."""

    rule_id: str
    rule_type: str
    status: CustomRuleStatus
    explanation: str
    expected: Any = None
    observed: Any = None
    evidence_description: str
    recommendation: str | None = None


class CustomRuleEvaluation(BaseModel):
    """Collection of results from custom-rule evaluation."""

    results: list[CustomRuleResult] = Field(default_factory=list)
