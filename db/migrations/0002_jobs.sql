-- 0002: companies, job postings and their locations (Phase 1).
-- Applied by db/migrate.py, which wraps this file in one transaction
-- and records it in schema_migrations.

-- Companies whose job boards we track.
CREATE TABLE companies (
    id          BIGSERIAL PRIMARY KEY,
    name        TEXT NOT NULL,
    ats         TEXT NOT NULL,          -- 'greenhouse', later 'lever', 'ashby'
    board_slug  TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (ats, board_slug)
);

-- One row per job ad, from any source. Snapshots update first/last_seen.
CREATE TABLE job_postings (
    id                 BIGSERIAL PRIMARY KEY,
    source             TEXT NOT NULL,   -- which pipeline: 'greenhouse', 'reed', ...
    source_id          TEXT NOT NULL,   -- the ad's id inside that source
    company_id         BIGINT REFERENCES companies (id),
    raw_title          TEXT NOT NULL,
    department         TEXT,
    raw_location       TEXT,
    url                TEXT,
    description_text   TEXT,            -- unescaped, tags stripped
    first_published_at TIMESTAMPTZ,
    source_updated_at  TIMESTAMPTZ,
    first_seen_at      TIMESTAMPTZ NOT NULL,
    last_seen_at       TIMESTAMPTZ NOT NULL,
    is_active          BOOLEAN NOT NULL DEFAULT true,
    is_tech            BOOLEAN,         -- NULL = not classified yet
    salary_min         NUMERIC,
    salary_max         NUMERIC,
    salary_currency    CHAR(3),
    salary_period      TEXT CHECK (salary_period IN ('year', 'month', 'day', 'hour')),
    salary_source      TEXT,            -- e.g. 'posting', 'parsed_description'
    salary_is_estimate BOOLEAN NOT NULL DEFAULT false,
    UNIQUE (source, source_id),
    CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max),
    CHECK (first_seen_at <= last_seen_at)
);

-- One posting can list several places ("SF • NYC • Remote US").
CREATE TABLE posting_locations (
    posting_id   BIGINT NOT NULL REFERENCES job_postings (id) ON DELETE CASCADE,
    position     SMALLINT NOT NULL,     -- order inside the raw string
    raw_part     TEXT NOT NULL,
    city         TEXT,
    country_code CHAR(2),               -- ISO 3166-1 alpha-2; NULL = unknown
    is_remote    BOOLEAN NOT NULL DEFAULT false,
    PRIMARY KEY (posting_id, position)
);

CREATE INDEX job_postings_active_idx ON job_postings (is_active) WHERE is_active;
CREATE INDEX job_postings_title_trgm_idx ON job_postings USING gin (raw_title gin_trgm_ops);
CREATE INDEX posting_locations_country_idx ON posting_locations (country_code);
