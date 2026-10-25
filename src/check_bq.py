"""Step 0 checkpoint: confirm Python can reach BigQuery and the pharma_ datasets exist."""
import os
import sys

from dotenv import load_dotenv
from google.cloud import bigquery

EXPECTED = ["pharma_clean", "pharma_marts", "pharma_raw"]

load_dotenv()
project = os.environ["GCP_PROJECT"]
location = os.environ["BQ_LOCATION"]

client = bigquery.Client(project=project, location=location)
print(f"Connected to project: {client.project}")

found = sorted(d.dataset_id for d in client.list_datasets() if d.dataset_id.startswith("pharma_"))
for dataset_id in found:
    ds = client.get_dataset(dataset_id)
    print(f"  {dataset_id:<14} location={ds.location}")

wrong_location = [d for d in found if client.get_dataset(d).location != location]
if found != EXPECTED or wrong_location:
    sys.exit(f"FAIL: expected {EXPECTED} in {location}, found {found}; wrong location: {wrong_location}")
print("PASS: all three pharma_ datasets exist in", location)
