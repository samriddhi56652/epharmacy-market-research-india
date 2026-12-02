-- Q5 · Each Jan Aushadhi generic vs the branded medicines that are the SAME medicine:
-- same salts + same strengths (salt_key), same form, same release type, price per tablet/capsule.
-- Branded = not discontinued (Kaggle A-Z list, prices ~Nov 2022); Jan Aushadhi MRP list (Dec 2026).
-- Branded prices have likely risen since 2022, so savings here are, if anything, understated.
-- is_robust = at least 3 brands to compare against (a median of 1-2 brands is fragile).
-- is_headline = robust AND a single-salt medicine. Kaggle keeps at most 2 salts per brand, so a
-- 3-salt brand can look like a 2-salt one (e.g. "Zerodol-SP" shows only aceclofenac + paracetamol).
-- Single-salt brands can't be affected, so headline numbers use single-salt medicines only.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_price_match` AS
WITH pairs AS (
  SELECT g.drug_code, b.brand_name, b.manufacturer, b.price_per_unit,
         PERCENTILE_CONT(b.price_per_unit, 0.5) OVER (PARTITION BY g.drug_code) AS branded_median
  FROM `{project}.pharma_clean.prices_jan_aushadhi` g
  JOIN `{project}.pharma_clean.prices_branded` b USING (salt_key, form, release)
),
brands AS (
  SELECT drug_code,
    COUNT(*) AS n_brands,
    COUNT(DISTINCT manufacturer) AS n_manufacturers,
    ANY_VALUE(branded_median) AS branded_median,
    MIN(price_per_unit) AS branded_min,
    MAX(price_per_unit) AS branded_max,
    -- three brands priced closest to the median, as readable examples
    STRING_AGG(brand_name, '; ' ORDER BY ABS(price_per_unit - branded_median), brand_name LIMIT 3) AS example_brands
  FROM pairs GROUP BY drug_code
)
SELECT g.drug_code, g.generic_name, g.group_name AS therapy_area, g.form, g.release, g.n_salts, g.salt_key,
  g.unit_size, g.mrp, ROUND(g.price_per_unit, 2) AS generic_per_unit,
  b.n_brands IS NOT NULL AS matched,
  b.n_brands, b.n_manufacturers,
  ROUND(b.branded_median, 2) AS branded_median_per_unit,
  ROUND(b.branded_min, 2) AS branded_min_per_unit,
  ROUND(b.branded_max, 2) AS branded_max_per_unit,
  ROUND(100 * (1 - g.price_per_unit / b.branded_median), 1) AS savings_vs_median_pct,
  ROUND(100 * (1 - g.price_per_unit / b.branded_min), 1)    AS savings_vs_cheapest_pct,
  COALESCE(b.n_brands >= 3, FALSE) AS is_robust,
  COALESCE(b.n_brands >= 3, FALSE) AND g.n_salts = 1 AS is_headline,
  b.example_brands
FROM `{project}.pharma_clean.prices_jan_aushadhi` g
LEFT JOIN brands b USING (drug_code);
