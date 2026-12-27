from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    business_context: str = Field(default="", max_length=1000)
    provider: str | None = None
    model: str | None = None


class SqlValidateRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=5000)


class SqlValidateResponse(BaseModel):
    valid: bool
    safe_sql: str | None
    reason: str
    code: str


class QueryResultOut(BaseModel):
    query_id: str
    question: str
    generated_sql: str | None
    validated_sql: str | None
    explanation: str
    clarification_needed: str | None = None
    provider: str
    model: str
    validation_status: str
    execution_status: str
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    latency_ms: int | None = None
    chart: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None


class QueryHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    question: str
    generated_sql: str | None
    validated_sql: str | None
    explanation: str
    provider: str
    model: str
    validation_status: str
    execution_status: str
    row_count: int | None
    latency_ms: int | None
    error_message: str | None
    created_at: datetime


class DatasetKpisOut(BaseModel):
    dataset_id: str
    row_count: int
    column_count: int
    kpis: list[dict[str, Any]]
