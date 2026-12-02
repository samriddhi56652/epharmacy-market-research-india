-- Q1 · Last 52 complete weeks vs the 52 weeks before them, per term.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_trailing_growth` AS
WITH ranked AS (
  SELECT d.query_id, d.label, d.term_group, t.week, CAST(t.value AS NUMERIC) AS value,
         ROW_NUMBER() OVER (PARTITION BY t.query_id, t.term ORDER BY t.week DESC) AS weeks_back
  FROM `{project}.pharma_clean.trends_timeline` t
  JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
  WHERE d.in_use AND NOT t.is_partial
)
SELECT query_id, label, term_group,
  MIN(IF(weeks_back <= 52, week, NULL))  AS last52_start,
  MAX(IF(weeks_back <= 52, week, NULL))  AS last52_end,
  ROUND(AVG(IF(weeks_back <= 52, value, NULL)), 2)             AS avg_last52,
  ROUND(AVG(IF(weeks_back BETWEEN 53 AND 104, value, NULL)), 2) AS avg_prev52,
  ROUND(100 * (AVG(IF(weeks_back <= 52, value, NULL))
             / NULLIF(AVG(IF(weeks_back BETWEEN 53 AND 104, value, NULL)), 0) - 1), 1) AS change_pct
FROM ranked
GROUP BY 1, 2, 3;
