-- Q3 · Seasonality. For each term and full year (2022-2025): monthly average interest divided by
-- that year's average month, x100 (100 = a normal month; 130 = 30% above normal). Indexing within
-- each year removes the long-term trend; then the index is averaged across years.
-- index_2023_2025 leaves out 2022, whose January-February was inflated by Omicron.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_seasonality` AS
WITH monthly AS (
  SELECT d.query_id, d.label, d.term_group,
         EXTRACT(YEAR FROM t.week) AS year, EXTRACT(MONTH FROM t.week) AS month,
         AVG(t.value) AS avg_interest
  FROM `{project}.pharma_clean.trends_timeline` t
  JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
  WHERE d.query_id IN ('F2', 'F3', 'F4') AND NOT t.is_partial
    AND EXTRACT(YEAR FROM t.week) BETWEEN 2022 AND 2025
  GROUP BY 1, 2, 3, 4, 5
),
indexed AS (
  SELECT *, 100 * avg_interest / NULLIF(AVG(avg_interest) OVER (PARTITION BY query_id, label, year), 0) AS idx
  FROM monthly
),
summary AS (
  SELECT query_id, label, term_group, month,
    ROUND(AVG(idx), 1) AS index_2022_2025,
    ROUND(AVG(IF(year >= 2023, idx, NULL)), 1) AS index_2023_2025
  FROM indexed GROUP BY 1, 2, 3, 4
)
SELECT *,
  FORMAT_DATE('%b', DATE(2000, month, 1)) AS month_name,
  RANK() OVER (PARTITION BY query_id, label ORDER BY index_2023_2025 DESC) AS month_rank
FROM summary;
