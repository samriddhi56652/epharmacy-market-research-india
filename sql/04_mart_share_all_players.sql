-- Q4 · All seven players on one scale. F1 and F7 are separate Trends searches, each scaled 0-100
-- on its own. Both contain the identical Truemeds term, so Truemeds is the anchor:
--   scale = Truemeds interest in F1 / Truemeds interest in F7 (same period)
-- and each F7 challenger's interest x scale puts it on the F1 scale.
-- Caveat: F1 Truemeds values are small early on (low precision), so 2022 is the least reliable.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_share_all_players` AS
WITH s AS (SELECT * FROM `{project}.pharma_marts.mart_share_of_search`),
anchor AS (
  SELECT f1.period, f1.interest / NULLIF(f7.interest, 0) AS scale
  FROM s f1 JOIN s f7 USING (period, label)
  WHERE f1.query_id = 'F1' AND f7.query_id = 'F7' AND label = 'Truemeds'
),
players AS (
  SELECT period, label, interest AS interest_f1_scale, 'F1' AS source FROM s WHERE query_id = 'F1'
  UNION ALL
  SELECT s.period, s.label, s.interest * a.scale, 'F7 x anchor'
  FROM s JOIN anchor a USING (period)
  WHERE s.query_id = 'F7' AND s.label != 'Truemeds'
)
SELECT p.period, p.label, p.source, ROUND(a.scale, 3) AS anchor_scale,
  ROUND(p.interest_f1_scale, 1) AS interest_f1_scale,
  ROUND(100 * p.interest_f1_scale / SUM(p.interest_f1_scale) OVER (PARTITION BY p.period), 1) AS share_pct,
  RANK() OVER (PARTITION BY p.period ORDER BY p.interest_f1_scale DESC) AS rank_in_period
FROM players p JOIN anchor a USING (period);
