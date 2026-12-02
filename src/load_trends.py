"""Step 3: load the final Google Trends CSVs into BigQuery as long tables (raw -> clean).

pharma_raw.trends_file_lines   every line of every final file, untouched (the audit trail)
pharma_clean.trends_timeline   one row per search x term x week
pharma_clean.trends_region     one row per search x term x region
pharma_clean.trends_related    one row per search x term x list (top/rising) x rank

Also writes the clean tables to data/clean/*.csv and prints a row-count reconciliation:
file lines -> pandas rows -> BigQuery rows.

Usage: python src/load_trends.py
"""
import csv
import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "trends"
CLEAN_DIR = ROOT / "data" / "clean"
# Trends CSVs: line 1 "Category: ...", line 2 blank (or the term), line 3 header, data from line 4
DATA_START_LINE = 4


def term_of(header: str) -> str:
    """'truemeds + true meds: (India)' -> 'truemeds + true meds'"""
    return header.strip().strip('"').split(":")[0].strip()


def to_number(raw: str) -> float | None:
    """'87' -> 87 · '12%' -> 12 · '+1,300%' -> 1300 · '<1' or '<1%' -> 0.5 · '' or 'Breakout' -> None.

    Trends writes '<1' for "more than 0 but under 1"; 0.5 is the midpoint, and every such
    value is also flagged in is_lt1 so it can be excluded or treated differently later.
    """
    text = raw.strip().replace("%", "").replace(",", "").replace("+", "")
    if text == "<1":
        return 0.5
    if text in ("", "Breakout"):
        return None
    return float(text)


def parse_wide(path: Path, key: str) -> pd.DataFrame:
    """Wide Trends table (one column per term) -> long (one row per key x term)."""
    wide = pd.read_csv(path, skiprows=2, dtype=str, keep_default_na=False)
    wide.columns = [key] + [term_of(c) for c in wide.columns[1:]]
    wide = wide.assign(source_line=wide.index + DATA_START_LINE)
    return wide.melt(id_vars=[key, "source_line"], var_name="term", value_name="raw_value")


def parse_timeline(path: Path) -> pd.DataFrame:
    long = parse_wide(path, "week")
    week = pd.to_datetime(long["week"])
    return long.assign(
        week=week.dt.date,
        value=long["raw_value"].map(to_number).astype("float64"),
        is_lt1=long["raw_value"].eq("<1"),
        # Google is still filling in the latest week (two downloads 2 minutes apart differed only there)
        is_partial=week.eq(week.max()),
    )


def parse_region(path: Path) -> pd.DataFrame:
    long = parse_wide(path, "region")
    # Several terms = "Compared breakdown" (each term's % share in that region);
    # one term = "Interest by subregion" (0-100 index, 100 = region with the highest share of searches)
    measure = "share_pct" if long["term"].nunique() > 1 else "interest_index"
    return long.assign(
        measure=measure,
        value=long["raw_value"].map(to_number).astype("float64"),
        is_lt1=long["raw_value"].isin(["<1", "<1%"]),
        is_blank=long["raw_value"].eq(""),
    )


def parse_related(path: Path) -> pd.DataFrame:
    """TOP and RISING lists of related queries (or topics) for one term."""
    lines = path.read_text(encoding="utf-8").splitlines()
    rows, section, rank = [], None, 0
    for line_no, fields in enumerate(csv.reader(lines[DATA_START_LINE - 1:]), start=DATA_START_LINE):
        if not fields:
            continue
        if fields[0] in ("TOP", "RISING"):
            section, rank = fields[0].lower(), 0
            continue
        rank += 1
        item, raw_value = fields
        rows.append({"list_type": section, "rank": rank, "item": item, "raw_value": raw_value, "source_line": line_no})
    related = pd.DataFrame(rows)
    return related.assign(
        term=term_of(lines[1]),
        item_type="topic" if "topics" in path.stem else "query",
        value=related["raw_value"].map(to_number).astype("float64"),
        is_breakout=related["raw_value"].eq("Breakout"),
        is_lt1=related["raw_value"].eq("<1"),
    )


def kind_of(path: Path) -> str:
    if path.stem.endswith("_timeline"):
        return "timeline"
    if "_subregion" in path.stem:
        return "region"
    if "_related" in path.stem:
        return "related"
    raise ValueError(f"Unknown Trends file type: {path.name}")


PARSERS = {"timeline": parse_timeline, "region": parse_region, "related": parse_related}

COLUMNS = {
    "timeline": ["query_id", "term", "week", "value", "raw_value", "is_lt1", "is_partial", "source_file", "source_line"],
    "region": ["query_id", "term", "region", "measure", "value", "raw_value", "is_lt1", "is_blank", "source_file", "source_line"],
    "related": ["query_id", "term", "item_type", "list_type", "rank", "item", "value", "raw_value", "is_breakout", "is_lt1", "source_file", "source_line"],
}

S = bigquery.SchemaField
SCHEMAS = {
    "raw": [S("source_file", "STRING"), S("line_no", "INT64"), S("line_text", "STRING")],
    "timeline": [S("query_id", "STRING"), S("term", "STRING"), S("week", "DATE"), S("value", "FLOAT64"),
                 S("raw_value", "STRING"), S("is_lt1", "BOOL"), S("is_partial", "BOOL"),
                 S("source_file", "STRING"), S("source_line", "INT64")],
    "region": [S("query_id", "STRING"), S("term", "STRING"), S("region", "STRING"), S("measure", "STRING"),
               S("value", "FLOAT64"), S("raw_value", "STRING"), S("is_lt1", "BOOL"), S("is_blank", "BOOL"),
               S("source_file", "STRING"), S("source_line", "INT64")],
    "related": [S("query_id", "STRING"), S("term", "STRING"), S("item_type", "STRING"), S("list_type", "STRING"),
                S("rank", "INT64"), S("item", "STRING"), S("value", "FLOAT64"), S("raw_value", "STRING"),
                S("is_breakout", "BOOL"), S("is_lt1", "BOOL"), S("source_file", "STRING"), S("source_line", "INT64")],
}


def expected_rows(raw_lines: pd.DataFrame, kind_by_file: dict[str, str]) -> pd.Series:
    """Rows each file should produce, counted from the raw lines alone (independent of the parsers)."""
    counts = {}
    for name, lines in raw_lines.groupby("source_file"):
        data = lines[(lines["line_no"] >= DATA_START_LINE) & lines["line_text"].ne("")
                     & ~lines["line_text"].isin(["TOP", "RISING"])]
        if kind_by_file[name] == "related":
            counts[name] = len(data)
        else:
            header = lines.loc[lines["line_no"].eq(DATA_START_LINE - 1), "line_text"].iloc[0]
            n_terms = len(next(csv.reader([header]))) - 1
            counts[name] = len(data) * n_terms
    return pd.Series(counts, name="expected")


def main() -> None:
    load_dotenv(ROOT / ".env")
    project, location = os.environ["GCP_PROJECT"], os.environ["BQ_LOCATION"]

    files = sorted(RAW_DIR.glob("F*.csv"))  # final files only; exploration/ stays as the Step 1 record
    kind_by_file = {p.name: kind_of(p) for p in files}

    raw_lines = pd.DataFrame(
        [{"source_file": p.name, "line_no": i, "line_text": text}
         for p in files for i, text in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1)]
    )

    clean = {}
    for kind, parser in PARSERS.items():
        parts = [parser(p).assign(query_id=p.stem.split("_")[0], source_file=p.name)
                 for p in files if kind_by_file[p.name] == kind]
        clean[kind] = pd.concat(parts, ignore_index=True)[COLUMNS[kind]]

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for kind, df in clean.items():
        df.to_csv(CLEAN_DIR / f"trends_{kind}.csv", index=False)

    client = bigquery.Client(project=project, location=location)
    targets = {"raw": (raw_lines, f"{project}.pharma_raw.trends_file_lines")}
    targets |= {kind: (df, f"{project}.pharma_clean.trends_{kind}") for kind, df in clean.items()}
    for kind, (df, table_id) in targets.items():
        # CSV, not the default Parquet: Windows Application Control can block pyarrow's Parquet DLL (E6)
        config = bigquery.LoadJobConfig(schema=SCHEMAS[kind], write_disposition="WRITE_TRUNCATE",
                                        source_format=bigquery.SourceFormat.CSV)
        client.load_table_from_dataframe(df, table_id, job_config=config).result()
        print(f"Loaded {len(df):>6} rows -> {table_id}")

    # Reconciliation: raw file lines -> expected rows -> pandas rows -> BigQuery rows, per file
    union = " UNION ALL ".join(
        f"SELECT source_file, COUNT(*) AS n FROM `{table_id}` GROUP BY source_file"
        for kind, (_, table_id) in targets.items() if kind != "raw"
    )
    # Small results: the plain REST API is enough, no BigQuery Storage client needed
    bq_rows = client.query(union).to_dataframe(create_bqstorage_client=False).set_index("source_file")["n"].rename("bigquery")
    bq_lines = client.query(
        f"SELECT source_file, COUNT(*) AS n FROM `{targets['raw'][1]}` GROUP BY source_file"
    ).to_dataframe(create_bqstorage_client=False).set_index("source_file")["n"].rename("bq_raw_lines")

    pandas_rows = pd.concat(clean.values())["source_file"].value_counts().rename("pandas")
    file_lines = raw_lines["source_file"].value_counts().rename("file_lines")
    recon = pd.concat([file_lines, bq_lines, expected_rows(raw_lines, kind_by_file), pandas_rows, bq_rows], axis=1)
    recon = recon.assign(match=recon["file_lines"].eq(recon["bq_raw_lines"])
                         & recon["expected"].eq(recon["pandas"]) & recon["pandas"].eq(recon["bigquery"]))

    pd.set_option("display.width", 160)
    print("\n" + recon.sort_index().to_string())
    print(f"\nTOTAL file lines {recon['file_lines'].sum()} | raw lines in BigQuery {recon['bq_raw_lines'].sum()} | "
          f"expected {recon['expected'].sum()} | pandas {recon['pandas'].sum()} | BigQuery {recon['bigquery'].sum()}")
    if not recon["match"].all():
        sys.exit("FAIL: row counts do not reconcile for: " + ", ".join(recon.index[~recon["match"]]))
    print(f"PASS: row counts reconcile for all {len(recon)} files")


if __name__ == "__main__":
    main()
