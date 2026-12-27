# AI-Powered Self-Service Business Intelligence Platform

Final-year BSc (Hons) Computer Science (Artificial Intelligence & Data Science) project.

A guided web-based self-service BI platform that lets non-technical users upload structured datasets (`.csv`, `.xlsx`, `.json`), automatically profile and confirm business column meanings, detect data-quality issues, apply reversible cleaning actions on working copies, ask business questions in plain English (LLM → SQLGlot-validated read-only DuckDB query → Plotly chart), and run retail sales forecasting (naïve baseline vs. Random Forest with SHAP explanations).

## Tech Stack

- **Frontend:** React 19 + Vite + Tailwind CSS + Plotly.js
- **Backend:** Python 3.12 + FastAPI + SQLAlchemy 2.0 + Pydantic v2
- **Data Processing & Quality:** Pandas, NumPy, OpenPyXL, Great Expectations
- **Analytical SQL:** DuckDB (isolated read-only views) + SQLGlot AST validator
- **Metadata Store:** PostgreSQL 16 (Docker Compose)
- **Forecasting & Explainability:** scikit-learn (`RandomForestRegressor`), SHAP
- **LLM Adapter:** Pluggable (`ollama`, `groq`, `openrouter`, `gemini`)

## Quick Start (Local Development)

> For the full step-by-step guide (PostgreSQL, `backend/.env` template, Ollama local models, Groq API setup, and troubleshooting), see **[SETUP_AND_RUN_GUIDE.md](SETUP_AND_RUN_GUIDE.md)**.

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
