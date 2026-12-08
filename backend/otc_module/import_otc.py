import os
import json
import zipfile
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_SECRET_KEY"]
)
zip_files = list(Path(".").glob("*.zip"))

if len(zip_files) != 1:
    raise RuntimeError(
        "Place exactly one FDA NDC ZIP file in this folder."
    )
total = 0
batch = {}

print("Starting FDA OTC medication import...")

# Open the FDA ZIP file
with zipfile.ZipFile(zip_files[0]) as archive:
    for filename in archive.namelist():

        if not filename.endswith(".json"):
            continue

        with archive.open(filename) as file:
            data = json.load(file)

        # Process medications
        for drug in data.get("results", []):

            if drug.get("product_type") != "HUMAN OTC DRUG":
                continue

            ndc = drug.get("product_ndc")

            if not ndc:
                continue

            # Using NDC as the dictionary key
            # prevents duplicate IDs in each batch
            batch[ndc] = {
                "product_ndc": ndc,
                "brand_name": drug.get("brand_name"),
                "generic_name": drug.get("generic_name"),
                "active_ingredients": drug.get(
                    "active_ingredients", []
                ),
                "dosage_form": drug.get("dosage_form"),
                "route": drug.get("route", []),
                "marketing_category": drug.get(
                    "marketing_category"
                ),
                "labeler_name": drug.get("labeler_name")
            }

            # Upload 200 unique medications at a time
            if len(batch) >= 200:

                records = list(batch.values())

                supabase.table("otc_products").upsert(
                    records,
                    on_conflict="product_ndc"
                ).execute()

                total += len(records)

                print("Imported:", total)

                batch = {}

# Upload remaining medications
if batch:

    records = list(batch.values())

    supabase.table("otc_products").upsert(
        records,
        on_conflict="product_ndc"
    ).execute()

    total += len(records)

print("Import complete!")
print("Total processed OTC records:", total)
