# Step-by-Step Setup & Startup Guide
## AI-Powered Self-Service Business Intelligence Platform

Use this guide whenever you set up or start the system from scratch on Windows (PowerShell). It covers **PostgreSQL**, **Backend (FastAPI)**, **Frontend (React + Vite)**, **Ollama (local LLM)**, **Groq API (hosted LLM)**, and **everyday startup commands**.

---

## 0. Prerequisites Checklist

Already confirmed on your machine:
- Python **3.12** (`python --version`)
- Node.js **24** & npm (`node --version`)
- Docker **29** (`docker --version`) — make sure **Docker Desktop** is open when using PostgreSQL
- Ollama **0.32** (`ollama --version`)
- Git **2.51** (`git --version`)

Project root folder:
```powershell
cd "c:\Users\User\User\Desktop\TOPUP\OneDrive - British College of Applied Studies\Semester1\DEV 2"
```

---

## 1. Set Up PostgreSQL (Recommended: Docker Compose)

You do **not** need to install PostgreSQL manually. This repository already includes [`docker-compose.yml`](docker-compose.yml) configured for **PostgreSQL 16**.

### Step 1.1 — Open Docker Desktop
Start **Docker Desktop** from the Windows Start Menu and wait until the engine icon shows **Running**.

### Step 1.2 — Start the PostgreSQL container
From the project root:
```powershell
docker compose up -d postgres
```

### Step 1.3 — Verify PostgreSQL is healthy
```powershell
docker compose ps
```
You should see `ai_bi_postgres` with status `Up ... (healthy)`.

Test the connection directly inside the container:
```powershell
docker exec -it ai_bi_postgres psql -U ai_bi_user -d ai_bi_db -c "SELECT version();"
```

### Default PostgreSQL Credentials (Local Dev)
| Setting | Value |
|---|---|
| Host | `localhost` |
| Port | `5432` |
| Database | `ai_bi_db` |
| Username | `ai_bi_user` |
| Password | `ai_bi_password` |
| Connection URL (`DATABASE_URL`) | `postgresql+psycopg://ai_bi_user:ai_bi_password@localhost:5432/ai_bi_db` |

> **Tables are created automatically.** When FastAPI starts (`uvicorn app.main:app`), `init_db()` automatically creates all 10 tables (`users`, `workspaces`, `datasets`, `dataset_versions`, `dataset_columns`, `quality_issues`, `cleaning_actions`, `query_history`, `forecast_runs`, `audit_logs`).

### Useful PostgreSQL Commands
```powershell
# List all tables after the backend has started at least once
docker exec -it ai_bi_postgres psql -U ai_bi_user -d ai_bi_db -c "\dt"

# View recent logs
docker compose logs -f postgres

# Stop PostgreSQL (keeps your saved data in the Docker volume)
docker compose stop postgres

# Start it again later
docker compose start postgres

# DANGER: wipe database volume completely and start fresh
docker compose down -v
```

### Optional Alternative A: Locally Installed PostgreSQL (No Docker)
If you prefer installing PostgreSQL directly on Windows:
1. Create a database named `ai_bi_db` and user `ai_bi_user` with a password in pgAdmin or `psql`:
   ```sql
   CREATE USER ai_bi_user WITH PASSWORD 'your_strong_password';
   CREATE DATABASE ai_bi_db OWNER ai_bi_user;
   ```
2. Update `DATABASE_URL` in `backend/.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://ai_bi_user:your_strong_password@localhost:5432/ai_bi_db
   ```

### Optional Alternative B: Quick SQLite Test (Without PostgreSQL)
For a quick offline demo without starting Docker/PostgreSQL, temporarily change `DATABASE_URL` in `backend/.env`:
```env
DATABASE_URL=sqlite:///./local_dev.db
```
*(Use PostgreSQL for your final project submission and viva, as specified in your proposal.)*

---

## 2. Configure `backend/.env`

Copy the template file once:
```powershell
cd backend
copy .env.example .env
```

Generate a strong random `SECRET_KEY` in PowerShell:
```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open `backend/.env` and paste your values. Complete template:

```env
APP_ENV=development
APP_NAME=AI Self-Service BI Platform
API_V1_PREFIX=/api/v1
SECRET_KEY=<paste-your-generated-random-secret-here>
ACCESS_TOKEN_EXPIRE_MINUTES=60

# PostgreSQL (matches docker-compose.yml defaults)
DATABASE_URL=postgresql+psycopg://ai_bi_user:ai_bi_password@localhost:5432/ai_bi_db

# Frontend URL allowed by CORS
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# File & query safety limits
UPLOAD_DIR=./uploads
MAX_UPLOAD_MB=25
MAX_QUERY_ROWS=500
QUERY_TIMEOUT_SECONDS=10

# Choose active default provider: ollama | groq | openrouter | gemini
LLM_PROVIDER=ollama

# --- Option A: Local Ollama ---
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:7b

# --- Option B: Groq Hosted API ---
GROQ_API_KEY=
GROQ_MODEL=

# --- Option C: OpenRouter (optional) ---
OPENROUTER_API_KEY=
OPENROUTER_MODEL=

# --- Option D: Google Gemini API (optional) ---
GEMINI_API_KEY=
GEMINI_MODEL=
```

> **Security rule:** Never commit `backend/.env` or paste API keys into the frontend, screenshots, or GitHub. It is already listed in `.gitignore`.

---

## 3. Set Up Ollama (Local LLM — Free & Offline)

Use Ollama for zero-API-cost local testing and offline demos.

### Step 3.1 — Start Ollama
Open a separate terminal (or launch the Ollama desktop app) and run:
```powershell
ollama serve
```
*(If the Ollama Windows tray app is already running, skip `ollama serve` — port `11434` will already be active.)*

### Step 3.2 — Choose & Pull a Model (for 16 GB RAM Laptop)
Pull **one** model suited to SQL generation:

- **Recommended (balanced accuracy & speed):**
  ```powershell
  ollama pull qwen2.5-coder:7b
  ```
- **Lighter / faster fallback (if 7B feels slow on CPU):**
  ```powershell
  ollama pull qwen2.5-coder:3b
  ```

List installed models:
```powershell
ollama list
```

### Step 3.3 — Quick Smoke Test
```powershell
ollama run qwen2.5-coder:7b "Return JSON only: {\"sql\": \"SELECT 1\", \"explanation\": \"test\"}"
```
Type `/bye` to exit the chat prompt.

### Step 3.4 — Point `backend/.env` to Ollama
```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:7b
```
*(If you pulled `3b`, change `OLLAMA_MODEL` to `qwen2.5-coder:3b`.)*

---

## 4. Set Up Groq API (Fast Hosted LLM)

Use Groq for fast cloud inference and to compare local vs. hosted Text-to-SQL accuracy in your dissertation evaluation.

### Step 4.1 — Create a Groq Account & API Key
1. Go to https://console.groq.com/ and sign in.
2. Open **API Keys** → **Create API Key**.
3. Give it a name (e.g., `ai-bi-fyp-dev`) and copy the key immediately (`gsk_...`).

### Step 4.2 — Check Available Model IDs
Groq's free-tier models and rate limits change over time.
1. Visit https://console.groq.com/docs/models (or the **Playground** model dropdown in your dashboard).
2. Pick a current general/instruct model with strong JSON & SQL reliability and copy its **exact Model ID**.

### Step 4.3 — Add Groq Settings to `backend/.env`
```env
# To make Groq your default provider:
LLM_PROVIDER=groq

GROQ_API_KEY=gsk_your_copied_api_key_here
GROQ_MODEL=<paste-exact-active-model-id-from-groq-console>
```
*(You can also keep `LLM_PROVIDER=ollama` and select `groq` from the dropdown inside the **AI Query (NL→SQL)** tab anytime — restart the backend after editing `.env`.)*

### Step 4.4 — Privacy Rule for Hosted APIs
Only test **public, licensed, or synthetic datasets** when using Groq (or any hosted API). Although this backend sends only schema metadata and sample values (never full tables), never point hosted APIs at confidential personal records.

---

## 5. First-Time Dependency Setup

### Backend (Python)
If you want an isolated virtual environment (recommended for clean submission):
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(All core dependencies are already installed in your global Python 3.12 too, so running `uvicorn` directly also works right away.)*

### Frontend (Node)
Already installed (`frontend/node_modules/`). Only re-run if you add packages or clone fresh:
```powershell
cd frontend
npm install
```

---

## 6. Daily Startup Checklist (Every Time You Work)

Open **3 terminals** (or 4 if running `ollama serve` manually):

### Terminal 1 — PostgreSQL
```powershell
cd "c:\Users\User\User\Desktop\TOPUP\OneDrive - British College of Applied Studies\Semester1\DEV 2"
docker compose up -d postgres
docker compose ps
```

### Terminal 2 — Ollama *(skip if using Groq only or Ollama tray app is running)*
```powershell
ollama serve
```

### Terminal 3 — FastAPI Backend
```powershell
cd "c:\Users\User\User\Desktop\TOPUP\OneDrive - British College of Applied Studies\Semester1\DEV 2\backend"
uvicorn app.main:app --reload --port 8000
```
Verify backend health in browser:
- Health check: http://localhost:8000/api/v1/health → should show `"status": "ok"`, `"database": "connected"`
- Swagger API docs: http://localhost:8000/docs

### Terminal 4 — React Frontend
```powershell
cd "c:\Users\User\User\Desktop\TOPUP\OneDrive - British College of Applied Studies\Semester1\DEV 2\frontend"
npm run dev
```
Open the app:
- Web UI: http://localhost:5173

---

## 7. Quick End-to-End Walkthrough (Sample Datasets)

Starter datasets are already in `data/sample/`:
- `retail_sales_sample.csv` (1,085 rows, 180 days — BI + Forecasting + SHAP)
- `inventory_sample.xlsx` (multi-sheet: `Stock`, `Warehouses`)
- `inventory_sample.json` (flat JSON array)
- `quality_test_messy.csv` (deliberately messy QA dataset)

Try this flow in the browser:
1. Open http://localhost:5173 → **Create an account** → sign in.
2. Open **My Workspace** → upload `data/sample/retail_sales_sample.csv`.
3. Open **Profile & Schema** → verify suggested roles (`order_date → date`, `revenue → revenue`, `quantity → quantity`) → click **Confirm Schema**.
4. Open **Quality & Cleaning** → inspect checks (try uploading `quality_test_messy.csv` to see missing values, duplicates, casing, invalid dates/numbers, negative value, and IQR outlier → **Preview Fix** → **Approve & Apply** → **Undo**).
5. Open **AI Query (NL→SQL)** → choose `ollama` or `groq` → ask *"Which product category generated the highest revenue?"* → inspect the SQLGlot-approved SQL and Plotly chart.
6. Open **Forecast & SHAP** → keep `order_date` / `revenue` / Daily / `14` → click **Run Forecast** → compare Baseline vs. Random Forest MAE/RMSE and inspect SHAP feature importance.

---

## 8. Running Tests & Evaluation Scripts

From the project root:
```powershell
# All 43 automated backend tests (auth, upload, profiling, DQ, cleaning/undo, SQL security, DuckDB, NL2SQL, forecasting + SHAP)
cd backend
python -m pytest -v -s
```

Regenerate dissertation evaluation JSON metrics (DQ P/R/F1, SQL security block rate, Forecasting MAE/RMSE + top SHAP features):
```powershell
cd "c:\Users\User\User\Desktop\TOPUP\OneDrive - British College of Applied Studies\Semester1\DEV 2"
python scripts\evaluate_system.py
```

Production build check for the frontend:
```powershell
cd frontend
npm run build
```

Verify which LLM providers are configured (never reveals API keys):
- While signed in, call `GET http://localhost:8000/api/v1/llm/status` from Swagger Docs (`/docs`).

---

## 9. Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `connection refused` on port `5432` | Docker Desktop or Postgres container is stopped | Open Docker Desktop, then run `docker compose up -d postgres` |
| `port 5432 already in use` | A local PostgreSQL service is already running | Stop the Windows PostgreSQL service or change the host port mapping in `docker-compose.yml` (e.g., `"5433:5432"`) and update `DATABASE_URL` |
| `database: "unreachable"` on `/api/v1/health` | Wrong password/host in `backend/.env` | Verify `DATABASE_URL` matches `docker-compose.yml`, then restart `uvicorn` |
| `LLM provider error: ConnectError` (Ollama) | Ollama server isn't running | Run `ollama serve` (or launch Ollama app) and verify `ollama list` shows your model |
| `LLM provider error` (Groq 401/404) | Missing/invalid `GROQ_API_KEY` or retired `GROQ_MODEL` | Check key and copy a current active model ID from https://console.groq.com/docs/models, then restart `uvicorn` |
| Changes to `.env` don't take effect | `Settings` is cached with `@lru_cache` | Stop `uvicorn` (`Ctrl+C`) and restart it |
| Frontend can't reach backend | Backend not running on port `8000` | Start `uvicorn app.main:app --reload --port 8000` before using the Vite dev server |
| `email-validator` or `duckdb` import error in a new venv | Packages not installed inside the active venv | Run `pip install -r backend/requirements.txt` inside the activated `.venv` |
