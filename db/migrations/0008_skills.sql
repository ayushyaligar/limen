-- 0008: the skills each job ad asks for (pipelines/common/skills.py). Behind the
-- skill gap page.

-- Copied from pipelines/common/skills.txt on every load. Edit the file, not this table.
CREATE TABLE skills (
    id        SERIAL  PRIMARY KEY,
    name      TEXT    NOT NULL UNIQUE,
    category  TEXT    NOT NULL,
    is_topic  BOOLEAN NOT NULL   -- broad ("Distributed systems"), not a tool ("Docker")
);

CREATE TABLE posting_skills (
    posting_id  BIGINT   NOT NULL REFERENCES job_postings (id) ON DELETE CASCADE,
    skill_id    INTEGER  NOT NULL REFERENCES skills (id) ON DELETE CASCADE,
    -- Tools with the same number are alternatives: "Python, Java or Go" is one
    -- requirement, met by any of them. NULL = a topic, or already covered by another one.
    requirement SMALLINT,
    words       TEXT     NOT NULL,  -- what the ad says, so a wrong match can be explained
    PRIMARY KEY (posting_id, skill_id)
);
CREATE INDEX posting_skills_skill_idx ON posting_skills (skill_id);

-- What kind of tech job, from the title (role_of in pipelines/common/roles.py). The
-- same names as salary_predictions.role. NULL = not a tech job, or not loaded since.
ALTER TABLE job_postings ADD COLUMN role TEXT;

-- How much experience the ad asks for (experience in pipelines/common/signals.py):
-- 'entry' = first job or at most 1 year, 'early' = up to 2 years. NULL = doesn't say.
ALTER TABLE job_postings
    ADD COLUMN experience TEXT CHECK (experience IN ('entry', 'early', 'experienced'));
