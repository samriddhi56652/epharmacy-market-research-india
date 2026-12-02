# Data sources

Every file in `data/raw/` is listed here with where it came from, when, and the exact settings, so anyone can download it again.

**Attribution:** Data source: Google Trends (https://www.google.com/trends). Values are relative interest (0–100), normalised within each search and based on a sample; they are not search volumes.

## Google Trends — Step 1 test downloads (`data/raw/trends/exploration/`)

Settings for all: **Region** India · **Time** Past 5 years (weekly) · **Category** All categories · **Search type** Web Search · all items are *search terms*, not topics. In Trends, `+` means "or".

| ID | Purpose | Terms (in order) | Link | Files saved | Downloaded |
|---|---|---|---|---|---|
| T1 | Brands (Q4) | truemeds + true meds · pharmeasy + pharm easy · 1mg · netmeds · apollo pharmacy + apollo 24 7 | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=truemeds%20%2B%20true%20meds,pharmeasy%20%2B%20pharm%20easy,1mg,netmeds,apollo%20pharmacy%20%2B%20apollo%2024%207&hl=en) | `T1_brands_timeline.csv`, `T1_brands_subregion.csv`, `T1_related_1mg.csv`, `T1_related_apollo.csv`; extras: `T1_related_truemeds.csv`, `T1_related_pharmeasy.csv`, `T1_subregion_pharmeasy.csv`, `T1_subregion_1mg.csv`, `T1_subregion_apollo.csv` | 2026-10-27 (data window 26 Oct 2021 – 26 Oct 2026) |
| T2 | Demand (Q1, Q2) | online pharmacy · medicine delivery · generic medicine · jan aushadhi · online medicine | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=online%20pharmacy,medicine%20delivery,generic%20medicine,jan%20aushadhi,online%20medicine&hl=en) | `T2_demand_timeline.csv` | 2026-10-27 |
| T3 | Seasonality (Q3) | dengue · malaria · viral fever · cough · loose motion | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=dengue,malaria,viral%20fever,cough,loose%20motion&hl=en) | `T3_season_timeline.csv` | 2026-10-27 |
| T4 | Intent: price & trust (Q6) | cheap medicine · medicine discount · generic medicine safe · generic vs branded · medicine substitute | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=cheap%20medicine,medicine%20discount,generic%20medicine%20safe,generic%20vs%20branded,medicine%20substitute&hl=en) | `T4_intent_timeline.csv` | 2026-10-27 |
| T5 | Truemeds alone (Q2, Q6) | truemeds + true meds | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=truemeds%20%2B%20true%20meds&hl=en) | `T5_truemeds_timeline.csv`, `T5_truemeds_subregion.csv`, `T5_truemeds_related.csv` (byte-identical to `T1_related_truemeds.csv`) | 2026-10-27 |

## Google Trends — Step 2 final downloads (`data/raw/trends/`)

Final term list approved 2026-10-27, based on the Step 1 test (see `data/clean/step1_term_check.csv`). Same settings as above. **Download all six on the same day** (Trends samples data, so values can shift slightly between days), and keep the Truemeds wording identical in F1, F5 and F6, because F6 is lined up with F1 through it.

Changes from the test: Truemeds adds the misspelling `trumeds`; `1mg` becomes `1mg + tata1mg`; dropped `viral fever` (median 3), `cheap medicine` (17.2% zero weeks), `generic medicine safe` (98.9%), `generic vs branded` (87.4%); added F6 challengers found in related searches.

| ID | Purpose | Terms (in order) | Link | Files to save | Downloaded |
|---|---|---|---|---|---|
| F1 | Brands, share of search (Q4, Q2) | truemeds + true meds + trumeds · pharmeasy + pharm easy · 1mg + tata1mg · netmeds · apollo pharmacy + apollo 24 7 | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=truemeds%20%2B%20true%20meds%20%2B%20trumeds,pharmeasy%20%2B%20pharm%20easy,1mg%20%2B%20tata1mg,netmeds,apollo%20pharmacy%20%2B%20apollo%2024%207&hl=en) | `F1_brands_timeline.csv`, `F1_brands_subregion.csv` (Compared breakdown) | 2026-10-27 |
| F2 | Demand trend + states + language (Q1, Q2, Q6) | online pharmacy · medicine delivery · generic medicine · jan aushadhi · online medicine | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=online%20pharmacy,medicine%20delivery,generic%20medicine,jan%20aushadhi,online%20medicine&hl=en) | `F2_demand_timeline.csv`; per-term Interest by subregion: `F2_subregion_online_pharmacy.csv`, `F2_subregion_medicine_delivery.csv`, `F2_subregion_generic_medicine.csv`, `F2_subregion_jan_aushadhi.csv`, `F2_subregion_online_medicine.csv`; per-term Related queries: `F2_related_generic_medicine.csv`, `F2_related_jan_aushadhi.csv`, `F2_related_medicine_delivery.csv`; extras: `F2_related_online_pharmacy.csv`, `F2_related_online_medicine.csv` | 2026-10-27 |
| F3 | Seasonality + lead time (Q3) | dengue · malaria · cough · loose motion | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=dengue,malaria,cough,loose%20motion&hl=en) | `F3_season_timeline.csv` | 2026-10-27 |
| F4 | Search intent (Q6) | medicine discount · medicine substitute | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=medicine%20discount,medicine%20substitute&hl=en) | `F4_intent_timeline.csv`, `F4_related_medicine_discount.csv`, `F4_related_medicine_substitute.csv` | 2026-10-27 |
| F5 | Truemeds alone: states + language (Q2, Q6) | truemeds + true meds + trumeds | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=truemeds%20%2B%20true%20meds%20%2B%20trumeds&hl=en) | `F5_truemeds_timeline.csv`, `F5_truemeds_subregion.csv`, `F5_truemeds_related.csv`; extra: `F5_truemeds_related_topics.csv` (Related *topics* box) | 2026-10-27 |
| F6 | New challengers, anchored on Truemeds (Q4) | truemeds + true meds + trumeds · flipkart health · medplus · zeelab · platinum rx + platinumrx | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=truemeds%20%2B%20true%20meds%20%2B%20trumeds,flipkart%20health,medplus,zeelab,platinum%20rx%20%2B%20platinumrx&hl=en) | `F6_challengers_timeline.csv`, `F6_challengers_subregion.csv` (Compared breakdown) | 2026-10-27 |
| F7 | Small challengers, anchored on Truemeds (Q4) | truemeds + true meds + trumeds · flipkart health · zeelab | [open](https://trends.google.com/trends/explore?date=today%205-y&geo=IN&q=truemeds%20%2B%20true%20meds%20%2B%20trumeds,flipkart%20health,zeelab&hl=en) | `F7_challengers_timeline.csv`, `F7_challengers_subregion.csv` (Compared breakdown) | 2026-10-27 |

20 files planned. F6's four challenger terms weren't in the Step 1 test; their volume was checked in the Step 2 checkpoint (`data/clean/step2_term_check.csv`). Result: MedPlus spiked to 100 in the weeks of 2021-12-12 (83) and 2021-12-19 (100), which squashed every other F6 term (Truemeds median 3.5, Flipkart Health 2, Zeelab 1; PlatinumRx 55% zero weeks → dropped). F7 re-runs the small challengers without MedPlus, so Truemeds sets the scale and the others get readable values.

## Price data (Step 4, `data/raw/prices/`, downloaded 2026-12-03)

| Source | URL | Licence / terms | Notes |
|---|---|---|---|
| Jan Aushadhi (PMBJP) Product & MRP List | https://janaushadhi.gov.in/product-portfolio/product-mrp-list | Government public list | Saved as `jan_aushadhi_mrp_list.csv` (site export "Product List_3_12_2026"): 2,453 products (2,439 seen 2026-10-26; the list grows); columns Sr No, Drug Code, Generic Name, Unit Size, MRP, Group Name; 353 zero-MRP rows ("under process") excluded |
| Kaggle: A-Z Medicine Dataset of India (Shudhanshu Singh) | https://www.kaggle.com/datasets/shudhanshusingh/az-medicine-dataset-of-india | CC BY-SA 4.0 | Saved as `kaggle_az_medicines.csv` (unzipped `A_Z_medicines_dataset_of_India.csv`, 32 MB): 253,973 rows, 9 columns. Prices as of Nov 2022; collection method not stated. **Keeps at most 2 salts per product** (short_composition1/2), so 3-salt brands can look like 2-salt ones; see Step 4 rules. Derived price tables are shared under the same licence, with credit to the author. |
