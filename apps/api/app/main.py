from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import pool
from app.routes import countries, notes, salaries, skills


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open()  # runs once at startup
    yield
    pool.close()  # runs once at shutdown


app = FastAPI(title=settings.app_name, lifespan=lifespan)

# Let the Next.js dev server call this API from the browser, whatever port it lands on.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=settings.cors_origin_regex,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(countries.router)
app.include_router(notes.router)
app.include_router(salaries.router)
app.include_router(skills.router)


@app.get("/health")
def health() -> dict:
    """Is the API process alive? (No database involved.)"""
    return {"status": "ok"}


@app.get("/health/db")
def health_db() -> dict:
    """Can we reach Postgres, and is pgvector installed?"""
    with pool.connection() as conn:
        pg_version = conn.execute("SHOW server_version").fetchone()[0]
        row = conn.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
    return {
        "status": "ok",
        "postgres": pg_version,
        "pgvector": row[0] if row else None,
    }
