-- Q4 by state · F1 compared breakdown: each brand's % share of the five brands' searches in each
-- state (Trends gives these shares directly). Ranks Truemeds' share across states and names the
-- leading brand per state. States with any blank share are left out (too little volume).
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_state_share` AS
WITH s AS (
  SELECT r.region AS state, d.label, r.value AS share_pct, r.is_blank
  FROM `{project}.pharma_clean.trends_region` r
  JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
  WHERE r.query_id = 'F1'
),
complete AS (SELECT state FROM s GROUP BY state HAVING COUNTIF(is_blank) = 0),
wide AS (
  SELECT state,
    MAX(IF(label = 'Truemeds', share_pct, NULL))    AS truemeds_pct,
    MAX(IF(label = 'PharmEasy', share_pct, NULL))   AS pharmeasy_pct,
    MAX(IF(label = 'Tata 1mg', share_pct, NULL))    AS tata1mg_pct,
    MAX(IF(label = 'Netmeds', share_pct, NULL))     AS netmeds_pct,
    MAX(IF(label = 'Apollo 24|7', share_pct, NULL)) AS apollo_pct,
    ARRAY_AGG(label ORDER BY share_pct DESC LIMIT 1)[OFFSET(0)] AS leader
  FROM s JOIN complete USING (state)
  GROUP BY state
)
SELECT *, RANK() OVER (ORDER BY truemeds_pct DESC) AS truemeds_rank
FROM wide;
