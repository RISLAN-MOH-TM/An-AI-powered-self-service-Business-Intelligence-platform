from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.services.forecasting import build_time_series_features

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_lag_and_rolling_features_have_no_future_leakage():
    idx = pd.date_range("2025-01-01", periods=30, freq="D")
    s1 = pd.Series(np.arange(1, 31, dtype=float), index=idx)
    s2 = s1.copy()
    # Mutate future target at index 25..29 wildly
    s2.iloc[25:] = 999_999.0

    f1 = build_time_series_features(s1, "D").drop(columns=["target"])
    f2 = build_time_series_features(s2, "D").drop(columns=["target"])

    # Feature rows up to and including day 25 must be completely unchanged by future values
    pd.testing.assert_frame_equal(f1.iloc[:26], f2.iloc[:26])


def test_forecast_endpoint_returns_baseline_rf_and_shap(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "forecast@example.com", "password": "StrongPassword123!", "full_name": "Forecaster"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = client.get("/api/v1/workspaces", headers=headers).json()[0]["id"]
    csv_bytes = (SAMPLE_DIR / "retail_sales_sample.csv").read_bytes()
    ds = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("retail_sales_sample.csv", csv_bytes, "text/csv")},
    ).json()

    resp = client.post(
        f"/api/v1/datasets/{ds['id']}/forecast",
        headers=headers,
        json={
            "date_column": "order_date",
            "target_column": "revenue",
            "frequency": "D",
            "horizon": 14,
            "test_ratio": 0.2,
        },
    )
    assert resp.status_code == 201, resp.text
    run = resp.json()

    assert run["baseline_metrics_json"]["mae"] >= 0
    assert run["baseline_metrics_json"]["rmse"] >= 0
    assert run["rf_metrics_json"]["mae"] >= 0
    assert run["rf_metrics_json"]["rmse"] >= 0
    assert len(run["forecast_series_json"]["future"]) == 14
    assert len(run["forecast_series_json"]["test_evaluation"]) > 10

    shap_data = run["shap_summary_json"]
    assert shap_data["method"] == "SHAP TreeExplainer"
    assert len(shap_data["global_importance"]) > 0
    assert len(shap_data["sample_explanation"]["contributions"]) > 0
    assert "causation" in shap_data["disclaimer"].lower()

    print(
        f"Forecast Eval -> Baseline MAE={run['baseline_metrics_json']['mae']}, "
        f"RMSE={run['baseline_metrics_json']['rmse']} | "
        f"RF MAE={run['rf_metrics_json']['mae']}, RMSE={run['rf_metrics_json']['rmse']} | "
        f"Verdict: {run['rf_metrics_json']['comparison']}"
    )

    fetched = client.get(f"/api/v1/datasets/{ds['id']}/forecast/{run['id']}", headers=headers)
    assert fetched.status_code == 200


def test_forecast_row_count_and_formatted_currency_values():
    from app.services.forecasting import ROW_COUNT_TARGET, run_retail_forecast

    dates = pd.date_range("2025-01-01", periods=35, freq="D").strftime("%Y-%m-%d")
    df = pd.DataFrame(
        {
            "created_at": dates,
            "ticket_id": [f"T-{i}" for i in range(35)],
            "cost": [f"${100 + i * 2:,}.50" for i in range(35)],
        }
    )
    # 1. Forecasting record count works even with no numeric target column
    rc = run_retail_forecast(df, "created_at", ROW_COUNT_TARGET, frequency="D", horizon=7)
    assert len(rc["forecast_series_json"]["future"]) == 7
    assert rc["rf_metrics_json"]["mae"] >= 0

    # 2. Formatted currency strings ('$100.50') parse cleanly
    curr = run_retail_forecast(df, "created_at", "cost", frequency="D", horizon=7)
    assert len(curr["forecast_series_json"]["future"]) == 7
    assert curr["rf_metrics_json"]["data_quality_notes"]["invalid_targets_dropped"] == 0


def test_forecast_ai_summary_and_doubt_chat(client: TestClient):
    import json
    from app.api.v1.forecasting import _get_forecast_llm_override
    from app.services.llm.base import LLMGenerationResult, LLMProvider

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "forecast_ai@example.com", "password": "StrongPassword123!", "full_name": "AI User"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = client.get("/api/v1/workspaces", headers=headers).json()[0]["id"]
    csv_bytes = (SAMPLE_DIR / "retail_sales_sample.csv").read_bytes()
    ds = client.post(
        f"/api/v1/workspaces/{ws_id}/datasets/upload",
        headers=headers,
        files={"file": ("retail_sales_sample.csv", csv_bytes, "text/csv")},
    ).json()

    run = client.post(
        f"/api/v1/datasets/{ds['id']}/forecast",
        headers=headers,
        json={"date_column": "order_date", "target_column": "revenue", "frequency": "D", "horizon": 7},
    ).json()

    class MockForecastLLM(LLMProvider):
        provider_name = "mock"

        def generate(self, prompt: str, model: str | None = None) -> LLMGenerationResult:
            if "recommended_actions" in prompt:
                payload = {
                    "headline": "Revenue is expected to stay steady next week.",
                    "summary": "Random Forest outperformed the naïve baseline.",
                    "recommended_actions": ["Stock top products before the weekend peak."],
                    "confidence_note": "SHAP shows model contribution, not causation.",
                }
            else:
                payload = {
                    "answer": "Yes, Random Forest had lower RMSE than the baseline on the test period.",
                    "suggested_followups": ["Which day is the peak?"],
                }
            return LLMGenerationResult(raw_text=json.dumps(payload), provider="mock", model="mock-v1")

    client.app.dependency_overrides[_get_forecast_llm_override] = lambda: MockForecastLLM()
    try:
        s_resp = client.post(
            f"/api/v1/datasets/{ds['id']}/forecast/{run['id']}/ai-summary",
            headers=headers,
            json={},
        )
        assert s_resp.status_code == 200, s_resp.text
        assert s_resp.json()["source"] == "llm"
        assert len(s_resp.json()["recommended_actions"]) >= 1

        a_resp = client.post(
            f"/api/v1/datasets/{ds['id']}/forecast/{run['id']}/ask",
            headers=headers,
            json={"question": "Can I trust this forecast accuracy?", "history": []},
        )
        assert a_resp.status_code == 200, a_resp.text
        assert a_resp.json()["source"] == "llm"
        assert "rmse" in a_resp.json()["answer"].lower()
    finally:
        client.app.dependency_overrides.pop(_get_forecast_llm_override, None)


def test_forecast_detects_missing_periods_and_monthly_future_dates():
    from app.services.forecasting import run_retail_forecast

    # Create 14 monthly points but drop 2 interior months (2024-05, 2024-08)
    months = pd.date_range("2024-01-31", periods=14, freq="ME")
    kept_months = [m for m in months if m.strftime("%Y-%m") not in {"2024-05", "2024-08"}]
    df = pd.DataFrame(
        {
            "order_date": [m.strftime("%Y-%m-%d") for m in kept_months],
            "revenue": [1000.0 + i * 50.0 for i in range(len(kept_months))],
        }
    )
    res = run_retail_forecast(df, "order_date", "revenue", frequency="M", horizon=3)
    notes = res["rf_metrics_json"]["data_quality_notes"]
    assert notes["missing_periods_filled_zero"] == 2
    assert "wape" in res["rf_metrics_json"]
    assert "wape" in res["baseline_metrics_json"]
    assert len(res["rf_metrics_json"]["assumptions"]) >= 4

    # Future monthly dates must start at the month AFTER the last historical month (2025-02-28)
    future_dates = [p["date"] for p in res["forecast_series_json"]["future"]]
    assert future_dates == ["2025-03-31", "2025-04-30", "2025-05-31"]
