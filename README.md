# AI-Powered Self-Service Business Intelligence Platform

RISLAN MOHAMED MT

Final-year BSc (Hons) Computer Science (Artificial Intelligence & Data Science) project.

GoldSmith, University Of London

> Copyright (c) 2026 RISLAN-MOH-TM. All rights reserved. This repository is
> the author's original work and is published for viewing only. Copying,
> reusing, modifying, or redistributing any part of it — including submitting
> it for academic assessment — is not permitted without the author's written
> permission. See [LICENSE](LICENSE).

A guided web-based self-service BI platform that lets non-technical users upload structured datasets (`.csv`, `.xlsx`, `.json`), automatically profile and confirm business column meanings, detect data-quality issues, apply reversible cleaning actions on working copies, ask business questions in plain English (LLM → SQLGlot-validated read-only DuckDB query → Plotly chart), run retail sales forecasting (naïve baseline vs. Random Forest with SHAP explanations), and use a built-in DuckDB SQL Explorer for ad-hoc validated SQL on the working dataset.

## Tech Stack

- **Frontend:** React 18 + Vite + Tailwind CSS + Plotly.js
- **Backend:** Python 3.12 + FastAPI + SQLAlchemy 2.0 + Pydantic v2
- **Data Processing & Quality:** Pandas, NumPy, OpenPyXL (deterministic quality-contract checks; optional Great Expectations integration)
- **Analytical SQL:** DuckDB (isolated read-only views) + SQLGlot AST validator
- **Metadata Store:** PostgreSQL 16 (Docker Compose)
- **Forecasting & Explainability:** scikit-learn (`RandomForestRegressor`), SHAP
- **LLM Adapter:** Pluggable (`groq` with `openai/gpt-oss-120b` as primary, `ollama` for local/offline)

## Quick Start (Local Development)

> For the full step-by-step guide (PostgreSQL, `backend/.env` template, Ollama local models, Groq API setup, and troubleshooting), see **[SETUP_AND_RUN_GUIDE.md](docs/SETUP_AND_RUN_GUIDE.md)**.

### 1. Start PostgreSQL
```powershell
docker compose up -d postgres

```

### 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 3. Run Backend Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 4. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
App URL: http://localhost:5173

## Security Design

- Uploaded original files are immutable and stored outside any public static directory.
- Cleaning actions create versioned Parquet snapshots with undo/rollback support.
- Every API route enforces `user -> workspace -> dataset` ownership checks.
- LLM outputs are treated as untrusted: SQLGlot parses and enforces a strict single-statement read-only allow-list before execution in DuckDB.
- Only minimal schema metadata (not full datasets or secrets) is sent to LLM providers.

## Status

- [x] Milestone 1: Foundation, Authentication & Workspaces
- [x] Milestone 2: Upload, Profiling & Schema Confirmation
- [x] Milestone 3: Data Quality Engine & Reversible Cleaning
- [x] Milestone 4: Sandboxed DuckDB Analytical Layer
- [x] Milestone 5: LLM Adapter, SQLGlot Security & NL-to-SQL Workspace
- [x] Milestone 6: Plotly Visualisations & Unified Interactive Dashboard
- [x] Milestone 7: Retail Sales Forecasting & SHAP Explainability
- [x] Milestone 8: Evaluation Suite, Hardening & Documentation

Beyond the core milestones, the platform also includes:

- DuckDB SQL Explorer (catalog browse + ad-hoc SQL through the same validated read-only engine)
- AI-assisted forecasting narratives and expanded run history
- Saved query results with retrieval by query id
- LLM-suggested questions, multi-sheet Excel switching, and light/dark theme
- pytest suite covering auth/ownership, uploads and profiling, quality and cleaning with undo, SQL security allow/block, NL-to-SQL end-to-end, the SQL Explorer, and forecasting
