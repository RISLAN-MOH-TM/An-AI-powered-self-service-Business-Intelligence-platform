# Full System Setup & Startup Guide (Docker & Local)
## AI-Powered Self-Service Business Intelligence Platform

This guide shows how to run the **entire system inside Docker** (**PostgreSQL + FastAPI Backend + React/Nginx Frontend**), configure **Groq API** or **Ollama (local LLM)**, verify everything is healthy, and troubleshoot common issues on Windows (PowerShell).

---

## Architecture Inside Docker

| Container | Image / Build | Host URL | Responsibility |
|---|---|---|---|
| `ai_bi_postgres` | `postgres:16-alpine` | `localhost:5432` | Users, workspaces, dataset metadata, history & audit logs |
| `ai_bi_backend` | `./backend/Dockerfile` (`python:3.12-slim`) | http://localhost:8000 | FastAPI, Pandas, DuckDB, SQLGlot, scikit-learn, SHAP & LLM adapter |
| `ai_bi_frontend` | `./frontend/Dockerfile` (`nginx:1.27-alpine`) | http://localhost:5173 | Built React UI + Nginx reverse-proxy (`/api/` → `backend:8000`) |

Persistent Docker volumes (your data stays safe across restarts):
- `postgres_data` — PostgreSQL database files
- `backend_uploads` — immutable original uploads & versioned Parquet snapshots

---

## 0. Prerequisites

- **Docker Desktop** installed and **Running** (wait until the status bar shows **Engine running**)
- **Ollama** *(optional — only if you want offline/local AI instead of Groq)*
- **Groq API key** *(optional — already supported in `backend/.env` for fast cloud AI)*

Move to the project root in PowerShell:
```powershell
cd "c:\Users\User\User\Desktop\TOPUP\OneDrive - British College of Applied Studies\Semester1\DEV 2"
```

---

## 1. Create / Check `backend/.env`

Docker Compose automatically loads environment variables from `backend/.env`.

If you don't have `backend/.env` yet, copy the template:
```powershell
copy backend\.env.example backend\.env
```

Generate a strong random `SECRET_KEY` (only needed once):
```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Example `backend/.env` template:
```env
APP_ENV=development
APP_NAME=AI Self-Service BI Platform
API_V1_PREFIX=/api/v1
SECRET_KEY=<paste-your-generated-random-secret-here>
ACCESS_TOKEN_EXPIRE_MINUTES=60

# PostgreSQL defaults (Docker Compose automatically swaps localhost -> postgres inside containers)
DATABASE_URL=postgresql+psycopg://ai_bi_user:ai_bi_password@localhost:5432/ai_bi_db

CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
UPLOAD_DIR=./uploads
MAX_UPLOAD_MB=25
MAX_QUERY_ROWS=500
QUERY_TIMEOUT_SECONDS=10

# Choose default AI provider: groq | ollama | openrouter | gemini
LLM_PROVIDER=groq

# --- Option A: Groq Hosted API (Recommended for fast Docker demos) ---
GROQ_API_KEY=gsk_your_api_key_here
GROQ_MODEL=openai/gpt-oss-120b

# --- Option B: Local Ollama (running on Windows host) ---
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:7b

# --- Option C: Optional OpenRouter / Gemini ---
OPENROUTER_API_KEY=
OPENROUTER_MODEL=
GEMINI_API_KEY=
GEMINI_MODEL=
```

> **How Docker handles `DATABASE_URL` and `OLLAMA_BASE_URL` automatically:**
> Inside `docker-compose.yml`, the backend container automatically overrides:
> - `DATABASE_URL` → connects to `postgres:5432`
> - `UPLOAD_DIR` → `/app/uploads` (saved in the `backend_uploads` volume)
> - `OLLAMA_BASE_URL` → `http://host.docker.internal:11434` (reaches Ollama running on Windows)
>
> **Security:** Never commit `backend/.env` to Git (it is already in `.gitignore`).

---

## 2. Build & Start the Full System in Docker

Make sure you have stopped any old local `uvicorn` or `npm run dev` terminals so ports `8000` and `5173` are free.

From the project root:
```powershell
docker compose up -d --build
```
*(First build takes a few minutes while Docker downloads Python/Node/Nginx base images and installs dependencies like `pandas`, `duckdb`, `scikit-learn`, and `shap`. Later starts take only a few seconds.)*

### Verify all 3 containers are healthy
```powershell
docker compose ps
```
You should see **all three** services running and healthy:
- `ai_bi_postgres` — `healthy`
- `ai_bi_backend` — `healthy`
- `ai_bi_frontend` — `healthy`

### Open the application
- **Web App (React + Nginx):** http://localhost:5173
- **Backend Health Check:** http://localhost:8000/api/v1/health → `"status": "ok"`, `"database": "connected"`
- **Swagger API Docs:** http://localhost:8000/docs

---

## 3. Configure Your AI Provider (Groq or Ollama)

### Option A — Groq API (Fastest inside Docker)
1. Get a key at https://console.groq.com/ → **API Keys**.
2. Check active models at https://console.groq.com/docs/models.
3. Put `LLM_PROVIDER=groq`, `GROQ_API_KEY=...`, and `GROQ_MODEL=...` in `backend/.env`.
4. Recreate the backend container so it reads the new `.env`:
   ```powershell
   docker compose up -d backend
   ```

### Option B — Local Ollama (Free & Offline)
1. On your Windows PC, start Ollama (`ollama serve` or launch the Ollama desktop app).
2. Pull a model suited to SQL on a 16 GB laptop:
   ```powershell
   ollama pull qwen2.5-coder:7b
   ```
   *(Lighter fallback if needed: `ollama pull qwen2.5-coder:3b`)*
3. Set `LLM_PROVIDER=ollama` and `OLLAMA_MODEL=qwen2.5-coder:7b` in `backend/.env`.
4. Restart the backend container:
   ```powershell
   docker compose up -d backend
   ```
   The container connects to Ollama on your Windows host via `http://host.docker.internal:11434`.

---

## 4. Everyday Docker Commands

```powershell
# Start everything (after PC restart)
docker compose up -d

# Check container status & health
docker compose ps

# Follow live logs from all services
docker compose logs -f

# Follow logs from one service only
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f postgres

# Rebuild and restart after editing code or requirements
docker compose up -d --build

# Rebuild only the backend or frontend
docker compose up -d --build backend
docker compose up -d --build frontend

# Stop all containers (keeps your database & uploaded datasets safe)
docker compose stop

# Stop and remove containers (keeps volumes/data safe)
docker compose down

# DANGER: wipe all saved database data AND uploaded files to start completely fresh
docker compose down -v
```

### Inspect PostgreSQL tables inside Docker
```powershell
docker exec -it ai_bi_postgres psql -U ai_bi_user -d ai_bi_db -c "\dt"
```

---

## 5. Quick Verification Walkthrough

Starter datasets are in `data/sample/`:
- `retail_sales_sample.csv` (1,085 rows, 180 days — BI + Forecasting + SHAP)
- `inventory_sample.xlsx` (multi-sheet workbook)
- `inventory_sample.json` (flat JSON array)
- `quality_test_messy.csv` (injected quality issues for testing)

Test flow:
1. Open http://localhost:5173 → **Create account** → sign in.
2. Open **My Workspace** → upload a CSV, Excel (`.xlsx`), or JSON file.
3. Review **Overview** (KPIs, trend & category charts), **Profile & schema** (plus the minimal collapsible **DuckDB explorer**), and **Quality & cleaning** (preview, apply, undo).
4. Open **Ask questions** — try AI-suggested questions (including cross-sheet Excel questions with no switching), inspect SQL, switch chart types (`Bar`, `H-Bar`, `Area Line`, `Donut`, `Scatter`, `Table`), click **Recent questions** to restore saved results, and **Export CSV**.
5. Open **Forecast & explain** — run a forecast (numeric column or **Record count**), review the **AI forecast summary & recommended actions**, SHAP breakdown, and **doubt-clearing AI chat**.

---

## 6. Running Automated Tests & Benchmarks (Host Python)

```powershell
# Full backend pytest suite (49 tests)
cd backend
python -m pytest -v

# Reproducible evaluation report (DQ Precision/Recall/F1, SQL security block rate, Forecasting MAE/RMSE)
cd ..
python scripts\evaluate_system.py
```

---

## 7. Optional: Local Development Without Docker (Backend/Frontend)

If you ever want hot-reload editing without rebuilding images:
1. Start only PostgreSQL in Docker: `docker compose up -d postgres`
2. Backend terminal (`cd backend`): `uvicorn app.main:app --reload --port 8000`
3. Frontend terminal (`cd frontend`): `npm run dev` (serves http://localhost:5173)

---

## 8. Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `port 5432 / 8000 / 5173 is already allocated` | Old local `uvicorn`, `npm run dev`, or local Postgres is using the port | Stop the local process (`Ctrl+C`), or change the host port mapping in `docker-compose.yml` |
| `docker compose up` says pipe / daemon unavailable | Docker Desktop is closed | Open **Docker Desktop** and wait until **Engine running** appears |
| `backend` shows `unhealthy` | DB credentials mismatch or missing `backend/.env` | Run `docker compose logs backend` to see the exact startup error |
| Changes to `backend/.env` don't apply | Container keeps old env values until recreated | Run `docker compose up -d backend` |
| `LLM provider error` with Ollama in Docker | Ollama isn't running or not listening for host gateway | Start Ollama on Windows (`ollama serve`) and ensure `OLLAMA_MODEL` is pulled (`ollama list`) |
| `LLM provider error` with Groq (401/404) | Invalid API key or retired model ID | Verify `GROQ_API_KEY` and active `GROQ_MODEL` at https://console.groq.com/docs/models, then run `docker compose up -d backend` |
| Code edits don't show in browser | Docker runs built production images | Run `docker compose up -d --build frontend` (or `backend`) |
