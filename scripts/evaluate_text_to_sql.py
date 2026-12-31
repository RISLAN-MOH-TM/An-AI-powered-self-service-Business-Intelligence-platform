"""
Text-to-SQL Execution Accuracy Evaluation Script.

Compares LLM-generated SQL (validated via SQLGlot and executed in read-only DuckDB)
against ground-truth reference SQL on `data/sample/retail_sales_sample.csv`.

Usage:
    # Verify benchmark & gold queries offline (zero LLM calls):
    python scripts/evaluate_text_to_sql.py --dry-run

    # Evaluate live accuracy with Groq (requires GROQ_API_KEY in backend/.env):
    python scripts/evaluate_text_to_sql.py --provider groq
"""

import argparse
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.duckdb_engine import execute_readonly_duckdb_query  # noqa: E402
from app.services.profiling import profile_dataframe  # noqa: E402
from app.services.sql_security import APPROVED_TABLE_NAME, validate_read_only_sql  # noqa: E402
from app.services.text_to_sql import generate_candidate_sql  # noqa: E402

BENCHMARK = [
    {
        "question": "What is the total revenue across all orders?",
        "gold_sql": "SELECT ROUND(SUM(revenue), 2) AS total_revenue FROM uploaded_data",
    },
    {
        "question": "How many total orders are in the dataset?",
        "gold_sql": "SELECT COUNT(*) AS total_orders FROM uploaded_data",
    },
    {
        "question": "Which product category generated the highest total revenue?",
        "gold_sql": "SELECT category, ROUND(SUM(revenue), 2) AS total_revenue FROM uploaded_data GROUP BY category ORDER BY total_revenue DESC LIMIT 1",
    },
    {
        "question": "What is the total revenue by region ordered from highest to lowest?",
        "gold_sql": "SELECT region, ROUND(SUM(revenue), 2) AS total_revenue FROM uploaded_data GROUP BY region ORDER BY total_revenue DESC",
    },
    {
        "question": "What are the top 5 best-selling products by total quantity?",
        "gold_sql": "SELECT product, SUM(quantity) AS total_qty FROM uploaded_data GROUP BY product ORDER BY total_qty DESC LIMIT 5",
    },
    {
        "question": "What is the average unit price for each category?",
        "gold_sql": "SELECT category, ROUND(AVG(unit_price), 2) AS avg_price FROM uploaded_data GROUP BY category ORDER BY avg_price DESC",
    },
    {
        "question": "How many orders were placed in each region?",
        "gold_sql": "SELECT region, COUNT(*) AS order_count FROM uploaded_data GROUP BY region ORDER BY order_count DESC",
    },
    {
        "question": "What is the total quantity sold per category?",
        "gold_sql": "SELECT category, SUM(quantity) AS total_quantity FROM uploaded_data GROUP BY category ORDER BY total_quantity DESC",
    },
    {
        "question": "Show monthly total revenue ordered chronologically.",
        "gold_sql": "SELECT STRFTIME(order_date, '%Y-%m') AS month, ROUND(SUM(revenue), 2) AS total_revenue FROM uploaded_data GROUP BY month ORDER BY month",
    },
    {
        "question": "Which region has the highest average revenue per order?",
        "gold_sql": "SELECT region, ROUND(AVG(revenue), 2) AS avg_revenue FROM uploaded_data GROUP BY region ORDER BY avg_revenue DESC LIMIT 1",
    },
]


def _normalise_rows(rows: list[dict]) -> list[tuple]:
    """Compare query outputs by value tuples (column-alias agnostic, rounded floats)."""
    normalised = []
    for row in rows:
        vals = []
        for v in row.values():
            if isinstance(v, float):
                vals.append(round(v, 2))
            else:
                vals.append(str(v).strip().lower() if v is not None else None)
        normalised.append(tuple(vals))
    return normalised


def main():
    parser = argparse.ArgumentParser(description="Evaluate Text-to-SQL execution accuracy.")
    parser.add_argument("--provider", default="groq", help="LLM provider (groq | ollama)")
    parser.add_argument("--dry-run", action="store_true", help="Verify gold SQL offline without calling an LLM")
    args = parser.parse_args()

    csv_path = ROOT / "data" / "sample" / "retail_sales_sample.csv"
    df = pd.read_csv(csv_path)
    columns_meta = profile_dataframe(df)
    allowed_cols = [c["column_name"] for c in columns_meta]
    column_types = {c["column_name"]: c["inferred_type"] for c in columns_meta}

    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "retail.parquet"
        df.to_parquet(snap, index=False)

        passed = 0
        details = []
        for idx, item in enumerate(BENCHMARK, start=1):
            gold_val = validate_read_only_sql(item["gold_sql"], allowed_cols, APPROVED_TABLE_NAME)
            assert gold_val.valid and gold_val.safe_sql
            gold_res = execute_readonly_duckdb_query(snap, gold_val.safe_sql, column_types)

            if args.dry_run:
                passed += 1
                details.append({"id": idx, "question": item["question"], "match": True, "rows": gold_res["row_count"]})
                continue

            try:
                llm_res = generate_candidate_sql(
                    question=item["question"],
                    columns=columns_meta,
                    provider_name=args.provider,
                )
                cand_val = validate_read_only_sql(llm_res.sql or "", allowed_cols, APPROVED_TABLE_NAME)
                if not cand_val.valid or not cand_val.safe_sql:
                    details.append({"id": idx, "question": item["question"], "match": False, "error": cand_val.reason})
                    continue
                cand_res = execute_readonly_duckdb_query(snap, cand_val.safe_sql, column_types)
                is_match = _normalise_rows(cand_res["rows"]) == _normalise_rows(gold_res["rows"])
                if is_match:
                    passed += 1
                details.append(
                    {
                        "id": idx,
                        "question": item["question"],
                        "match": is_match,
                        "generated_sql": cand_val.safe_sql,
                    }
                )
            except Exception as exc:
                details.append({"id": idx, "question": item["question"], "match": False, "error": str(exc)})

        summary = {
            "mode": "dry_run" if args.dry_run else f"live:{args.provider}",
            "total_questions": len(BENCHMARK),
            "exact_execution_matches": passed,
            "execution_accuracy_pct": round((passed / len(BENCHMARK)) * 100, 1),
            "results": details,
        }
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
