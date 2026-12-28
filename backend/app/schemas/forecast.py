from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ForecastRequest(BaseModel):
    date_column: str = Field(min_length=1, max_length=200)
    target_column: str = Field(min_length=1, max_length=200)
    quantity_column: str | None = Field(default=None, max_length=200)
    unit_price_column: str | None = Field(default=None, max_length=200)
    exclude_negative: bool = True
    frequency: Literal["D", "W", "M"] = "D"
    horizon: int = Field(default=14, ge=1, le=90)
    test_ratio: float = Field(default=0.2, ge=0.1, le=0.4)


class ForecastRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    date_column: str
    target_column: str
    frequency: str
    horizon: int
    baseline_metrics_json: dict[str, Any]
    rf_metrics_json: dict[str, Any]
    forecast_series_json: dict[str, Any]
    shap_summary_json: dict[str, Any]
    created_at: datetime


class ForecastChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ForecastAiSummaryRequest(BaseModel):
    provider: str | None = None
    model: str | None = None


class ForecastAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[ForecastChatMessage] = Field(default_factory=list)
    provider: str | None = None
    model: str | None = None
