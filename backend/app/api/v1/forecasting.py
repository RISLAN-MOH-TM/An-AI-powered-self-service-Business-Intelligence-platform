from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.datasets import get_active_version, get_owned_dataset
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.forecast import ForecastRun
from app.models.user import User
from app.schemas.forecast import (
    ForecastAiSummaryRequest,
    ForecastAskRequest,
    ForecastRequest,
    ForecastRunOut,
)
from app.services.audit import record_audit_event
from app.services.data_loader import load_version_snapshot
from app.services.forecast_ai import (
    answer_forecast_question,
    generate_forecast_ai_summary,
)
from app.services.forecasting import run_retail_forecast
from app.services.llm import LLMProvider

router = APIRouter(tags=["forecasting"])


def _get_forecast_llm_override() -> LLMProvider | None:
    """Dependency hook for injecting a deterministic mock LLMProvider in tests."""
    return None


@router.post("/datasets/{dataset_id}/forecast", response_model=ForecastRunOut, status_code=status.HTTP_201_CREATED)
def create_forecast(
    dataset_id: str,
    payload: ForecastRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    version = get_active_version(dataset, db)
    df = load_version_snapshot(version.snapshot_path)

    result = run_retail_forecast(
        df=df,
        date_column=payload.date_column,
        target_column=payload.target_column,
        frequency=payload.frequency,
        horizon=payload.horizon,
        test_ratio=payload.test_ratio,
        quantity_column=payload.quantity_column,
        unit_price_column=payload.unit_price_column,
        exclude_negative=payload.exclude_negative,
    )

    run = ForecastRun(
        dataset_id=dataset.id,
        date_column=payload.date_column,
        target_column=payload.target_column,
        frequency=payload.frequency,
        horizon=payload.horizon,
        baseline_metrics_json=result["baseline_metrics_json"],
        rf_metrics_json=result["rf_metrics_json"],
        forecast_series_json=result["forecast_series_json"],
        shap_summary_json=result["shap_summary_json"],
    )
    db.add(run)
    db.flush()
    record_audit_event(
        db,
        event_type="forecast.run",
        user_id=current_user.id,
        resource_type="dataset",
        resource_id=dataset.id,
        details={
            "run_id": run.id,
            "frequency": payload.frequency,
            "horizon": payload.horizon,
            "baseline_rmse": result["baseline_metrics_json"]["rmse"],
            "rf_rmse": result["rf_metrics_json"]["rmse"],
        },
    )
    db.commit()
    db.refresh(run)
    return ForecastRunOut.model_validate(run)


@router.get("/datasets/{dataset_id}/forecasts", response_model=list[ForecastRunOut])
def list_forecasts(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    rows = db.scalars(
        select(ForecastRun)
        .where(ForecastRun.dataset_id == dataset.id)
        .order_by(ForecastRun.created_at.desc())
        .limit(20)
    ).all()
    return [ForecastRunOut.model_validate(r) for r in rows]


@router.get("/datasets/{dataset_id}/forecast/{run_id}", response_model=ForecastRunOut)
def get_forecast_run(
    dataset_id: str,
    run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(dataset_id, current_user, db)
    run = db.get(ForecastRun, run_id)
    if run is None or run.dataset_id != dataset.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Forecast run not found.")
    return ForecastRunOut.model_validate(run)


def _run_to_dict(run: ForecastRun) -> dict:
    return {
        "id": run.id,
        "date_column": run.date_column,
        "target_column": run.target_column,
        "frequency": run.frequency,
        "horizon": run.horizon,
        "baseline_metrics_json": run.baseline_metrics_json,
        "rf_metrics_json": run.rf_metrics_json,
        "forecast_series_json": run.forecast_series_json,
        "shap_summary_json": run.shap_summary_json,
    }


@router.post("/datasets/{dataset_id}/forecast/{run_id}/ai-summary")
def forecast_ai_summary(
    dataset_id: str,
    run_id: str,
    payload: ForecastAiSummaryRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_override: LLMProvider | None = Depends(_get_forecast_llm_override),
):
    """Generate a plain-English AI summary and recommended action plan for a saved forecast run."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    run = db.get(ForecastRun, run_id)
    if run is None or run.dataset_id != dataset.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Forecast run not found.")
    req = payload or ForecastAiSummaryRequest()
    return generate_forecast_ai_summary(
        run_data=_run_to_dict(run),
        dataset_name=dataset.name,
        provider_name=req.provider,
        model_name=req.model,
        provider_instance=llm_override,
    )


@router.post("/datasets/{dataset_id}/forecast/{run_id}/ask")
def ask_about_forecast(
    dataset_id: str,
    run_id: str,
    payload: ForecastAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_override: LLMProvider | None = Depends(_get_forecast_llm_override),
):
    """Interactive AI doubt-clearing chat grounded strictly in a saved forecast run's metrics and SHAP."""
    dataset = get_owned_dataset(dataset_id, current_user, db)
    run = db.get(ForecastRun, run_id)
    if run is None or run.dataset_id != dataset.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Forecast run not found.")
    return answer_forecast_question(
        run_data=_run_to_dict(run),
        dataset_name=dataset.name,
        question=payload.question,
        chat_history=[m.model_dump() for m in payload.history],
        provider_name=payload.provider,
        model_name=payload.model,
        provider_instance=llm_override,
    )
