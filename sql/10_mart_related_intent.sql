-- Q6 · Why people search: related queries (top and rising) bucketed by intent with keyword rules.
-- Rules are checked in order; the first match wins. mentions_competitor is a separate flag so a
-- query like "pharmeasy coupon" counts as price AND is flagged as naming a competitor.
-- top_weight sums TOP-list values (0-100, relative popularity); rising rows are counted only.
CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_related_intent_items` AS
SELECT r.source_file, d.label AS source_term, r.list_type, r.rank, r.item, r.value, r.is_breakout,
  CASE
    WHEN REGEXP_CONTAINS(r.item, r'course|registration|council|admission|\bform\b|renewal|pdf editor|edit pdf|chatgpt|project') THEN 'off-topic'
    WHEN REGEXP_CONTAINS(r.item, r'coupon|discount|offer|cheap|price|cost|free|code|sale') THEN 'price'
    WHEN REGEXP_CONTAINS(r.item, r'customer care|login|contact|number') THEN 'support'
    WHEN REGEXP_CONTAINS(r.item, r'instant|minute|\bmin\b|same day|fast|quick|zepto|blinkit|instamart|rapidus|farmako') THEN 'speed'
    WHEN REGEXP_CONTAINS(r.item, r'review|safe|fake|genuine|quality|side effect|legit|meaning|what is|difference|kya|best|information|ethical|branded') THEN 'trust & understanding'
    WHEN REGEXP_CONTAINS(r.item, r'list|protein|face wash|sunscreen|minoxidil|glutathione|shampoo|chyawanprash|salicylic|ketoconazole|metformin|zerodol|diabetes|bp medicine|fever|allergy|homeopath|ayurved') THEN 'product range'
    WHEN REGEXP_CONTAINS(r.item, r'pharmeasy|netmeds|1 ?mg|apollo|medplus|flipkart|zeelab|platinum|phable|dava india') THEN 'competitor'
    WHEN REGEXP_CONTAINS(r.item, r'deliver|near me|app|order|home|store|shop|kendra|online|buy|closest') THEN 'convenience'
    ELSE 'other'
  END AS intent,
  REGEXP_CONTAINS(r.item, r'pharmeasy|netmeds|1 ?mg|apollo|medplus|flipkart|zeelab|platinum|phable|dava india') AS mentions_competitor
FROM `{project}.pharma_clean.trends_related` r
JOIN `{project}.pharma_marts.dim_term` d USING (query_id, term)
WHERE r.item_type = 'query';

CREATE OR REPLACE TABLE `{project}.pharma_marts.mart_related_intent` AS
SELECT source_term, intent,
  COUNT(*) AS queries,
  COUNTIF(list_type = 'top') AS top_queries,
  COUNTIF(list_type = 'rising') AS rising_queries,
  COUNTIF(is_breakout) AS breakout_queries,
  SUM(IF(list_type = 'top', value, 0)) AS top_weight,
  ROUND(100 * SUM(IF(list_type = 'top', value, 0))
        / SUM(SUM(IF(list_type = 'top', value, 0))) OVER (PARTITION BY source_term), 1) AS top_weight_pct,
  STRING_AGG(DISTINCT item, '; ' ORDER BY item LIMIT 6) AS examples   -- ordered, so reruns match
FROM `{project}.pharma_marts.mart_related_intent_items`
GROUP BY 1, 2;
