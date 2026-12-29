import math
import re
import warnings
from typing import Any

import numpy as np
import pandas as pd
from fastapi import HTTPException, status
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from app.services.explainability import compute_shap_explanation

_FREQ_MAP = {"D": "D", "W": "W-SUN", "M": "ME"}
_MIN_PERIODS = {"D": 14, "W": 10, "M": 10}
ROW_COUNT_TARGET = "__row_count__"
COMPUTED_REVENUE_TARGET = "__computed_revenue__"


def _parse_dates_flexible(series: pd.Series) -> pd.Series:
    """Parse ISO, mixed text dates, and Excel serial date numbers safely."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(series, errors="coerce")

    # Try standard mixed parsing first
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(series, errors="coerce", format="mixed")

    # If very few parsed, check for Excel serial date numbers (roughly years 1995-2040)
    if float(parsed.notna().mean()) < 0.3:
        nums = pd.to_numeric(series, errors="coerce")
        serial_mask = nums.between(34700, 52000)
        if float(serial_mask.mean()) >= 0.5:
            parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
            parsed.loc[serial_mask] = pd.to_datetime(
                nums.loc[serial_mask], unit="D", origin="1899-12-30", errors="coerce"
            )
    return parsed


def _parse_numeric_flexible(series: pd.Series) -> pd.Series:
    """Parse numeric values even when formatted with currency symbols, commas, or %."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    cleaned = (
        series.astype(str)
        .str.strip()
        .apply(lambda v: re.sub(r"[£$€,%\s]|^(?i:rs\.?|lkr|usd|eur|gbp)\s*", "", v))
    )
    return pd.to_numeric(cleaned, errors="coerce")


def build_time_series_features(
    series: pd.Series,
    frequency: str,
) -> pd.DataFrame:
    """Build strictly past-only lag, rolling, and calendar features (zero future data leakage)."""
    frame = pd.DataFrame({"target": series.astype(float)})
    frame["lag_1"] = frame["target"].shift(1)
    frame["lag_2"] = frame["target"].shift(2)
    frame["lag_3"] = frame["target"].shift(3)

    if frequency == "D" and len(frame) >= 21:
        frame["lag_7"] = frame["target"].shift(7)
    elif frequency == "W" and len(frame) >= 16:
        frame["lag_4"] = frame["target"].shift(4)
    elif frequency == "M" and len(frame) >= 24:
        frame["lag_12"] = frame["target"].shift(12)

    # All rolling statistics operate strictly on shifted(1) past observations
    past = frame["target"].shift(1)
    frame["rolling_mean_3"] = past.rolling(window=3).mean()
    frame["rolling_std_3"] = past.rolling(window=3).std().fillna(0.0)
    if frequency == "D" and len(frame) >= 21:
        frame["rolling_mean_7"] = past.rolling(window=7).mean()

    idx = pd.DatetimeIndex(frame.index)
    if frequency == "D":
        frame["day_of_week"] = idx.dayofweek
        frame["is_weekend"] = (idx.dayofweek >= 5).astype(int)
    frame["month"] = idx.month
    frame["quarter"] = idx.quarter
    frame["trend_index"] = np.arange(len(frame), dtype=float)
    return frame


def _future_feature_row(
    history: list[float],
    next_date: pd.Timestamp,
    trend_idx: int,
    feature_cols: list[str],
    frequency: str,
) -> dict[str, float]:
    row: dict[str, float] = {}
    for col in feature_cols:
        if col.startswith("lag_"):
            k = int(col.split("_")[1])
            row[col] = history[-k] if len(history) >= k else history[0]
        elif col == "rolling_mean_3":
            window = history[-3:] if len(history) >= 3 else history
            row[col] = float(np.mean(window))
        elif col == "rolling_std_3":
            window = history[-3:] if len(history) >= 3 else history
            row[col] = float(np.std(window, ddof=1)) if len(window) >= 2 else 0.0
        elif col == "rolling_mean_7":
            window = history[-7:] if len(history) >= 7 else history
            row[col] = float(np.mean(window))
        elif col == "day_of_week":
            row[col] = float(next_date.dayofweek)
        elif col == "is_weekend":
            row[col] = 1.0 if next_date.dayofweek >= 5 else 0.0
        elif col == "month":
            row[col] = float(next_date.month)
        elif col == "quarter":
            row[col] = float(next_date.quarter)
        elif col == "trend_index":
            row[col] = float(trend_idx)
        else:
            row[col] = 0.0
    return row


def run_retail_forecast(
    df: pd.DataFrame,
    date_column: str,
    target_column: str,
    frequency: str = "D",
    horizon: int = 14,
    test_ratio: float = 0.2,
    quantity_column: str | None = None,
    unit_price_column: str | None = None,
    exclude_negative: bool = True,
) -> dict[str, Any]:
    """Prepare time series, compare Naïve Persistence baseline vs Random Forest chronologically, compute SHAP."""
    if date_column not in df.columns:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Date column '{date_column}' not found.")

    use_row_count = target_column == ROW_COUNT_TARGET
    use_computed_revenue = target_column == COMPUTED_REVENUE_TARGET

    if use_computed_revenue:
        if not quantity_column or quantity_column not in df.columns:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Computed revenue requires a valid quantity_column.",
            )
        if not unit_price_column or unit_price_column not in df.columns:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Computed revenue requires a valid unit_price_column.",
            )
        work = df[[date_column, quantity_column, unit_price_column]].copy()
        work["_dt"] = _parse_dates_flexible(work[date_column])
        qty = _parse_numeric_flexible(work[quantity_column])
        price = _parse_numeric_flexible(work[unit_price_column])
        work["_y"] = qty * price
        invalid_targets = int(work["_y"].isna().sum())
        negative_rows_excluded = 0
        if exclude_negative:
            neg_mask = qty.notna() & price.notna() & ((qty < 0) | (price < 0))
            negative_rows_excluded = int(neg_mask.sum())
            work = work.loc[~neg_mask]
    elif use_row_count:
        work = df[[date_column]].copy()
        work["_dt"] = _parse_dates_flexible(work[date_column])
        work["_y"] = 1.0
        invalid_targets = 0
        negative_rows_excluded = 0
    else:
        if target_column not in df.columns:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Target column '{target_column}' not found.")
        work = df[[date_column, target_column]].copy()
        work["_dt"] = _parse_dates_flexible(work[date_column])
        work["_y"] = _parse_numeric_flexible(work[target_column])
        invalid_targets = int(work["_y"].isna().sum())
        negative_rows_excluded = 0
        if exclude_negative:
            neg_mask = work["_y"].notna() & (work["_y"] < 0)
            negative_rows_excluded = int(neg_mask.sum())
            work = work.loc[~neg_mask]

    invalid_dates = int(work["_dt"].isna().sum())
    work = work.dropna(subset=["_dt", "_y"]).sort_values("_dt")

    if work.empty:
        if invalid_dates == len(df):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Column '{date_column}' does not contain valid dates. Choose a date/timestamp column.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Column '{target_column}' does not contain valid numeric values. "
                "Pick a numeric column or choose 'Record count (rows per period)' to forecast volume."
            ),
        )

    pandas_freq = _FREQ_MAP.get(frequency, "D")
    resampler = work.set_index("_dt")["_y"].resample(pandas_freq)
    period_counts = resampler.count()
    aggregated = resampler.sum()
    full_range = pd.date_range(aggregated.index.min(), aggregated.index.max(), freq=pandas_freq)
    # Count truly empty bins BEFORE zero-filling (sum() produces 0.0, not NaN, for empty periods)
    missing_periods = int((period_counts.reindex(full_range, fill_value=0) == 0).sum())
    series = aggregated.reindex(full_range, fill_value=0.0).sort_index()

    min_req = _MIN_PERIODS.get(frequency, 30)
    if len(series) < min_req:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient historical periods for {frequency} forecasting "
                f"(found {len(series)}, need at least {min_req})."
            ),
        )

    feature_frame = build_time_series_features(series, frequency).dropna().copy()
    feature_cols = [c for c in feature_frame.columns if c != "target"]
    X = feature_frame[feature_cols]
    y = feature_frame["target"]

    # Strict chronological split — NEVER shuffle time-series data
    split_idx = max(5, min(len(feature_frame) - 3, int(math.floor(len(feature_frame) * (1 - test_ratio)))))
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    # Baseline: Naïve persistence (previous period's observed value = lag_1)
    baseline_preds = X_test["lag_1"].to_numpy(dtype=float)
    y_test_arr = y_test.to_numpy(dtype=float)

    baseline_mae = float(mean_absolute_error(y_test_arr, baseline_preds))
    baseline_rmse = float(root_mean_squared_error(y_test_arr, baseline_preds))
    abs_actual_sum = float(np.sum(np.abs(y_test_arr)))
    has_zero_actuals = bool(np.any(y_test_arr == 0))

    baseline_wape = round(float(np.sum(np.abs(y_test_arr - baseline_preds)) / abs_actual_sum * 100), 2) if abs_actual_sum > 0 else None
    baseline_mape = round(float(np.mean(np.abs((y_test_arr - baseline_preds) / y_test_arr)) * 100), 2) if not has_zero_actuals else None

    # Main model: Random Forest Regressor
    rf = RandomForestRegressor(
        n_estimators=200,
        random_state=42,
        n_jobs=1,
    )
    rf.fit(X_train, y_train)
    rf_preds = rf.predict(X_test)
    rf_mae = float(mean_absolute_error(y_test_arr, rf_preds))
    rf_rmse = float(root_mean_squared_error(y_test_arr, rf_preds))
    rf_wape = round(float(np.sum(np.abs(y_test_arr - rf_preds)) / abs_actual_sum * 100), 2) if abs_actual_sum > 0 else None
    rf_mape = round(float(np.mean(np.abs((y_test_arr - rf_preds) / y_test_arr)) * 100), 2) if not has_zero_actuals else None

    if rf_rmse < baseline_rmse:
        improvement_pct = round(((baseline_rmse - rf_rmse) / max(baseline_rmse, 1e-9)) * 100, 1)
        comparison = f"Random Forest outperformed the naïve persistence baseline by {improvement_pct}% on RMSE."
    else:
        comparison = (
            "The naïve persistence baseline matched or outperformed Random Forest on RMSE "
            "for this dataset/split. Consider collecting more history or tuning features."
        )

    # SHAP explainability on holdout test set
    test_periods = [d.date().isoformat() for d in X_test.index]
    shap_summary = compute_shap_explanation(rf, X_test, y_actual=y_test_arr, periods=test_periods)

    # Iterative future forecast (refit on full valid history for final forward projection)
    rf_full = RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=1)
    rf_full.fit(X, y)

    history = [float(v) for v in series.values]
    last_date = pd.Timestamp(series.index[-1])
    next_trend = len(series)
    future_points: list[dict[str, Any]] = []

    for step in range(1, horizon + 1):
        if frequency == "M":
            next_date = last_date + pd.offsets.MonthEnd(step)
        elif frequency == "W":
            next_date = last_date + pd.DateOffset(weeks=step)
        else:
            next_date = last_date + pd.DateOffset(days=step)
        feat_row = _future_feature_row(history, next_date, next_trend, feature_cols, frequency)
        pred_val = float(rf_full.predict(pd.DataFrame([feat_row])[feature_cols])[0])
        pred_val = max(0.0, pred_val)
        history.append(pred_val)
        next_trend += 1
        future_points.append(
            {
                "date": next_date.date().isoformat(),
                "predicted": round(pred_val, 2),
            }
        )

    assumptions = [
        f"Chronological train/test split ({int(len(y_train))} train, {int(len(y_test))} test periods) with no random shuffling.",
        "All lag and rolling-window features use strictly past observations to prevent data leakage.",
        "Negative values excluded before aggregation (possible returns/refunds)." if exclude_negative else "Negative values retained (net sales including returns/refunds).",
        f"Detected {missing_periods} missing historical period(s) filled with 0 before modelling.",
        "MAPE is omitted when test actuals contain zero values; WAPE is reported as a zero-safe alternative." if has_zero_actuals else "Both WAPE and MAPE are computed on non-zero test actuals.",
        "Forecasts are statistical estimates based on historical patterns, not guaranteed outcomes.",
    ]

    return {
        "baseline_metrics_json": {
            "model": "Naïve Persistence (lag_1)",
            "mae": round(baseline_mae, 4),
            "rmse": round(baseline_rmse, 4),
            "wape": baseline_wape,
            "mape": baseline_mape,
            "test_periods": int(len(y_test)),
        },
        "rf_metrics_json": {
            "model": "RandomForestRegressor",
            "n_estimators": 200,
            "mae": round(rf_mae, 4),
            "rmse": round(rf_rmse, 4),
            "wape": rf_wape,
            "mape": rf_mape,
            "train_periods": int(len(y_train)),
            "test_periods": int(len(y_test)),
            "comparison": comparison,
            "assumptions": assumptions,
            "data_quality_notes": {
                "invalid_dates_dropped": invalid_dates,
                "invalid_targets_dropped": invalid_targets,
                "negative_returns_excluded": negative_rows_excluded,
                "missing_periods_filled_zero": missing_periods,
            },
            "feature_columns": feature_cols,
        },
        "forecast_series_json": {
            "history": [
                {"date": d.date().isoformat(), "actual": round(float(v), 2)}
                for d, v in series.items()
            ],
            "test_evaluation": [
                {
                    "date": p,
                    "actual": round(float(a), 2),
                    "baseline": round(float(b), 2),
                    "random_forest": round(float(r), 2),
                }
                for p, a, b, r in zip(test_periods, y_test_arr, baseline_preds, rf_preds)
            ],
            "future": future_points,
        },
        "shap_summary_json": shap_summary,
    }
