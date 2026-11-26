# Limen

Helps Indian students decide where to study abroad using real job-market data.
Plan: see the Limen project docs (baseline + status).

## Run it locally (Windows, PowerShell)

Prereqs: Docker Desktop (running), Python 3.11+, Node.js 20+.

### 1. Config
```powershell
cd $HOME\Desktop\limen
copy .env.example .env
```

### 2. Database (Postgres 16 + pgvector, in Docker)
```powershell
docker compose up -d
docker compose ps          # wait until db shows "healthy"
```

### 3. API (FastAPI) — in a new terminal
```powershell
cd apps\api
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```
Check: http://localhost:8000/health, http://localhost:8000/health/db, docs at http://localhost:8000/docs

### 4. Web (Next.js) — in a new terminal
```powershell
cd apps\web
npm run dev
```
Open http://localhost:3000

## Layout
```
apps/web      Next.js frontend      apps/api   FastAPI backend
pipelines/    data collection       ml/        models (scratch/, training/, models/)
data/         raw + clean files     db/        SQL migrations
notebooks/    exploration only
```
