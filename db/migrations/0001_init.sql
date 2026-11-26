-- 0001: turn on extensions. Tables arrive in Phase 1.
CREATE EXTENSION IF NOT EXISTS vector;   -- pgvector: embeddings + similarity search
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- fuzzy text matching (handy for messy job titles)

-- A tiny bookkeeping table so we can see which migrations have run.
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO schema_migrations (version) VALUES ('0001_init') ON CONFLICT DO NOTHING;
