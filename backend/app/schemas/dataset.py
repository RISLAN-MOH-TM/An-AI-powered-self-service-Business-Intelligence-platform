from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DatasetVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    version_number: int
    row_count: int
    column_count: int
    summary: str
    created_at: datetime


class DatasetColumnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    column_name: str
    inferred_type: str
    confirmed_type: str | None
    semantic_role: str
    description: str
    profile_json: dict[str, Any]
    is_confirmed: bool


class DatasetSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workspace_id: str
    name: str
    original_filename: str
    original_sha256: str
    active_version_id: str | None
    file_type: str
    sheet_name: str | None
    row_count: int
    column_count: int
    status: str
    created_at: datetime


class DatasetDetailOut(DatasetSummaryOut):
    columns: list[DatasetColumnOut] = Field(default_factory=list)
    versions: list[DatasetVersionOut] = Field(default_factory=list)


class DatasetPreviewOut(BaseModel):
    dataset_id: str
    version_id: str | None
    columns: list[str]
    rows: list[dict[str, Any]]
    total_rows: int
    offset: int
    limit: int


class ColumnConfirmationItem(BaseModel):
    column_name: str
    confirmed_type: str = Field(min_length=1, max_length=64)
    semantic_role: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=500)


class SchemaConfirmRequest(BaseModel):
    columns: list[ColumnConfirmationItem] = Field(min_length=1)
