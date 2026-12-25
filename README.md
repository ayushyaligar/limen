# Limen

**Where the tech jobs are, from real data, for Indian students deciding where to study abroad.**

*Limen* is Latin for *threshold*: the step between home and a new life abroad.
Students usually pick a country from consultants, relatives and scattered
blogs. Limen collects real job postings every day and shows, honestly, where
tech hiring is happening, and (as it grows) what it pays, what to learn, and
what it takes to get there.

> Status: **Phase 1 complete** (jobs data + world map). Phase 2 (salary and
> demand models) is next. This is a student portfolio project, built in public.

## What works today

- **Daily job pipeline.** 58 tech companies' public job boards on Greenhouse,
  Lever and Ashby (about 8,500 postings, 3,400 of them tech roles), fetched
  every day. Each day's raw responses are kept, so cleaning can be re-run.
- **Cleaning.** Messy location strings ("SF, CA • NYC • Remote US",
  "Bangalore", "Hybrid") become cities and countries: 97% of tech postings
  are placed in a country; the rest are honest unknowns ("Remote, Global").
  Tech roles are picked out by job title.
- **History.** Every posting has `first_seen_at` / `last_seen_at`, so jobs
  opening and closing over time become the demand signal for Phase 2.
- **Pay ranges.** Every range a posting publishes (platform field, pay box or
  prose), with its currency, period, country, and base or on-target. See
  `python -m pipelines.profile_salary`.
- **Countries API.** `GET /countries/summary` returns, per country, tech
  openings, *weighted demand* (a job open in 15 countries counts 1/15 in
  each), hiring companies, remote share and recent postings.
- **The World Puzzle map** (`/map`). Real country outlines with jigsaw knobs
  cut into their shared borders, coloured by demand. Hover lifts a country
  off the board; click opens its numbers.

## Honest limits

- It tracks **openings at the companies it follows** (58 today), not every
  job in a country. The UI says so.
- Salaries: only where postings publish them, about half of tech postings.
  That is 84% in the US and 66% in Canada, but under 20% in the UK, Germany,
  Ireland, the Netherlands, Singapore and Australia. Countries without enough
  salaries will say "not enough data" instead of showing a guess.
- Map borders come from Natural Earth and do not yet show India's official
  boundary in Kashmir. This must be fixed before any public launch.

## How it works

```
Company job boards (Greenhouse · Lever · Ashby)
   │  pipelines/<source>/   one small adapter per platform
   ▼
data/raw/<source>/<date>/<company>.json.gz   (kept forever, re-runnable)
   │  pipelines/common/      shared: clean text, resolve locations, tech filter
   ▼
PostgreSQL + pgvector (Docker)   companies · job_postings · posting_locations · posting_salaries
   │  apps/api/              FastAPI
   ▼
Next.js (apps/web)               World Puzzle map
```

Adding a job board means writing one adapter: how to download a company's
board and how to translate one job. Fetching, saving, loading, locations and
the API are shared (`pipelines/common/source.py` is the contract).

**Stack:** Python 3.11+ (httpx, psycopg 3, pytest, ruff) · PostgreSQL 16 +
pgvector · FastAPI + Pydantic · Next.js 16, React 19, TypeScript, Tailwind 4 ·
map geometry pre-built with d3-geo and TopoJSON, so no map library ships to
the browser.

## Run it locally (Windows, PowerShell)

Needs Docker Desktop, Python 3.11+ and Node.js 20+.

```powershell
# 1. Config
copy .env.example .env

# 2. Database
docker compose up -d db
cd apps\api
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cd ..\..
python db\migrate.py                    # applies db/migrations/*.sql in order

# 3. Data
python -m pipelines.run fetch           # about 2 minutes, polite: 1 request/second
python -m pipelines.run load            # about a minute per day of snapshots
python -m pipelines.ppp                 # World Bank price levels, for comparable pay

# 4. API (new terminal, venv active)
cd apps\api
uvicorn app.main:app --reload --port 8000

# 5. Web (new terminal)
cd apps\web
npm install
npm run dev                             # then open http://localhost:3000/map
```

**Daily refresh:** `scripts\register-daily-task.ps1` registers a Windows
scheduled task that runs `scripts\daily.ps1` (fetch + migrate + load) every evening and
catches up if the laptop was off.

**Find new companies:** add slugs to `pipelines/candidates.txt` and run
`python -m pipelines.probe`. It checks all three platforms and reports tech
openings per country.

**Tests:** `python -m pytest pipelines db ml -q` and, in `apps\api`, `pytest -q`.

## Layout

```
apps/web       Next.js frontend (map: src/components/WorldPuzzle.tsx)
apps/api       FastAPI backend
pipelines/     data collection: common/ + greenhouse/ lever/ ashby/ adapters
db/            SQL migrations + migrate.py
design/        World Puzzle theme tokens and texture generators
scripts/       daily refresh (Windows Task Scheduler)
ml/            models (Phase 2)
data/          raw + clean files (git-ignored)
```

## Roadmap

| Phase | Scope | |
|---|---|---|
| 0 | Foundations: monorepo, Postgres, app shell, theme | ✅ |
| 1 | Jobs data + world map | ✅ |
| 2 | Salary + demand models (NumPy from scratch, then LightGBM benchmark) | next |
| 3 | Skill gap (skills extracted from job descriptions) | |
| 4 | News filtered to a shortlist | |
| 5 | Visa and university requirements with citations (RAG) | |
| 6 | "Ask Limen" agent, accounts, public deploy | |

Data comes from companies' public job board APIs, used at a polite rate for
non-commercial purposes. No personal data is collected.
