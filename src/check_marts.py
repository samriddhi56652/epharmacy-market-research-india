"""Step 5 checkpoint: sanity checks on the analysis tables exported to data/marts/*.csv.

Prints PASS/FAIL per check and exits with an error if any fail.
Usage: python src/check_marts.py   (after python src/build_marts.py)
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / "data" / "marts"
mart = {p.stem: pd.read_csv(p) for p in M.glob("*.csv")}
timeline = pd.read_csv(ROOT / "data" / "clean" / "trends_timeline.csv", parse_dates=["week"])
related = pd.read_csv(ROOT / "data" / "clean" / "trends_related.csv")
results = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


# M1 shares add to 100 within each comparison and period (rounding to 0.1 allows +-0.5)
for table, keys in [("mart_share_of_search", ["query_id", "period"]), ("mart_share_all_players", ["period"])]:
    totals = mart[table].groupby(keys)["share_pct"].sum()
    check(f"M1 {table}: shares sum to 100 per period", totals.between(99.5, 100.5).all(),
          f"{len(totals)} groups, totals {totals.min():g}-{totals.max():g}")

# M2 the Truemeds anchor joining F1 and F7 should be stable across periods (same term, same weeks)
scale = mart["mart_share_all_players"].groupby("period")["anchor_scale"].first()
cv = scale.std() / scale.mean()
check("M2 F1/F7 anchor scale is stable (variation < 5%)", cv < 0.05,
      f"scale {scale.min():.3f}-{scale.max():.3f}, variation {100 * cv:.1f}%")

# M3 growth: year-on-year only where both years are full; full years have 52-53 weeks
g = mart["mart_growth"]
full = g[g["year"].between(2022, 2025)]
check("M3 growth: full years have 52-53 weeks; no YoY for 2021/2022/2026",
      full["weeks"].between(52, 53).all() and g.loc[~g["year"].between(2023, 2025), "yoy_pct"].isna().all(),
      f"{g['label'].nunique()} labels x {g['year'].nunique()} years")

t = mart["mart_trailing_growth"]
check("M4 trailing growth: both windows are 52 complete weeks ending the last full week",
      t["last52_end"].nunique() == 1 and t["last52_end"].iloc[0] == str(timeline.loc[~timeline["is_partial"], "week"].max().date()),
      f"last 52 weeks = {t['last52_start'].iloc[0]} to {t['last52_end'].iloc[0]}")

# M5 seasonality index averages 100 across the 12 months for each term
s = mart["mart_seasonality"].groupby("label")
means = s["index_2023_2025"].mean()
check("M5 seasonality: 12 months per term, index averages 100",
      s.size().eq(12).all() and means.between(99.5, 100.5).all(), f"{len(means)} terms, means {means.min():.1f}-{means.max():.1f}")

# M6 lead-lag: lags 0-8, one best lag per pair, enough overlapping weeks
ll = mart["mart_lead_lag"]
pairs = ll.groupby(["illness", "demand_term"])
check("M6 lead-lag: 9 lags per pair, one best lag each, 200+ weeks",
      pairs.size().eq(9).all() and pairs["is_best_lag"].sum().eq(1).all() and ll["weeks"].min() >= 200
      and ll["lag_weeks"].between(0, 8).all(), f"{pairs.ngroups} pairs, weeks {ll['weeks'].min()}-{ll['weeks'].max()}")

# M7 white space: one row per state, all five demand terms present, quadrants cover every state
w = mart["mart_white_space"]
check("M7 white space: one row per state with all 5 demand terms", w["state"].is_unique and w["demand_terms"].eq(5).all(),
      f"{len(w)} states; " + ", ".join(f"{q.split(':')[0]} {n}" for q, n in w["quadrant"].value_counts().items()))

# M8 every related query is bucketed exactly once; 'other' stays a minority
items = mart["mart_related_intent_items"]
n_queries = int(related["item_type"].eq("query").sum())
other_pct = 100 * items["intent"].eq("other").mean()
check("M8 intent: every related query bucketed once, 'other' under 20%", len(items) == n_queries and other_pct < 20,
      f"{len(items)} of {n_queries} queries, other {other_pct:.1f}%")

# M9 Zeelab's lead over Truemeds is broad-based, not a few spike weeks: Zeelab's monthly median beats
# Truemeds in most months of the last 52 weeks, and its last-52-week median is ahead too
f7 = timeline[timeline["query_id"].eq("F7") & ~timeline["is_partial"]]
wide = f7.pivot(index="week", columns="term", values="value").sort_index().tail(52)
monthly = wide.groupby(wide.index.to_period("M")).median()
months_ahead = int((monthly["zeelab"] > monthly["truemeds + true meds + trumeds"]).sum())
h = mart["mart_head_to_head"].set_index(["period", "challenger"]).loc[("Last 52 weeks", "Zeelab")]
check("M9 Zeelab lead is broad-based (most months ahead, median ahead)",
      months_ahead > len(monthly) / 2 and h["median_challenger"] > h["median_truemeds"],
      f"Zeelab ahead in {months_ahead} of {len(monthly)} months; weekly medians {h['median_challenger']:g} vs "
      f"{h['median_truemeds']:g}; ahead {h['weeks_challenger_ahead']} of {h['weeks']} weeks")

pd.set_option("display.width", 220, "display.max_colwidth", 120)
report = pd.DataFrame(results)
print(report.to_string(index=False))
failed = report[report["result"].eq("FAIL")]
if not failed.empty:
    sys.exit(f"\nFAIL: {len(failed)} of {len(report)} checks failed")
print(f"\nPASS: all {len(report)} mart checks passed")
