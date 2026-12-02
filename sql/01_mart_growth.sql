-- Q1 · Demand trend: average weekly interest per term per calendar year, and year-on-year change.
-- Complete weeks only (the last, partial week is dropped). Year-on-year is shown only when both
-- years have a full year of weeks (52+), so 2021 (10 weeks) and 2026 (year to date) get none.
-- avg_ex_omicron leaves out the Omicron wave (weeks 2021-12-19 to 2022-02-27), which inflated
-- early-2022 searches for online pharmacies.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_growth` AS
WITH yearly AS (
  SELECT d.query_id, d.label, d.term_group,
         EXTRACT(YEAR FROM t.week) AS year,
         COUNT(*) AS weeks,
         -- NUMERIC = exact decimal maths, so a value like 79.875 always rounds the same way
         ROUND(AVG(CAST(t.value AS NUMERIC)), 2) AS avg_interest,
         ROUND(AVG(IF(t.week BETWEEN '2021-12-19' AND '2022-02-27', NULL, CAST(t.value AS NUMERIC))), 2) AS avg_ex_omicron
  FROM `{project}.pharma_clean.trends_timeline` t
  JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
  WHERE d.in_use AND NOT t.is_partial
  GROUP BY 1, 2, 3, 4
)
SELECT *,
  IF(weeks >= 52 AND LAG(weeks) OVER w >= 52,
     ROUND(100 * (avg_interest / NULLIF(LAG(avg_interest) OVER w, 0) - 1), 1), NULL) AS yoy_pct,
  IF(weeks >= 52 AND LAG(weeks) OVER w >= 52,
     ROUND(100 * (avg_ex_omicron / NULLIF(LAG(avg_ex_omicron) OVER w, 0) - 1), 1), NULL) AS yoy_pct_ex_omicron
FROM yearly
WINDOW w AS (PARTITION BY query_id, label ORDER BY year);
