-- Q3 · Lead time: do illness searches (F3) rise before medicine-buying searches (F2, F4)?
-- 1) Detrend every weekly series: value minus its centred 53-week moving average (weeks with a
--    full 53-week window only), leaving just the seasonal / short-term movement.
-- 2) Correlate illness(week) with demand(week + lag) for lags 0-8 weeks.
--    Best lag > 0 = illness searches peak that many weeks BEFORE demand searches.
-- F2/F3/F4 are separate Trends searches; correlation ignores scale, so that is fine.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_lead_lag` AS
WITH series AS (
  SELECT d.label, d.term_group, t.week, t.value,
         AVG(t.value) OVER w AS trend, COUNT(*) OVER w AS window_weeks
  FROM `{project}.pharma_clean.trends_timeline` t
  JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
  WHERE d.query_id IN ('F2', 'F3', 'F4') AND NOT t.is_partial
  WINDOW w AS (PARTITION BY t.query_id, t.term ORDER BY t.week ROWS BETWEEN 26 PRECEDING AND 26 FOLLOWING)
),
detrended AS (SELECT label, term_group, week, value - trend AS resid FROM series WHERE window_weeks = 53),
pairs AS (
  SELECT i.label AS illness, m.label AS demand_term, lag AS lag_weeks,
         CORR(i.resid, m.resid) AS correlation, COUNT(*) AS weeks
  FROM detrended i
  CROSS JOIN UNNEST(GENERATE_ARRAY(0, 8)) AS lag
  JOIN detrended m ON m.week = DATE_ADD(i.week, INTERVAL lag * 7 DAY)
  WHERE i.term_group = 'illness' AND m.term_group IN ('demand', 'intent')
  GROUP BY 1, 2, 3
)
SELECT illness, demand_term, lag_weeks, ROUND(correlation, 3) AS correlation, weeks,
  ROW_NUMBER() OVER (PARTITION BY illness, demand_term ORDER BY correlation DESC) = 1 AS is_best_lag
FROM pairs;
