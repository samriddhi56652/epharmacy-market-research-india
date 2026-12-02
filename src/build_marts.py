"""Step 5: build the analysis tables (marts) in BigQuery and export them to data/marts/*.csv.

Runs every sql/*.sql file in name order. Each file is a BigQuery script; `{project}` is replaced
with GCP_PROJECT from .env. Then every table in pharma_marts is exported to CSV, which is what
Tableau Public reads (it cannot connect to BigQuery directly).

Usage: python src/build_marts.py
"""
import os
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"
MARTS_DIR = ROOT / "data" / "marts"


def main() -> None:
    load_dotenv(ROOT / ".env")
    project, location = os.environ["GCP_PROJECT"], os.environ["BQ_LOCATION"]
    client = bigquery.Client(project=project, location=location)

    for path in sorted(SQL_DIR.glob("*.sql")):
        client.query(path.read_text(encoding="utf-8").replace("{project}", project)).result()
        print(f"built   {path.name}")

    MARTS_DIR.mkdir(parents=True, exist_ok=True)
    for table in sorted(client.list_tables(f"{project}.pharma_marts"), key=lambda t: t.table_id):
        df = client.query(f"SELECT * FROM `{project}.pharma_marts.{table.table_id}`").to_dataframe(
            create_bqstorage_client=False)
        # NUMERIC columns arrive as Decimal ("79.880000000"); write them as plain numbers ("79.88")
        for col in df.columns:
            if df[col].map(lambda v: isinstance(v, Decimal)).any():
                df[col] = df[col].astype(float)
        # BigQuery returns rows in no fixed order; sort so the CSVs only change when the numbers do
        df = df.sort_values(list(df.columns), na_position="last", kind="stable").reset_index(drop=True)
        df.to_csv(MARTS_DIR / f"{table.table_id}.csv", index=False)
        print(f"export  {table.table_id}.csv  {len(df):>4} rows")


if __name__ == "__main__":
    main()
