-- Q5 · Savings by therapy area: headline matches only (single-salt, 3+ brands; see 11). Medians, so one odd product
-- can't swing an area. pct_cheaper_than_cheapest = how often the generic beats even the
-- cheapest brand (the toughest comparison).
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_savings_by_therapy` AS
WITH m AS (SELECT * FROM `{project}.pharma_marts.mart_price_match` WHERE is_headline),
all_robust AS (SELECT * FROM `{project}.pharma_marts.mart_price_match` WHERE is_robust),
med AS (
  SELECT DISTINCT therapy_area,
    PERCENTILE_CONT(savings_vs_median_pct, 0.5) OVER (PARTITION BY therapy_area)   AS median_savings_pct,
    PERCENTILE_CONT(savings_vs_cheapest_pct, 0.5) OVER (PARTITION BY therapy_area) AS median_savings_vs_cheapest_pct
  FROM m
)
SELECT therapy_area,
  COUNT(*) AS products_compared,
  SUM(n_brands) AS brand_prices_compared,
  ROUND(ANY_VALUE(med.median_savings_pct), 1) AS median_savings_pct,
  ROUND(ANY_VALUE(med.median_savings_vs_cheapest_pct), 1) AS median_savings_vs_cheapest_pct,
  ROUND(100 * COUNTIF(savings_vs_cheapest_pct > 0) / COUNT(*), 1) AS pct_cheaper_than_cheapest,
  COUNTIF(savings_vs_median_pct < 0) AS products_dearer_than_median_brand,
  RANK() OVER (ORDER BY ANY_VALUE(med.median_savings_pct) DESC) AS savings_rank
FROM m JOIN med USING (therapy_area)
GROUP BY therapy_area
UNION ALL
SELECT 'All therapy areas', COUNT(*), SUM(n_brands),
  ROUND(ANY_VALUE(a.p50), 1), ROUND(ANY_VALUE(a.p50c), 1),
  ROUND(100 * COUNTIF(savings_vs_cheapest_pct > 0) / COUNT(*), 1),
  COUNTIF(savings_vs_median_pct < 0), NULL
FROM m CROSS JOIN (
  SELECT DISTINCT PERCENTILE_CONT(savings_vs_median_pct, 0.5) OVER () AS p50,
                  PERCENTILE_CONT(savings_vs_cheapest_pct, 0.5) OVER () AS p50c FROM m) a
UNION ALL
SELECT 'All areas incl. 2-salt combos (less reliable)', COUNT(*), SUM(n_brands),
  ROUND(ANY_VALUE(a.p50), 1), ROUND(ANY_VALUE(a.p50c), 1),
  ROUND(100 * COUNTIF(savings_vs_cheapest_pct > 0) / COUNT(*), 1),
  COUNTIF(savings_vs_median_pct < 0), NULL
FROM all_robust CROSS JOIN (
  SELECT DISTINCT PERCENTILE_CONT(savings_vs_median_pct, 0.5) OVER () AS p50,
                  PERCENTILE_CONT(savings_vs_cheapest_pct, 0.5) OVER () AS p50c FROM all_robust) a;
