-- Q2 · White-space states: strong interest in buying medicines online / generics, weak Truemeds
-- visibility. Both inputs are Trends "interest by subregion" indices (0-100, 100 = the state where
-- the term is the largest share of all its searches), so they compare states fairly regardless of
-- population.
--   demand_index   = average of the five F2 demand-term indices (states with all five reported)
--   truemeds_index = F5 Truemeds index (Truemeds searched on its own)
--   gap            = demand_index - truemeds_index; bigger = more untapped demand
-- quadrant uses the medians across states as the cut-offs.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_white_space` AS
WITH demand AS (
  SELECT region AS state, AVG(value) AS demand_index, COUNT(*) AS demand_terms,
    MAX(IF(term = 'online pharmacy', value, NULL))   AS online_pharmacy,
    MAX(IF(term = 'medicine delivery', value, NULL)) AS medicine_delivery,
    MAX(IF(term = 'generic medicine', value, NULL))  AS generic_medicine,
    MAX(IF(term = 'jan aushadhi', value, NULL))      AS jan_aushadhi,
    MAX(IF(term = 'online medicine', value, NULL))   AS online_medicine
  FROM `{project}.pharma_clean.trends_region`
  WHERE query_id = 'F2' AND NOT is_blank
  GROUP BY region HAVING COUNT(*) = 5
),
tm AS (
  SELECT region AS state, value AS truemeds_index
  FROM `{project}.pharma_clean.trends_region`
  WHERE query_id = 'F5' AND NOT is_blank
),
joined AS (
  SELECT d.*, tm.truemeds_index, ss.truemeds_pct AS truemeds_share_f1, ss.leader AS f1_leader,
         ROUND(d.demand_index - tm.truemeds_index, 1) AS gap
  FROM demand d
  JOIN tm USING (state)
  LEFT JOIN `{project}.pharma_marts.mart_state_share` ss USING (state)
),
cuts AS (
  SELECT DISTINCT PERCENTILE_CONT(demand_index, 0.5) OVER () AS demand_median,
                  PERCENTILE_CONT(truemeds_index, 0.5) OVER () AS truemeds_median
  FROM joined
)
SELECT j.* REPLACE (ROUND(j.demand_index, 1) AS demand_index),
  CASE
    WHEN j.demand_index >= c.demand_median AND j.truemeds_index <  c.truemeds_median THEN 'White space: high demand, low Truemeds'
    WHEN j.demand_index >= c.demand_median AND j.truemeds_index >= c.truemeds_median THEN 'Stronghold: high demand, high Truemeds'
    WHEN j.demand_index <  c.demand_median AND j.truemeds_index >= c.truemeds_median THEN 'Over-indexed: low demand, high Truemeds'
    ELSE 'Low priority: low demand, low Truemeds'
  END AS quadrant,
  RANK() OVER (ORDER BY j.gap DESC) AS gap_rank
FROM joined j CROSS JOIN cuts c;
