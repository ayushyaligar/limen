-- 0009: how much experience the ad asks for (experience in pipelines/common/signals.py):
-- 'entry' = first job or at most 1 year, 'early' = up to 2 years. NULL = doesn't say.
-- IF NOT EXISTS: for a short time this column was part of 0008.
ALTER TABLE job_postings
    ADD COLUMN IF NOT EXISTS experience TEXT
    CHECK (experience IN ('entry', 'early', 'experienced'));
