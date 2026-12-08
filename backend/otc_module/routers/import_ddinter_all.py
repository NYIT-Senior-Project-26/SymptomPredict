
import os
import csv
import argparse
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

# Project folder
BASE_DIR = Path(__file__).resolve().parent

# Category A is already imported.
CATEGORIES = ["B", "D", "H", "L", "P", "R", "V"]
BATCH_SIZE = 200

REQUIRED_COLUMNS = {
    "DDInterID_A",
    "Drug_A",
    "DDInterID_B",
    "Drug_B",
    "Level",
}


def import_batch(supabase, batch):
    if not batch:
        return

    # Insert new pairs, but do not overwrite existing pairs.
    supabase.table("ddinter_interactions").upsert(
        list(batch.values()),
        on_conflict="ddinter_id_a,ddinter_id_b",
        ignore_duplicates=True,
        returning="minimal",
    ).execute()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Import records into Supabase",
    )
    args = parser.parse_args()

    files = [
        BASE_DIR / f"ddinter_downloads_code_{category}.csv"
        for category in CATEGORIES
    ]

    # Verify all files before starting
    missing_files = [str(f.name) for f in files if not f.exists()]

    if missing_files:
        raise FileNotFoundError(
            f"Missing CSV files: {missing_files}"
        )

    supabase = None

    if args.apply:
        load_dotenv(BASE_DIR / ".env")

        supabase = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_SECRET_KEY"],
        )

    print("=" * 50)
    print("DDInter Bulk Import")
    print("Mode:", "IMPORT" if args.apply else "DRY RUN")
    print("=" * 50)

    total_processed = 0
    total_skipped = 0
    total_submitted = 0

    for csv_file in files:
        print(f"\nProcessing: {csv_file.name}")

        batch = {}
        processed = 0
        skipped = 0
        submitted = 0

        with csv_file.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            reader = csv.DictReader(file)

            if not REQUIRED_COLUMNS.issubset(
                set(reader.fieldnames or [])
            ):
                raise ValueError(
                    f"Unexpected columns in {csv_file.name}: "
                    f"{reader.fieldnames}"
                )

            for row in reader:
                processed += 1

                id_a = (row["DDInterID_A"] or "").strip()
                id_b = (row["DDInterID_B"] or "").strip()
                drug_a = (row["Drug_A"] or "").strip()
                drug_b = (row["Drug_B"] or "").strip()
                severity = (row["Level"] or "").strip()

                if not all([id_a, id_b, drug_a, drug_b]):
                    skipped += 1
                    continue

                # Normalize drug-pair order
                if id_a > id_b:
                    id_a, id_b = id_b, id_a
                    drug_a, drug_b = drug_b, drug_a

                pair = (id_a, id_b)

                batch[pair] = {
                    "ddinter_id_a": id_a,
                    "drug_a": drug_a,
                    "ddinter_id_b": id_b,
                    "drug_b": drug_b,
                    "severity_level": severity,
                    "source": "DDInter",
                }

                if len(batch) >= BATCH_SIZE:
                    if args.apply:
                        import_batch(supabase, batch)

                    submitted += len(batch)
                    batch.clear()

            # Process final batch
            if batch:
                if args.apply:
                    import_batch(supabase, batch)

                submitted += len(batch)

        print(f"CSV rows read: {processed}")
        print(f"Invalid rows skipped: {skipped}")
        print(f"Valid pairs submitted: {submitted}")

        total_processed += processed
        total_skipped += skipped
        total_submitted += submitted

    print("\n" + "=" * 50)
    print("All seven datasets processed!")
    print("Total CSV rows read:", total_processed)
    print("Total invalid rows:", total_skipped)
    print("Total pairs submitted:", total_submitted)

    if args.apply:
        print("Import requests completed.")
        print("Database count must be verified separately.")
    else:
        print("Dry run complete. No database changes made.")

    print("=" * 50)


if __name__ == "__main__":
    main()
