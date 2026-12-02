-- Step 5 · Lookup of every Trends search term: short label, group, and whether to use it.
-- F6 is superseded by F7 (a MedPlus spike in Dec 2021 squashed the other terms in F6).
CREATE OR REPLACE TABLE `{project}.pharma_marts.dim_term` AS
SELECT * FROM UNNEST([
  STRUCT('F1' AS query_id, 'truemeds + true meds + trumeds' AS term, 'Truemeds' AS label, 'brand' AS term_group, TRUE AS in_use),
  ('F1', 'pharmeasy + pharm easy',          'PharmEasy',         'brand',      TRUE),
  ('F1', '1mg + tata1mg',                   'Tata 1mg',          'brand',      TRUE),
  ('F1', 'netmeds',                         'Netmeds',           'brand',      TRUE),
  ('F1', 'apollo pharmacy + apollo 24 7',   'Apollo 24|7',       'brand',      TRUE),
  ('F2', 'online pharmacy',                 'online pharmacy',   'demand',     TRUE),
  ('F2', 'medicine delivery',               'medicine delivery', 'demand',     TRUE),
  ('F2', 'generic medicine',                'generic medicine',  'demand',     TRUE),
  ('F2', 'jan aushadhi',                    'jan aushadhi',      'demand',     TRUE),
  ('F2', 'online medicine',                 'online medicine',   'demand',     TRUE),
  ('F3', 'dengue',                          'dengue',            'illness',    TRUE),
  ('F3', 'malaria',                         'malaria',           'illness',    TRUE),
  ('F3', 'cough',                           'cough',             'illness',    TRUE),
  ('F3', 'loose motion',                    'loose motion',      'illness',    TRUE),
  ('F4', 'medicine discount',               'medicine discount', 'intent',     TRUE),
  ('F4', 'medicine substitute',             'medicine substitute','intent',    TRUE),
  ('F5', 'truemeds + true meds + trumeds',  'Truemeds',          'brand_solo', TRUE),
  ('F6', 'truemeds + true meds + trumeds',  'Truemeds',          'challenger', FALSE),
  ('F6', 'flipkart health',                 'Flipkart Health+',  'challenger', FALSE),
  ('F6', 'medplus',                         'MedPlus',           'challenger', FALSE),
  ('F6', 'zeelab',                          'Zeelab',            'challenger', FALSE),
  ('F6', 'platinum rx + platinumrx',        'PlatinumRx',        'challenger', FALSE),
  ('F7', 'truemeds + true meds + trumeds',  'Truemeds',          'challenger', TRUE),
  ('F7', 'flipkart health',                 'Flipkart Health+',  'challenger', TRUE),
  ('F7', 'zeelab',                          'Zeelab',            'challenger', TRUE)
]);
