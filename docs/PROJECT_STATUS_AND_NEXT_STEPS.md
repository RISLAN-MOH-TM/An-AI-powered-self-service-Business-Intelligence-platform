# Project Status & Next Steps
## AI-Powered Self-Service Business Intelligence Platform

Last updated: `2026-12-27`

This tracker separates **what is already finished & verified** from **what still needs to be done next** (both code upgrades and dissertation/viva tasks).

---

## 1. Finished & Verified

### Core Platform Architecture
- [x] Isolated local Git repository initialized in `DEV 2/` with [`.gitignore`](../.gitignore) protecting `.env`, `uploads/`, databases, and `node_modules/`
- [x] Docker Compose setup for **PostgreSQL 16** ([`docker-compose.yml`](../docker-compose.yml))
- [x] Environment template ([`backend/.env.example`](../backend/.env.example)) and dependency list ([`backend/requirements.txt`](../backend/requirements.txt))
- [x] Step-by-step setup & startup manual ([`SETUP_AND_RUN_GUIDE.md`](SETUP_AND_RUN_GUIDE.md))
- [x] Complete SQLAlchemy 2.0 ORM schema (10 PostgreSQL- and SQLite-compatible tables: `users`, `workspaces`, `datasets`, `dataset_versions`, `dataset_columns`, `quality_issues`, `cleaning_actions`, `query_history`, `forecast_runs`, `audit_logs`)

### Backend API Modules (`backend/app/`)
- [x] **Authentication & Workspaces:** Register, login, `/auth/me`, `bcrypt` password hashing, JWT Bearer auth, Workspace CRUD, strict `user â†’ workspace â†’ dataset` ownership checks ([`auth.py`](../backend/app/api/v1/auth.py), [`workspaces.py`](../backend/app/api/v1/workspaces.py))
- [x] **Upload, Preview & Profiling:** Supports `.csv`, multi-sheet `.xlsx`, and flat `.json`; size/extension/structure checks; random server filenames; immutable SHA-256 original file storage; Pandas profiling statistics; rule-based business-meaning suggestions; user schema confirmation ([`data_loader.py`](../backend/app/services/data_loader.py), [`profiling.py`](../backend/app/services/profiling.py), [`datasets.py`](../backend/app/api/v1/datasets.py))
- [x] **Data Quality Engine & Reversible Cleaning:** Detects missing values, exact duplicate rows, inconsistent whitespace/casing, invalid types, invalid domain values (negative quantities/prices/revenue), and IQR potential outliers (manual review only). Expectation contract checks run `great_expectations` if installed, else deterministic `pandas_expectations`. Includes single-action before/after preview, apply to new versioned Parquet snapshot, cleaning history, and Undo rollback without mutating the original ([`data_quality.py`](../backend/app/services/data_quality.py), [`cleaning.py`](../backend/app/services/cleaning.py), [`quality.py`](../backend/app/api/v1/quality.py))
- [x] **Sandboxed DuckDB Analytical Engine:** Fresh isolated `:memory:` connection per query exposing only `uploaded_data`, external access disabled, memory/thread caps, row limit, and query timeout ([`duckdb_engine.py`](../backend/app/services/duckdb_engine.py))
- [x] **SQLGlot AST Security Validator:** Single-statement read-only enforcement (`SELECT` / `WITH`), forbidden write/DDL/admin/file/URL/system-catalog/function checks, table & column allow-list validation against confirmed schema, and automatic `LIMIT` cap ([`sql_security.py`](../backend/app/services/sql_security.py))
- [x] **Pluggable LLM Adapter & Text-to-SQL:** Unified interface for `groq` (primary, `openai/gpt-oss-120b`) and `ollama` (local); sends minimal schema metadata only (never full datasets or secrets); handles structured JSON (`sql`, `explanation`, `clarification_needed`); logs every attempt to `query_history` and `audit_logs` ([`providers.py`](../backend/app/services/llm/providers.py), [`text_to_sql.py`](../backend/app/services/text_to_sql.py), [`queries.py`](../backend/app/api/v1/queries.py))
- [x] **Auto-Chart Recommendation & Role-Based KPIs:** Recommends `kpi`, `bar`, `line`, `pie`, `scatter`, or `table` from result shape; computes dynamic KPIs through DuckDB for retail and non-retail datasets ([`visualisation.py`](../backend/app/services/visualisation.py))
- [x] **Retail Sales Forecasting & SHAP Explainability:** Strict chronological train/test split, past-only lag/rolling/calendar features (zero future data leakage), **NaÃ¯ve Persistence (`lag_1`)** baseline vs. **`RandomForestRegressor`**, MAE & RMSE comparison with honest verdict, iterative future forecast, and **SHAP `TreeExplainer`** global importance + single-period breakdown with causation disclaimer ([`forecasting.py`](../backend/app/services/forecasting.py), [`explainability.py`](../backend/app/services/explainability.py), [`forecasting.py` API](../backend/app/api/v1/forecasting.py))

### Frontend (`frontend/src/`)
- [x] React 18 + Vite + Tailwind CSS + Plotly.js (`plotly.js-dist-min`)
- [x] Auth pages (`LoginPage`, `RegisterPage`, protected routes)
- [x] `WorkspacesPage` & `WorkspaceDatasetsPage` (CSV/XLSX/JSON upload + optional sheet name)
- [x] Unified 5-tab `DatasetDetailPage` Studio:
  - [x] **Dashboard** (dynamic KPIs, DQ summary, query activity, latest forecast, rule-based actionable insights)
  - [x] **Profile & Schema** (column stats, editable types/roles/descriptions, confirm button, data preview table)
  - [x] **Quality & Cleaning** (quality score + formula, expectation contract pills, issues list, before/after preview modal, approve/apply, cleaning history + Undo)
  - [x] **AI Query (NLâ†’SQL)** (schema sidebar, provider selector, example questions, expandable SQLGlot-approved SQL review, status badges, interactive Plotly charts with type switcher, results table, history)
  - [x] **Forecast & SHAP** (date/target/frequency/horizon form, Baseline vs. RF MAE/RMSE cards, verdict banner, Plotly forecast chart, SHAP global bar chart, single-period contribution list + disclaimer)

### Sample Data, Verification & Docs
- [x] Synthetic datasets generator ([`scripts/generate_sample_datasets.py`](../scripts/generate_sample_datasets.py)): `retail_sales_sample.csv`, `inventory_sample.json`, multi-sheet `inventory_sample.xlsx`, `quality_test_messy.csv`, `quality_test_ground_truth.json`
- [x] Reproducible evaluation runner ([`scripts/evaluate_system.py`](../scripts/evaluate_system.py))
- [x] Docs: [`README.md`](../README.md), [`SETUP_AND_RUN_GUIDE.md`](SETUP_AND_RUN_GUIDE.md), [`docs/architecture.md`](architecture.md), [`docs/dataset-card.md`](dataset-card.md), [`docs/security-and-eval.md`](security-and-eval.md)

### Actual Verified Test & Build Results
- **Backend (`python -m pytest -v`):** **43 / 43 passed** (10.03s) â€” tested on SQLite in-memory + mock LLM + live DuckDB + scikit-learn + SHAP
  - Data Quality (`quality_test_messy.csv`): TP=8, FP=1 (`potential_outlier` on `quantity=5` under `1.5Ã—IQR`), FN=0 â†’ Precision **0.889**, Recall **1.000**, F1 **0.941**
  - SQL Security: **4 / 4** valid queries allowed, **22 / 22** attack vectors blocked, automatic `LIMIT` cap verified
  - Forecasting (`retail_sales_sample.csv`, daily, 20% chronological holdout): No-leakage test passed; NaÃ¯ve Persistence MAE `133.65` / RMSE `159.70` vs. Random Forest MAE `101.45` / RMSE `123.35` (**22.8% RMSE improvement**)
- **Frontend (`npm run build`):** **Passed** in 19.17s (`1595 modules transformed`, zero errors; chunk-size warning only from `plotly.js-dist-min`)

---

## 2. What To Do Next

### A. Immediate Local Setup & Live Checks *(Do First)*
- [ ] Start **Docker Desktop** and run `docker compose up -d postgres`
- [ ] Create `backend/.env` from `backend/.env.example` and add a random `SECRET_KEY`
- [ ] Start backend (`uvicorn app.main:app --reload --port 8000`) and verify `GET /api/v1/health` shows `"database": "connected"`
- [ ] Confirm all 10 tables exist in PostgreSQL (`docker exec -it ai_bi_postgres psql -U ai_bi_user -d ai_bi_db -c "\dt"`)
- [ ] Pull and smoke-test an **Ollama** model (`qwen2.5-coder:7b` or `qwen2.5-coder:3b`)
- [ ] Configure **Groq API** (`GROQ_API_KEY` + current active `GROQ_MODEL`) in `backend/.env` and verify live NL-to-SQL end-to-end
- [ ] Test the full UI walkthrough in browser (`http://localhost:5173`) with all sample datasets
- [ ] Make your first Git commit (`git add .` â†’ `git commit -m "feat: complete initial AI self-service BI prototype"`)

### B. Recommended Feature Upgrades *(Optional, High Value for Viva)*
- [ ] **Raw (`v1`) vs. Cleaned (`vN`) Comparison Diff Dashboard:** Add `GET /api/v1/datasets/{id}/compare` + side-by-side UI showing quality score delta, row/missing/duplicate/invalid counts before vs. after, changed columns, and sample cell-level diffs
- [ ] **Audit & Security Log Viewer:** Add `GET /api/v1/audit-logs` + an **Audit & Isolation** tab showing uploads, schema confirmations, cleaning/undo events, executed queries, and blocked unsafe SQL attempts
- [ ] **Optional LLM Schema & Cleaning Advisor:** Add `POST /api/v1/datasets/{id}/ai-plan` so the LLM can assist with ambiguous column names and cleaning suggestions while keeping backend control and mandatory user approval
- [ ] **CSV Exports:** Add download buttons for the cleaned active dataset snapshot and SQL query result tables
- [ ] **Excel Multi-Sheet Dropdown:** Inspect `.xlsx` sheet names automatically on file pick instead of requiring manual sheet name typing
- [ ] **Settings / System Status Page:** Show user profile, live PostgreSQL status, and configured LLM providers in the UI

### C. Dissertation, Evaluation & Viva Tasks
- [ ] **Real public datasets:** Select and document at least 1 licensed retail dataset (e.g., Kaggle/UCI with valid dates) + 1 non-retail dataset; record licence, source URL, and citations in [`docs/dataset-card.md`](dataset-card.md)
- [ ] **Live NL-to-SQL benchmark (30â€“50 questions):** Compare **Ollama** vs. **Groq** on parse rate, execution accuracy, exact result accuracy, clarification rate, and latency; record exact model IDs, dates, and prompts
- [ ] **Update Figure 1 diagram:** Fix Branch A Step 9 label (*"Interactive charts with Plotly"*), add **NaÃ¯ve Persistence Baseline** and **SHAP** under Branch B, and note PostgreSQL metadata is written continuously
- [ ] **Additional documentation:** Create `docs/model-card.md`, `docs/user-guide.md`, and `CHANGELOG.md`
- [ ] **Great Expectations note / check:** Either install and verify a Python 3.12-compatible `great_expectations` version, or document honestly in your report why the deterministic expectation contract runner was used
- [ ] **Usability testing (only after ethics approval):** Recruit small participant group, obtain consent, collect task completion/feedback without unnecessary personal data
- [ ] **Clean-clone verification:** Confirm README + `SETUP_AND_RUN_GUIDE.md` work from a fresh clone before submission
- [ ] **Final report & viva rehearsal:** Prepare screenshots, live demo dataset sequence, and honest limitations discussion
