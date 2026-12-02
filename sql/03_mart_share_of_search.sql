-- Q4 · Share of search: each brand's share of the total search interest in its comparison,
-- per period. F1 = the five established e-pharmacies; F7 = Truemeds vs two challengers.
-- Share of search is a brand-awareness signal (Les Binet / IPA), not market share.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_share_of_search` AS
WITH base AS (
  SELECT d.query_id, d.label, t.week, t.value,
         ROW_NUMBER() OVER (PARTITION BY t.query_id, t.term ORDER BY t.week DESC) AS weeks_back
  FROM `{project}.pharma_clean.trends_timeline` t
  JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
  WHERE d.query_id IN ('F1', 'F7') AND NOT t.is_partial
),
periods AS (
  SELECT query_id, label, value,
         IF(EXTRACT(YEAR FROM week) = 2026, '2026 YTD', CAST(EXTRACT(YEAR FROM week) AS STRING)) AS period
  FROM base WHERE EXTRACT(YEAR FROM week) >= 2022
  UNION ALL SELECT query_id, label, value, 'Last 52 weeks' FROM base WHERE weeks_back <= 52
  UNION ALL SELECT query_id, label, value, 'All weeks' FROM base
),
summed AS (
  SELECT query_id, period, label, SUM(value) AS interest, COUNT(*) AS weeks
  FROM periods GROUP BY 1, 2, 3
)
SELECT query_id, period, label, weeks, interest,
  ROUND(100 * interest / SUM(interest) OVER (PARTITION BY query_id, period), 1) AS share_pct,
  RANK() OVER (PARTITION BY query_id, period ORDER BY interest DESC) AS rank_in_period
FROM summed;
