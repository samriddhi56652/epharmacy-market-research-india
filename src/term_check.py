"""Steps 1-2 checkpoint: does each Google Trends term have enough search volume to use?

Usage:
  python src/term_check.py                     # Step 1 test files (data/raw/trends/exploration/)
  python src/term_check.py data/raw/trends step2_term_check.csv   # Step 2 final files

Reads every *_timeline.csv in the folder and reports, per term:
% of weeks at zero, % of weeks at "<1", median, and the keep/flag/drop rule:
  keep  -> <=10% zero weeks and median >= 5
  flag  -> <=10% zero weeks and median 1-4 ("low precision": whole-number rounding is large)
  drop  -> >10% zero weeks or median < 1
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXPLORATION = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "data/raw/trends/exploration")
OUT = ROOT / "data" / "clean" / (sys.argv[2] if len(sys.argv) > 2 else "step1_term_check.csv")


def read_timeline(path: Path) -> pd.DataFrame:
    """Trends CSVs start with 'Category: ...' and a blank line before the header."""
    df = pd.read_csv(path, skiprows=2, dtype=str)
    df = df.rename(columns={df.columns[0]: "week"})
    # "truemeds + true meds: (India)" -> "truemeds + true meds"
    df.columns = ["week"] + [c.split(":")[0].strip() for c in df.columns[1:]]
    return df.melt(id_vars="week", var_name="term", value_name="raw").assign(query_id=path.stem.split("_")[0])


def decide(row: pd.Series) -> str:
    if row["pct_zero"] > 10 or row["median"] < 1:
        return "drop"
    if row["median"] < 5:
        return "flag: low precision"
    return "keep"


long = pd.concat([read_timeline(p) for p in sorted(EXPLORATION.glob("*_timeline.csv"))], ignore_index=True)
long = long.assign(
    is_lt1=long["raw"].eq("<1"),
    # "<1" means between 0 and 1; use 0.5 for the median only
    value=pd.to_numeric(long["raw"].replace("<1", "0.5")),
)

summary = (
    long.groupby(["query_id", "term"], sort=False)
    .agg(
        weeks=("value", "size"),
        first_week=("week", "min"),
        last_week=("week", "max"),
        pct_zero=("value", lambda s: round((s == 0).mean() * 100, 1)),
        pct_lt1=("is_lt1", lambda s: round(s.mean() * 100, 1)),
        median=("value", "median"),
        max=("value", "max"),
    )
    .reset_index()
)
summary = summary.assign(decision=summary.apply(decide, axis=1))

OUT.parent.mkdir(parents=True, exist_ok=True)
summary.to_csv(OUT, index=False)

pd.set_option("display.width", 160)
print(summary.to_string(index=False))
print(f"\nRows read: {len(long)} | terms: {len(summary)} | saved: {OUT.relative_to(ROOT)}")
