"""Step 4 checkpoint: checks on the price matching and savings marts, plus the 20-pair sample
for a manual spot-check.

- recomputes the generic-vs-brand matching independently in pandas and compares it with the
  BigQuery mart (same brand counts and medians)
- range checks on prices and savings; the basket total equals the sum of its items
- writes data/clean/step4_spot_check.csv: 20 random matched pairs with the ORIGINAL text from
  both raw files, for a person to confirm same salt, strength and form

Usage: python src/check_prices.py   (after load_prices.py and build_marts.py)
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN, MARTS, RAW = ROOT / "data" / "clean", ROOT / "data" / "marts", ROOT / "data" / "raw" / "prices"
KEY = ["salt_key", "form", "release"]

ja = pd.read_csv(CLEAN / "prices_jan_aushadhi.csv", dtype={"drug_code": str})
br = pd.read_csv(CLEAN / "prices_branded.csv")
match = pd.read_csv(MARTS / "mart_price_match.csv", dtype={"drug_code": str}).set_index("drug_code")
therapy = pd.read_csv(MARTS / "mart_savings_by_therapy.csv")
basket = pd.read_csv(MARTS / "mart_rupee_basket.csv")
results = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


# P1 independent recomputation of the match
pairs = ja.merge(br, on=KEY, suffixes=("_generic", "_brand"))
again = pairs.groupby("drug_code").agg(n_brands=("id", "size"), median=("price_per_unit_brand", "median"))
mart_matched = match[match["matched"]]
joined = again.join(mart_matched[["n_brands", "branded_median_per_unit"]], how="outer", suffixes=("", "_mart"))
same = (joined["n_brands"].eq(joined["n_brands_mart"])
        # the mart rounds to 2 decimals (half away from zero); compare the unrounded pandas median
        & (joined["median"] - joined["branded_median_per_unit"]).abs().le(0.005 + 1e-9))
check("P1 pandas re-match = BigQuery mart (brand counts and medians)", same.all() and len(joined) == len(mart_matched),
      f"{len(joined)} matched generics, {len(pairs)} generic-brand pairs, {int((~same).sum())} differences")

# P2 every pair agrees on all three key parts (guards against a join on the wrong columns)
check("P2 every pair has identical salts+strengths, form and release",
      all((pairs[c].notna()).all() for c in KEY) and len(pairs) == int(match["n_brands"].sum()),
      f"{len(pairs)} pairs")

# P3 ranges
ok_prices = (match["generic_per_unit"].gt(0).all() and mart_matched["branded_min_per_unit"].gt(0).all()
             and mart_matched["branded_min_per_unit"].le(mart_matched["branded_median_per_unit"]).all()
             and mart_matched["branded_median_per_unit"].le(mart_matched["branded_max_per_unit"]).all())
check("P3 prices > 0 and brand min <= median <= max", ok_prices)
check("P4 savings % are at most 100", mart_matched["savings_vs_median_pct"].le(100).all(),
      f"range {mart_matched['savings_vs_median_pct'].min()} to {mart_matched['savings_vs_median_pct'].max()}; "
      f"{int(mart_matched['savings_vs_median_pct'].lt(0).sum())} generics dearer than the median brand")

robust = int(match["is_headline"].sum())
areas = therapy[~therapy["therapy_area"].str.startswith("All ")]
total_row = therapy[therapy["therapy_area"].eq("All therapy areas")].iloc[0]
check("P5 therapy areas add up to all headline matches",
      areas["products_compared"].sum() == robust == total_row["products_compared"],
      f"{robust} headline generics (single-salt, 3+ brands) across {len(areas)} areas")

items, total = basket[basket["item_order"].lt(99)], basket[basket["item_order"].eq(99)].iloc[0]
check("P6 basket has 3 items and its totals equal the sum of items",
      len(items) == 3 and items["generic_month_rs"].sum() == total["generic_month_rs"]
      and items["branded_month_rs"].sum() == total["branded_month_rs"],
      f"generic Rs {total['generic_month_rs']:g} vs branded Rs {total['branded_month_rs']:g} a month")

# Spot-check sample: 20 random pairs, shown with the raw text from both files
raw_ja = pd.read_csv(RAW / "jan_aushadhi_mrp_list.csv", dtype=str, encoding="utf-8-sig", encoding_errors="replace")
raw_br = pd.read_csv(RAW / "kaggle_az_medicines.csv", dtype=str)
raw_br.columns = ["id", "raw_name", "raw_price", "is_discontinued", "manufacturer", "type", "raw_pack", "comp1", "comp2"]
raw_br["id"] = raw_br["id"].astype(int)
sample = (pairs.sample(20, random_state=42)
          .merge(raw_ja[["Drug Code", "Generic Name", "Unit Size", "MRP"]], left_on="drug_code", right_on="Drug Code")
          .merge(raw_br[["id", "raw_name", "raw_pack", "raw_price", "comp1", "comp2"]], on="id"))
spot = pd.DataFrame({
    "pair": range(1, len(sample) + 1),
    "jan_aushadhi_name": sample["Generic Name"], "ja_unit_size": sample["Unit Size"], "ja_mrp": sample["MRP"],
    "brand_name": sample["raw_name"], "brand_pack": sample["raw_pack"], "brand_price": sample["raw_price"],
    "brand_composition": (sample["comp1"].fillna("") + " | " + sample["comp2"].fillna("")).str.strip(" |"),
    "match_key": sample["salt_key"] + " · " + sample["form"] + " · " + sample["release"],
    "generic_per_unit": sample["price_per_unit_generic"].round(2), "brand_per_unit": sample["price_per_unit_brand"].round(2),
    "same_medicine_Y_N": "", "notes": "",
})
# Never overwrite a reviewed file: once a person has filled in answers, keep it and check that
# its 20 pairs are still the pairs the current data would draw.
spot_path = CLEAN / "step4_spot_check.csv"
reviewed = None
if spot_path.exists():
    reviewed = pd.read_csv(spot_path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    if not reviewed["same_medicine_Y_N"].str.strip().ne("").any():
        reviewed = None
if reviewed is None:
    spot.to_csv(spot_path, index=False, encoding="utf-8-sig")
    spot_note = f"Spot-check sample written: {spot_path.name} ({len(spot)} pairs); fill in same_medicine_Y_N"
else:
    answers = reviewed["same_medicine_Y_N"].str.strip().str.upper()
    same_pairs = (reviewed["jan_aushadhi_name"].tolist() == spot["jan_aushadhi_name"].tolist()
                  and reviewed["brand_name"].tolist() == spot["brand_name"].tolist())
    check("P7 manual spot-check: reviewed pairs are current and all confirmed",
          same_pairs and answers.eq("Y").all(),
          f"{int(answers.eq('Y').sum())} of {len(answers)} Y; pairs {'match' if same_pairs else 'DIFFER from'} current data")
    spot_note = f"Reviewed spot-check kept, not overwritten: {spot_path.name}"

pd.set_option("display.width", 220, "display.max_colwidth", 120)
report = pd.DataFrame(results)
print(report.to_string(index=False))
print(f"\n{spot_note}")
failed = report[report["result"].eq("FAIL")]
if not failed.empty:
    sys.exit(f"\nFAIL: {len(failed)} of {len(report)} checks failed")
print(f"PASS: all {len(report)} price checks passed")
