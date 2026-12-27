from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class QualityIssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    version_id: str | None
    column_name: str | None
    issue_type: str
    severity: str
    affected_count: int
    details_json: dict[str, Any]
    suggestion_json: dict[str, Any]
    status: str
    created_at: datetime


class QualityReportOut(BaseModel):
    dataset_id: str
    version_id: str
    row_count: int
    column_count: int
    quality_score: float
    score_formula: str
    score_breakdown: dict[str, float]
    validation_engine: str
    expectation_results: list[dict[str, Any]]
    issues: list[QualityIssueOut]


class CleaningRequest(BaseModel):
    action_type: str = Field(min_length=1, max_length=64)
    column_name: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class CleaningPreviewOut(BaseModel):
    action_type: str
    column_name: str | None
    affected_count: int
    rows_before: int
    rows_after: int
    reversible: bool = True
    summary: str
    sample_changes: list[dict[str, Any]]


class CleaningActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    from_version_id: str
    to_version_id: str
    action_type: str
    action_details_json: dict[str, Any]
    approved_by: str
    is_reverted: bool
    created_at: datetime


class CleaningApplyOut(BaseModel):
    action: CleaningActionOut
    new_version_id: str
    new_version_number: int
    row_count: int
    summary: str
