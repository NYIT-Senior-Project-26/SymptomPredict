
import os
import csv
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

# Load Supabase credentials
load_dotenv()

supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_SECRET_KEY"]
)

# DDInter CSV file
CSV_FILE = Path("ddinter_downloads_code_A.csv")

if not CSV_FILE.exists():
    raise FileNotFoundError(
        f"Cannot find {CSV_FILE}"
    )

BATCH_SIZE = 200
batch = {}
total = 0
skipped = 0

print("Starting DDInter drug interaction import...")

with open(
    CSV_FILE,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    required_columns = {
        "DDInterID_A",
        "Drug_A",
        "DDInterID_B",
        "Drug_B",
        "Level"
    }

    if not required_columns.issubset(
        set(reader.fieldnames or [])
    ):
        raise ValueError(
            f"Unexpected CSV columns: {reader.fieldnames}"
        )

    for row in reader:

        id_a = row["DDInterID_A"].strip()
        id_b = row["DDInterID_B"].strip()
        drug_a = row["Drug_A"].strip()
        drug_b = row["Drug_B"].strip()
        severity = row["Level"].strip()

        if not all([id_a, id_b, drug_a, drug_b]):
            skipped += 1
            continue

        # Normalize pair order so A-B and B-A
        # represent the same interaction.
        if id_a > id_b:
            id_a, id_b = id_b, id_a
            drug_a, drug_b = drug_b, drug_a

        pair = (id_a, id_b)

        # Dictionary prevents duplicates in a batch
        batch[pair] = {
            "ddinter_id_a": id_a,
            "drug_a": drug_a,
            "ddinter_id_b": id_b,
            "drug_b": drug_b,
            "severity_level": severity,
            "source": "DDInter"
        }

        if len(batch) >= BATCH_SIZE:

            records = list(batch.values())

            supabase.table(
                "ddinter_interactions"
            ).upsert(
                records,
                on_conflict=(
                    "ddinter_id_a,ddinter_id_b"
                )
            ).execute()

            total += len(records)

            print("Imported:", total)

            batch = {}

# Upload remaining records
if batch:

    records = list(batch.values())

    supabase.table(
        "ddinter_interactions"
    ).upsert(
        records,
        on_conflict="ddinter_id_a,ddinter_id_b"
    ).execute()

    total += len(records)

print("Import complete!")
print("Records processed in batches:", total)
print("Invalid rows skipped:", skipped)
