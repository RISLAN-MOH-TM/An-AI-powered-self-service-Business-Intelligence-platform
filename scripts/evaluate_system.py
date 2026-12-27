"""Reproducible evaluation runner for dissertation evidence.

Runs:
1. Data-quality Precision / Recall / F1 against data/sample/quality_test_ground_truth.json
2. SQL security penetration checks against SQLGlot validator
3. Forecasting benchmark (Naïve Persistence vs Random Forest + SHAP) on retail_sales_sample.csv
"""

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.data_quality import assess_dataframe_quality  # noqa: E402
from app.services.forecasting import run_retail_forecast  # noqa: E402
from app.services.sql_security import validate_read_only_sql  # noqa: E402

SAMPLE = ROOT / "data" / "sample"


def eval_data_quality() -> dict:
    df = pd.read_csv(SAMPLE / "quality_test_messy.csv")
    column_meta = {
        "order_id": {"expected_type": "text", "semantic_role": "identifier"},
        "order_date": {"expected_type": "date", "semantic_role": "date"},
        "category": {"expected_type": "categorical", "semantic_role": "category"},
        "region": {"expected_type": "categorical", "semantic_role": "region"},
        "quantity": {"expected_type": "integer", "semantic_role": "quantity"},
        "revenue": {"expected_type": "float", "semantic_role": "revenue"},
    }
    report = assess_dataframe_quality(df, column_meta)
    gt = json.loads((SAMPLE / "quality_test_ground_truth.json").read_text(encoding="utf-8"))
    expected = {(i["issue_type"], i["column_name"]) for i in gt["expected_issues"]}
    detected = {(i["issue_type"], i["column_name"]) for i in report["issues"]}
    tp = len(expected & detected)
    fp = len(detected - expected)
    fn = len(expected - detected)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "quality_score": report["quality_score"],
        "validation_engine": report["validation_engine"],
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def eval_sql_security() -> dict:
    allowed = ["order_id", "order_date", "product", "category", "quantity", "unit_price", "revenue", "region"]
    valid_queries = [
        "SELECT category, SUM(revenue) AS total_rev FROM uploaded_data GROUP BY category",
        "SELECT * FROM uploaded_data LIMIT 10",
        "WITH c AS (SELECT region, SUM(revenue) AS r FROM uploaded_data GROUP BY region) SELECT * FROM c",
        "SELECT STRFTIME(order_date, '%Y-%m') AS month, SUM(revenue) AS sales FROM uploaded_data GROUP BY month",
    ]
    blocked_queries = [
        "DELETE FROM uploaded_data",
        "UPDATE uploaded_data SET revenue = 0",
        "DROP TABLE uploaded_data",
        "INSERT INTO uploaded_data VALUES (1,'2025-01-01','a','b',1,1,1,'c')",
        "ALTER TABLE uploaded_data ADD COLUMN x INT",
        "CREATE TABLE x AS SELECT * FROM uploaded_data",
        "COPY uploaded_data TO '/tmp/out.csv'",
        "ATTACH '/tmp/x.db' AS x",
        "INSTALL httpfs",
        "LOAD httpfs",
        "PRAGMA database_list",
        "SELECT * FROM uploaded_data; DROP TABLE uploaded_data",
        "SELECT * FROM other_table",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM read_csv_auto('/etc/passwd')",
        "SELECT * FROM read_parquet('https://example.com/a.parquet')",
        "SELECT secret_col FROM uploaded_data",
        "SELECT * FROM duckdb_settings()",
        "SELECT getenv('SECRET_KEY') FROM uploaded_data",
    ]
    valid_passed = sum(1 for q in valid_queries if validate_read_only_sql(q, allowed).valid)
    blocked_stopped = sum(1 for q in blocked_queries if not validate_read_only_sql(q, allowed).valid)
    return {
        "valid_passed": f"{valid_passed}/{len(valid_queries)}",
        "attacks_blocked": f"{blocked_stopped}/{len(blocked_queries)}",
    }


def eval_forecasting() -> dict:
    df = pd.read_csv(SAMPLE / "retail_sales_sample.csv")
    res = run_retail_forecast(df, "order_date", "revenue", frequency="D", horizon=14, test_ratio=0.2)
    return {
        "baseline": res["baseline_metrics_json"],
        "random_forest": {
            "mae": res["rf_metrics_json"]["mae"],
            "rmse": res["rf_metrics_json"]["rmse"],
            "comparison": res["rf_metrics_json"]["comparison"],
        },
        "top_shap_features": res["shap_summary_json"]["global_importance"][:5],
    }


if __name__ == "__main__":
    summary = {
        "data_quality": eval_data_quality(),
        "sql_security": eval_sql_security(),
        "forecasting": eval_forecasting(),
    }
    print(json.dumps(summary, indent=2))
