-- Q4 · Truemeds vs each challenger, week by week (F7): how often the challenger is ahead,
-- and median weekly interest. Medians resist one-off spikes better than averages.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_head_to_head` AS
WITH wide AS (
  SELECT t.week,
         MAX(IF(d.label = 'Truemeds', t.value, NULL))         AS truemeds,
         MAX(IF(d.label = 'Zeelab', t.value, NULL))           AS zeelab,
         MAX(IF(d.label = 'Flipkart Health+', t.value, NULL)) AS flipkart
  FROM `{project}.pharma_clean.trends_timeline` t
  JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
  WHERE t.query_id = 'F7' AND NOT t.is_partial
  GROUP BY t.week
),
numbered AS (SELECT *, ROW_NUMBER() OVER (ORDER BY week DESC) AS weeks_back FROM wide),
periods AS (
  SELECT IF(EXTRACT(YEAR FROM week) = 2026, '2026 YTD', CAST(EXTRACT(YEAR FROM week) AS STRING)) AS period, *
  FROM numbered WHERE EXTRACT(YEAR FROM week) >= 2022
  UNION ALL SELECT 'Last 52 weeks', * FROM numbered WHERE weeks_back <= 52
),
long AS (
  SELECT period, 'Zeelab' AS challenger, truemeds, zeelab AS rival FROM periods
  UNION ALL SELECT period, 'Flipkart Health+', truemeds, flipkart FROM periods
),
medians AS (
  SELECT DISTINCT period, challenger,
    PERCENTILE_CONT(truemeds, 0.5) OVER (PARTITION BY period, challenger) AS median_truemeds,
    PERCENTILE_CONT(rival, 0.5)    OVER (PARTITION BY period, challenger) AS median_challenger
  FROM long
)
SELECT period, challenger, COUNT(*) AS weeks,
  COUNTIF(rival > truemeds) AS weeks_challenger_ahead,
  ROUND(100 * COUNTIF(rival > truemeds) / COUNT(*), 1) AS pct_weeks_challenger_ahead,
  ANY_VALUE(m.median_truemeds) AS median_truemeds,
  ANY_VALUE(m.median_challenger) AS median_challenger
FROM long JOIN medians m USING (period, challenger)
GROUP BY 1, 2;
