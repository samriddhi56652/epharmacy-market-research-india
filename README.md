# E-Pharmacy Market & Competitor Research Study (India)

**Business question:** where and when is demand for online and generic medicines growing in India, how visible is Truemeds versus its competitors, and what should marketing do about it?

An end-to-end market-research project on public data. Google Trends and two medicine price lists are run through a reproducible Python + BigQuery SQL pipeline (raw → clean → marts), with automated data-quality checks at every layer. Every number below traces to a table in [`data/marts/`](data/marts).

> **Status:** analysis complete and checked. **Slide deck:** [PDF](deck/epharmacy_market_study.pdf) · [PowerPoint](deck/epharmacy_market_study.pptx) · [number trace](deck/TRACE.md). **Dashboard (Tableau Public): in progress.**
>
> Independent study using public data only. Not affiliated with, or endorsed by, Truemeds or any company named here; brand names are used only to describe search and price data.

---

## Key findings

Google Trends numbers are **relative search interest**, not sales or market share (see [Caveats](#caveats)). "Last 52 weeks" = 26 Oct 2025 – 18 Oct 2026.

| # | Question | Finding | Number | Table |
|---|---|---|---|---|
| Q1 | Is demand growing? | Searches for **"jan aushadhi"** (the government's generic-medicine scheme) nearly doubled | avg 19.6 (2022) → 37.4 (2025), **+91%**; last 52 weeks **+45%** vs the 52 before | `mart_growth`, `mart_trailing_growth` |
| Q1 | | "online pharmacy" and "online medicine" grew again after two down years; "generic medicine" itself is flat | 2025 vs 2024: **+15.3%** and **+9.9%**; "generic medicine" 13.0 (2022) → 12.4 (2025) | `mart_growth` |
| Q4 | How visible is Truemeds? | Truemeds' **share of search** among the five big e-pharmacies quadrupled | **1.7% (2022) → 6.9% (2025)**. Last 52 weeks: Tata 1mg 45.0%, Apollo 24\|7 32.2%, PharmEasy 9.1%, Netmeds 6.8% | `mart_share_of_search` |
| Q4 | | PharmEasy and Netmeds lost the most | PharmEasy 19.5% → 9.1%, Netmeds 17.9% → 7.3% (2022 → 2025) | `mart_share_of_search` |
| Q4 | | Challenger **Zeelab overtook Truemeds** in the last year, after trailing in every week of 2022–2024 | ahead in **35 of the last 52 weeks**; median weekly interest 72.5 vs 62.5 | `mart_head_to_head` |
| Q2 | Where is the white space? | **South India**: strong online/generic demand, weakest Truemeds visibility | Truemeds has 1–2% share of search in all five southern states + Puducherry (the bottom 6 of 35); biggest demand-vs-visibility gaps: **Telangana, Karnataka, Kerala** | `mart_state_share`, `mart_white_space` |
| Q3 | When to run campaigns? | Price-seeking peaks before the new year; illness seasons are predictable | "medicine discount" **133** in Nov and 122 in Dec (100 = normal month); dengue peaks in Sep (208); cough is above 130 in Dec, Jan and Feb | `mart_seasonality` |
| Q3 | Do illness searches give early warning? | **No.** They move in the *same* week as medicine-buying searches, so campaigns must be scheduled from the calendar, before the season | best lag = **0 weeks** for every strong pair (cough ↔ "medicine delivery", r = 0.46) | `mart_lead_lag` |
| Q6 | What do people want? | Delivery searches are about **speed** | **21 of 25** rising "medicine delivery" searches are about 10-minute delivery or quick-commerce apps | `mart_related_intent_items` |
| Q6 | | Generic-medicine searches show a **trust/understanding gap** | 13 of 43 related searches ask "what is generic medicine" or "generic vs branded" | `mart_related_intent` |
| Q5 | How much do generics save? | Jan Aushadhi generics cost about **two-thirds less** than the typical brand of the *same* medicine | median **67.2% cheaper** (683 medicines, 68,395 brand prices) | `mart_savings_by_therapy` |
| Q5 | | An illustrative chronic patient (diabetes + blood pressure + cholesterol) | **₹105 vs ₹465 a month**: ₹360/month, ₹4,320/year saved | `mart_rupee_basket` |
| Q5 | | But the *cheapest* brand often beats the generic. The bigger gap is between brands | cheapest brand is cheaper in **43.5%** of medicines; the typical brand costs **2.49×** the cheapest same-salt brand | `mart_price_match` |

### What this suggests for marketing (hypotheses to test, not conclusions)

1. **Southern push.** Test a regional-language savings campaign in Telangana, Karnataka and Kerala (high demand, low Truemeds visibility; led by Apollo 24|7 in Telangana and Tata 1mg in the other two) against matched control states.
2. **Calendar, not trigger.** Illness searches give no advance warning, so book campaigns ahead of the season: from early August for dengue, and from November for the cough season and the Nov–Dec discount peak.
3. **Explain generics, then prove the saving.** People search "what is" and "difference", not just "cheap". Lead with "same salt, same strength, lower price", backed by a ₹ figure.
4. **Don't fight on speed.** Quick commerce owns "medicine in 10 minutes". Position on savings for planned, repeat chronic refills.
5. **Track Zeelab.** Re-run the pipeline monthly as a share-of-search tracker.

---

## Data sources and credit

| Source | What | Licence / terms | Downloaded |
|---|---|---|---|
| [Google Trends](https://trends.google.com/) | 25 CSVs: India, past 5 years (weekly, 24 Oct 2021 – 25 Oct 2026), interest by state, related queries. Searches and settings in [`data/SOURCES.md`](data/SOURCES.md) | **Data source: Google Trends** | 2026-10-27, manually (no scraping libraries) |
| [Jan Aushadhi (PMBJP) Product & MRP list](https://janaushadhi.gov.in/product-portfolio/product-mrp-list) | 2,453 generic products with MRP and therapy group | Government public list | 2026-12-03 |
| [A-Z Medicine Dataset of India](https://www.kaggle.com/datasets/shudhanshusingh/az-medicine-dataset-of-india) by **Shudhanshu Singh** (Kaggle) | 253,973 branded medicines with price, pack and composition (prices as of Nov 2022) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Derived price tables in this repo are shared under the same licence | 2026-12-03 |

---

## Pipeline

```mermaid
flowchart LR
  A["Raw CSVs<br/>data/raw/"] -->|"load_trends.py<br/>load_prices.py"| B["BigQuery<br/>pharma_raw / pharma_clean"]
  B -->|"dq_trends.py<br/>15 checks"| B
  B -->|"build_marts.py<br/>sql/00–13"| C["BigQuery<br/>pharma_marts (15 tables)"]
  C -->|"export"| D["data/marts/*.csv"]
  D -->|"check_marts.py (10)<br/>check_prices.py (7)"| D
  D -->|"deck/build_deck.py"| F["Slide deck<br/>+ TRACE.md"]
  D --> E["Tableau Public<br/>(in progress)"]
```

| Layer | Script | What it does |
|---|---|---|
| Raw → clean (Trends) | [`src/load_trends.py`](src/load_trends.py) | Reshapes 25 wide Trends files into 3 long tables (7,595 rows) and handles `<1` values, "Breakout" and the partial last week. Row counts reconcile per file: file lines → pandas → BigQuery |
| Checks | [`src/dq_trends.py`](src/dq_trends.py) | 15 checks: 262 weeks per series with no gaps, every search peaks at 100, state shares sum to ~100%, related-query ranks are complete |
| Raw → clean (prices) | [`src/load_prices.py`](src/load_prices.py) | Parses salts, strengths, form (tablet / capsule / special) and release type (plain / modified) into one match key per product, plus price per tablet. Every raw row is either kept or excluded with a reason ([`prices_exclusions.csv`](data/clean/prices_exclusions.csv)) |
| Marts | [`src/build_marts.py`](src/build_marts.py) + [`sql/`](sql) | 15 BigQuery tables built with CTEs and window functions (`LAG`, `RANK`, `PERCENTILE_CONT`, moving averages, `CORR` at 0–8 week lags). Exports sorted CSVs, so a rebuild is byte-identical |
| Checks | [`src/check_marts.py`](src/check_marts.py), [`src/check_prices.py`](src/check_prices.py) | 17 checks: shares sum to 100, seasonality averages 100, the cross-search anchor is stable, an independent pandas re-match equals the SQL match, basket totals add up, and a manual 20-pair spot-check (20/20 confirmed) |

**Matching rule for prices:** a generic and a brand count as the same medicine only if they have the same salts **and** strengths **and** form **and** release type. Prices are compared per tablet, not per pack.

**Putting two Trends searches on one scale:** Trends scales each search to its own peak of 100. The five-brand search (F1) and the challenger search (F7) share the identical Truemeds term, which is used as an anchor. The conversion factor varies only 1.1% across years, so the two can be combined (`mart_share_all_players`).

---

## Caveats

- **Google Trends is relative interest (0–100), not search volume, sales or market share.** Each search is scaled to its own peak, and Google samples the data, so values shift slightly from day to day. All files were downloaded on the same day for this reason.
- **Share of search is an awareness signal, not market share.**
- **Low-volume terms are noisy.** Truemeds' values in the five-brand search are small in the early years, so 2022 shares are the least precise.
- **Brand prices are from Nov 2022; Jan Aushadhi prices are from Dec 2026.** Brand prices have likely risen since, so the savings are probably **understated**.
- **The cheapest brand beats the generic in 43.5% of medicines** (297 of 683). "Generics always save" is not true; the saving is large against the *typical* brand.
- **The Kaggle dataset keeps at most 2 ingredients per medicine,** so some 3-ingredient brands look like 2-ingredient ones. The headline savings therefore use **single-ingredient medicines only** (683), which can't be affected. Brands whose names reveal a hidden third ingredient (7,291) are excluded from all matching.
- **Prices are listed MRPs,** not what customers actually pay after discounts.
- **Not medical advice.** The basket uses common doses only to illustrate cost. Decisions to switch medicines belong to doctors and pharmacists.
- **The recommendations are hypotheses to test** (e.g. with geo-split or A/B tests), not claims about any company's internal performance.

---

## Reproduce it

Needs Python 3.14, a Google Cloud project with BigQuery, and the [gcloud CLI](https://cloud.google.com/sdk/docs/install). Commands are for Windows `cmd`.

```bat
:: 1. Environment
py -m venv %USERPROFILE%\.venvs\pharma-research
%USERPROFILE%\.venvs\pharma-research\Scripts\activate.bat
pip install -r requirements.txt

:: 2. Your project (edit GCP_PROJECT in .env), credentials and datasets
copy .env.example .env
gcloud auth application-default login
bq --location=asia-south1 mk --dataset YOUR_PROJECT:pharma_raw
bq --location=asia-south1 mk --dataset YOUR_PROJECT:pharma_clean
bq --location=asia-south1 mk --dataset YOUR_PROJECT:pharma_marts
python src\check_bq.py

:: 3. Pipeline (each script prints PASS/FAIL)
python src\load_trends.py
python src\dq_trends.py
python src\load_prices.py
python src\build_marts.py
python src\check_marts.py
python src\check_prices.py

:: 4. Deck (optional; needs pip install python-pptx, and PowerPoint for the PDF)
python deck\build_deck.py
powershell -ExecutionPolicy Bypass -File deck\export_pdf.ps1
```

After step 3, `git status` shows no changed files under `data/`: the outputs match the committed ones exactly. (`data/clean/prices_branded.csv`, 20 MB, is rebuilt by `load_prices.py` and isn't committed.)

## Repository layout

```
data/raw/trends/     Google Trends CSVs (+ exploration/ term tests)
data/raw/prices/     Jan Aushadhi MRP list, Kaggle A-Z medicines
data/clean/          long-format Trends tables, parsed price tables, spot-check
data/marts/          15 analysis tables (what the dashboard and deck read)
deck/                slide deck (pptx + PDF), build_deck.py, TRACE.md (every slide number → table)
data/SOURCES.md      every search, link, setting and download date
sql/                 00–13: one CREATE TABLE per mart
src/                 loaders, mart builder, checks
```
