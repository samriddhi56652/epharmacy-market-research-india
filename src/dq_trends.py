"""Step 3 checkpoint: data-quality checks on the clean Google Trends tables.

Reads data/clean/trends_{timeline,region,related}.csv (written by load_trends.py) and prints
PASS/FAIL for each check, plus information-only counts (zeros, "<1", blanks, Breakouts).
Exits with an error if any check fails.

Usage: python src/dq_trends.py
"""
import sys
from pathlib import Path

import pandas as pd

CLEAN_DIR = Path(__file__).resolve().parents[1] / "data" / "clean"

timeline = pd.read_csv(CLEAN_DIR / "trends_timeline.csv", parse_dates=["week"])
region = pd.read_csv(CLEAN_DIR / "trends_region.csv")
related = pd.read_csv(CLEAN_DIR / "trends_related.csv")

results = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


# ---------- Timeline: one row per search x term x week ----------
series = timeline.groupby(["query_id", "term"])
weeks_per_series = series["week"].nunique()
check("T1 every series has 262 weeks", weeks_per_series.eq(262).all(),
      f"{len(weeks_per_series)} series, weeks min {weeks_per_series.min()} max {weeks_per_series.max()}")

gaps = timeline.sort_values("week").groupby(["query_id", "term"])["week"].diff().dropna().dt.days
check("T2 no gaps: weeks are exactly 7 days apart", gaps.eq(7).all(), f"gap sizes seen: {sorted(gaps.unique())}")

spans = series["week"].agg(["min", "max"]).drop_duplicates()
check("T3 all series cover the same weeks", len(spans) == 1,
      f"{spans['min'].iloc[0].date()} to {spans['max'].iloc[0].date()}")

check("T4 no duplicate search x term x week", not timeline.duplicated(["query_id", "term", "week"]).any())

check("T5 values present and within 0-100", timeline["value"].between(0, 100).all(),
      f"nulls {timeline['value'].isna().sum()}, min {timeline['value'].min()}, max {timeline['value'].max()}")

# Trends scales each search so its single highest point (across all its terms) is 100
search_max = timeline.groupby("query_id")["value"].max()
check("T6 each search peaks at exactly 100 (Trends scaling)", search_max.eq(100).all(),
      ", ".join(f"{q}={v:g}" for q, v in search_max.items()))

partial = timeline[timeline["is_partial"]]
check("T7 partial flag only on the last week, once per series",
      partial["week"].nunique() == 1 and partial.groupby(["query_id", "term"]).size().eq(1).all()
      and len(partial) == len(weeks_per_series),
      f"partial week {partial['week'].iloc[0].date()}, {len(partial)} rows flagged")

# ---------- Region: one row per search x term x region ----------
regions_per_file = region.groupby("source_file")["region"].apply(frozenset)
check("R1 every region file lists the same regions", regions_per_file.nunique() == 1,
      f"{len(next(iter(regions_per_file)))} regions in each of {len(regions_per_file)} files")

check("R2 no duplicate search x term x region",
      not region.duplicated(["source_file", "term", "region"]).any())

# Compared breakdown: each region's term shares should add to 100%, apart from rounding.
# 5 rounded shares can be off by up to 2.5 points, and "<1%" (stored as 0.5) adds a little more.
shares = region[region["measure"].eq("share_pct")]
share_totals = (shares.groupby(["query_id", "region"])
                .agg(total=("value", "sum"), blanks=("is_blank", "sum"), terms=("term", "size")))
complete = share_totals[share_totals["blanks"].eq(0)]
off = complete[~complete["total"].between(97, 103)]
check("R3 compared shares sum to ~100% per region (complete rows)", off.empty,
      f"{len(complete)} complete rows, totals {complete['total'].min():g}-{complete['total'].max():g}; "
      f"{len(share_totals) - len(complete)} rows with blanks skipped")

index = region[region["measure"].eq("interest_index")]
index_max = index.groupby("source_file")["value"].max()
check("R4 each interest-by-subregion file peaks at 100", index_max.eq(100).all(),
      ", ".join(f"{f.removesuffix('.csv')}={v:g}" for f, v in index_max.items()))

# ---------- Related: one row per file x list (top/rising) x rank ----------
lists = related.groupby(["source_file", "list_type"])
ranks_ok = lists["rank"].apply(lambda r: list(r) == list(range(1, len(r) + 1))).all()
check("L1 ranks run 1, 2, 3 ... with no gaps in every list", ranks_ok)

top = related[related["list_type"].eq("top")]
top_first = top[top["rank"].eq(1)]
non_increasing = top.groupby("source_file")["value"].apply(lambda v: v.is_monotonic_decreasing).all()
check("L2 every TOP list starts at 100 and never goes up", top_first["value"].eq(100).all() and non_increasing,
      f"{len(top_first)} TOP lists")

rising = related[related["list_type"].eq("rising")]
unexplained = rising["value"].isna() & ~rising["is_breakout"]
check("L3 every RISING value is a % or 'Breakout'", not unexplained.any(),
      f"{len(rising)} rising rows, {int(rising['is_breakout'].sum())} Breakout")

check("L4 no duplicate file x list x rank", not related.duplicated(["source_file", "list_type", "rank"]).any())

# ---------- Report ----------
pd.set_option("display.width", 200, "display.max_colwidth", 120)
report = pd.DataFrame(results)
print(report.to_string(index=False))

print("\nInformation only")
info = (timeline[~timeline["is_partial"]].groupby(["query_id", "term"])
        .agg(zero_weeks=("value", lambda v: int(v.eq(0).sum())), lt1_weeks=("is_lt1", "sum")))
print("- Timeline series with any zero or '<1' weeks (partial week excluded):")
print(info[(info["zero_weeks"] > 0) | (info["lt1_weeks"] > 0)].to_string() if (info.sum(axis=None) > 0) else "  none")
blank = region[region["is_blank"]].groupby("source_file")["region"].apply(lambda r: ", ".join(sorted(set(r))))
print("- Region blanks (too little search volume to report):")
print(blank.to_string())
print(f"- Region '<1' values: {int(region['is_lt1'].sum())} | related rows: {len(related)} "
      f"({len(top)} top, {len(rising)} rising)")

failed = report[report["result"].eq("FAIL")]
if not failed.empty:
    sys.exit(f"\nFAIL: {len(failed)} of {len(report)} checks failed")
print(f"\nPASS: all {len(report)} data-quality checks passed")
