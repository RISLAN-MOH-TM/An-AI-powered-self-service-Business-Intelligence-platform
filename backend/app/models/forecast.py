import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ForecastRun(Base):
    __tablename__ = "forecast_runs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    dataset_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    date_column: Mapped[str] = mapped_column(String(200), nullable=False)
    target_column: Mapped[str] = mapped_column(String(200), nullable=False)
    frequency: Mapped[str] = mapped_column(String(24), nullable=False, default="D")
    horizon: Mapped[int] = mapped_column(Integer, nullable=False, default=14)
    baseline_metrics_json: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict
    )
    rf_metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    forecast_series_json: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict
    )
    shap_summary_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    dataset = relationship("Dataset", back_populates="forecast_runs")
