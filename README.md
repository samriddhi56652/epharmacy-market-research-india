# E-Pharmacy Market & Competitor Research Study (India)

> Work in progress. Findings, method and reproduction steps will be added as the pipeline is built.

**Business question:** Where and when is demand for online and generic medicines growing in India, how visible is Truemeds versus competitors, and what should marketing do about it?

**Pipeline:** public data (Google Trends, Jan Aushadhi price list, Kaggle medicines dataset) → raw → clean → marts in BigQuery → Tableau Public dashboard and a short slide deck.

## Honesty rules
- Google Trends gives **relative** interest (0–100), normalised per query and sampled. It is not search volume, sales or market share.
- Price comparisons use listed prices (MRP) and match only on the same salt, strength and dosage form. They are not medical advice; substitution decisions belong to doctors and pharmacists.
- Recommendations are hypotheses to test, not claims about Truemeds' internal performance.
