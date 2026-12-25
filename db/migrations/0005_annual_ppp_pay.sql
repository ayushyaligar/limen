-- 0005: comparable pay (Phase 2, normalisation).

-- How many units of local currency buy what 1 US dollar buys in the US
-- (World Bank PA.NUS.PRVT.PP, household consumption). Filled by
-- `python -m pipelines.ppp`. Every year is kept; the view uses the latest.
CREATE TABLE ppp_factors (
    country_code CHAR(2)     NOT NULL,
    year         SMALLINT    NOT NULL,
    factor       NUMERIC     NOT NULL CHECK (factor > 0),
    fetched_at   TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (country_code, year)
);

-- One row per posting and country: yearly base pay, local and in PPP dollars.
--   * Base pay only; on-target earnings are left out.
--   * Several ranges (US pay zones) are averaged, so a job counts once however
--     many zones it lists. Per-zone numbers stay in posting_salaries.
--   * Hours and days assume full time: 40 h x 52 weeks, 260 working days.
-- A view, not a table: it can never be out of date with the rows below it.
CREATE VIEW posting_annual_pay AS
WITH yearly AS (
    SELECT posting_id, country_code, currency, period, period_is_inferred,
           low * m.per_year AS low, high * m.per_year AS high
    FROM posting_salaries
    JOIN (VALUES ('year', 1), ('month', 12), ('day', 260), ('hour', 2080))
         AS m (period, per_year) USING (period)
    WHERE kind = 'base' AND country_code IS NOT NULL
),
per_posting AS (
    SELECT posting_id, country_code, min(currency) AS currency,
           avg(low) AS low, avg(high) AS high, avg((low + high) / 2) AS mid,
           count(*) AS ranges,
           bool_or(period <> 'year') AS was_annualised,
           bool_or(period_is_inferred) AS period_is_inferred
    FROM yearly
    GROUP BY posting_id, country_code
),
latest_ppp AS (
    SELECT DISTINCT ON (country_code) country_code, year, factor
    FROM ppp_factors
    ORDER BY country_code, year DESC
)
SELECT p.*,
       p.low / f.factor AS low_ppp, p.high / f.factor AS high_ppp, p.mid / f.factor AS mid_ppp,
       f.year AS ppp_year          -- the *_ppp columns are NULL if we have no factor
FROM per_posting p
LEFT JOIN latest_ppp f USING (country_code);
