-- 0007: what an ad says that decides whether an international student can take the
-- job (pipelines/common/signals.py). Behind the "before you choose" notes.
ALTER TABLE job_postings
    ADD COLUMN is_entry_level BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN visa           TEXT CHECK (visa IN ('yes', 'no')),  -- NULL = doesn't say
    ADD COLUMN visa_country   CHAR(2),   -- offer limited to this country
    ADD COLUMN is_restricted  BOOLEAN NOT NULL DEFAULT false,  -- citizenship or clearance
    ADD COLUMN is_course_ad   BOOLEAN NOT NULL DEFAULT false;  -- a paid course, not a job
