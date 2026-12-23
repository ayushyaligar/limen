-- 0004: every pay range a posting publishes (Phase 2).
-- One posting can carry several: one per US pay zone, one per country, base
-- and on-target earnings. A single salary column can't hold that, so ranges
-- get their own table, like posting_locations. The numbers are stored as
-- published; converting to annual PPP USD is a later, separate step.
--
-- job_postings.salary_* (Phase 1) only ever held Ashby/Lever's structured
-- field. This table replaces it; read pay from here.
CREATE TABLE posting_salaries (
    posting_id         BIGINT NOT NULL REFERENCES job_postings (id) ON DELETE CASCADE,
    position           SMALLINT NOT NULL,     -- order inside the posting
    country_code       CHAR(2),               -- whose pay this is; NULL = not clear
    low                NUMERIC NOT NULL,
    high               NUMERIC NOT NULL,      -- equal to low for a single figure
    currency           CHAR(3) NOT NULL,
    period             TEXT NOT NULL CHECK (period IN ('year', 'month', 'day', 'hour')),
    period_is_inferred BOOLEAN NOT NULL,      -- guessed from the size of the number
    kind               TEXT NOT NULL CHECK (kind IN ('base', 'ote')),
    origin             TEXT NOT NULL CHECK (origin IN ('field', 'box', 'text')),
    label              TEXT,                  -- the words around it, for checking
    PRIMARY KEY (posting_id, position),
    CHECK (low > 0 AND low <= high)
);

CREATE INDEX posting_salaries_country_idx ON posting_salaries (country_code);
