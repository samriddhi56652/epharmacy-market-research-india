-- Q5 · Illustrative monthly basket for a typical chronic patient (diabetes + blood pressure +
-- cholesterol). Common doses used only to illustrate cost; NOT dosing advice.
--   Metformin 500mg plain tablet, twice a day  -> 60 a month
--   Telmisartan 40mg tablet, once a day        -> 30 a month
--   Atorvastatin 10mg tablet, once a day       -> 30 a month
-- If Jan Aushadhi lists the same medicine in more than one pack, the lowest per-tablet MRP is used.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_rupee_basket` AS
WITH basket AS (
  SELECT * FROM UNNEST([
    STRUCT(1 AS item_order, 'Diabetes' AS condition, 'metformin 500mg' AS salt_key, 60 AS tablets_per_month),
    (2, 'Blood pressure', 'telmisartan 40mg', 30),
    (3, 'Cholesterol', 'atorvastatin 10mg', 30)
  ])
),
item AS (
  SELECT b.item_order, b.condition, b.salt_key, b.tablets_per_month,
    MIN(m.generic_per_unit) AS generic_per_unit,
    ARRAY_AGG(m.branded_median_per_unit ORDER BY m.generic_per_unit LIMIT 1)[OFFSET(0)] AS branded_median_per_unit,
    ARRAY_AGG(m.branded_min_per_unit ORDER BY m.generic_per_unit LIMIT 1)[OFFSET(0)] AS branded_min_per_unit,
    ARRAY_AGG(m.n_brands ORDER BY m.generic_per_unit LIMIT 1)[OFFSET(0)] AS n_brands
  FROM basket b
  JOIN `{project}.pharma_marts.mart_price_match` m
    ON m.salt_key = b.salt_key AND m.form = 'tablet' AND m.release = 'plain' AND m.is_headline
  GROUP BY 1, 2, 3, 4
),
priced AS (
  SELECT *,
    ROUND(generic_per_unit * tablets_per_month, 0) AS generic_month_rs,
    ROUND(branded_median_per_unit * tablets_per_month, 0) AS branded_month_rs,
    ROUND(branded_min_per_unit * tablets_per_month, 0) AS cheapest_brand_month_rs
  FROM item
)
SELECT item_order, condition, salt_key, tablets_per_month, n_brands, generic_per_unit,
  branded_median_per_unit, branded_min_per_unit, generic_month_rs, branded_month_rs, cheapest_brand_month_rs,
  branded_month_rs - generic_month_rs AS saving_month_rs,
  ROUND(100 * (1 - generic_month_rs / branded_month_rs), 1) AS saving_pct
FROM priced
UNION ALL
SELECT 99, 'Total basket', 'all three', SUM(tablets_per_month), NULL, NULL, NULL, NULL,
  SUM(generic_month_rs), SUM(branded_month_rs), SUM(cheapest_brand_month_rs),
  SUM(branded_month_rs) - SUM(generic_month_rs),
  ROUND(100 * (1 - SUM(generic_month_rs) / SUM(branded_month_rs)), 1)
FROM priced;
