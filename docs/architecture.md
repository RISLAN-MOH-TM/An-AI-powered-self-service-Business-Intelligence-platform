# Architecture Overview

## End-to-End Pipeline

1. **Auth & Ownership Layer** — JWT Bearer auth (`bcrypt` hashed passwords) guarding every endpoint via `user → workspace → dataset` checks.
2. **Upload & Profiling** — CSV, multi-sheet Excel (`.xlsx`), and flat JSON uploads saved immutably with SHA-256 verification outside any public directory. Pandas profiles column statistics and suggests business semantic roles for user confirmation.
3. **Data Quality & Reversible Cleaning** — Detects missing values, duplicate rows, inconsistent text formatting/casing, invalid types, invalid domain values (e.g., negative quantities), and IQR potential outliers (flagged for manual review). Includes an explicit expectation contract runner (`great_expectations` if installed, otherwise deterministic `pandas_expectations`). Approved cleaning writes a new Parquet `dataset_version`; Undo restores the prior version pointer without altering the original upload.
4. **Sandboxed Analytical Engine (DuckDB)** — Every query executes in a fresh in-memory DuckDB connection exposing only the active snapshot as view `uploaded_data`, with external access disabled, memory/thread caps, row limits, and execution timeouts.
5. **Context-Aware Text-to-SQL & SQLGlot Guard** — Pluggable LLM adapter (`ollama`, `groq`, `openrouter`, `gemini`) receives schema metadata only (never full datasets or secrets). Candidate SQL is parsed by SQLGlot (DuckDB dialect), enforcing a single read-only `SELECT`/`WITH` statement, AST forbidden-node checks, function allow/deny checks, table/column schema verification, and mandatory `LIMIT`.
6. **Interactive Visualisation & Unified Dashboard** — Backend `visualisation.py` recommends chart types (`kpi`, `bar`, `line`, `pie`, `scatter`, `table`) rendered via Plotly.js alongside dynamic KPIs, DQ summary, query activity, and actionable insights.
7. **Retail Sales Forecasting & SHAP Explainability** — Chronological train/test split (no shuffle) with strictly past-only lag, rolling, and calendar features. Compares **Naïve Persistence (`lag_1`)** against **`RandomForestRegressor`** using MAE and RMSE, reports results honestly, and explains predictions using **SHAP `TreeExplainer`** (global feature importance + single-period contribution breakdown).

## Figure 1 Alignment Notes

When updating Figure 1 for the final dissertation report:
- Correct Branch A Step 9 label from *"Read-only queries with Plotly"* to *"Interactive charts with Plotly"*.
- Add **Naïve Persistence Baseline** and **SHAP Explainability** under Branch B Steps 7–9.
- Clarify that PostgreSQL metadata (Step 5) is written continuously across all stages.
