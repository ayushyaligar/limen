-- 0006: what the app shows for pay. Rebuilt every night by
-- `python -m ml.training.publish`, all rows in one transaction.
CREATE TABLE salary_predictions (
    country_code  CHAR(2)  NOT NULL,
    scope         TEXT     NOT NULL CHECK (scope IN ('tracked', 'market')),
    role          TEXT     NOT NULL,
    level         TEXT     NOT NULL,
    -- Annual base pay. Half of real jobs at companies the model had never seen
    -- fell between p25 and p75.
    p25_ppp       NUMERIC  NOT NULL,
    p50_ppp       NUMERIC  NOT NULL,
    p75_ppp       NUMERIC  NOT NULL,
    p25_local     NUMERIC  NOT NULL,
    p50_local     NUMERIC  NOT NULL,
    p75_local     NUMERIC  NOT NULL,
    currency      CHAR(3)  NOT NULL,
    similar_jobs  INTEGER  NOT NULL,   -- real salaries behind this exact role and level
    country_jobs  INTEGER  NOT NULL,   -- real salaries in this country and scope
    companies     INTEGER  NOT NULL,
    model_version TEXT     NOT NULL,
    computed_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (country_code, scope, role, level),
    CHECK (p25_ppp <= p50_ppp AND p50_ppp <= p75_ppp)
);
