
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()


def verify_otc_catalog(product_ndcs):
    """Verify product NDCs against the Supabase OTC catalog."""

    ndcs = list(dict.fromkeys(
        ndc.strip()
        for ndc in product_ndcs
        if isinstance(ndc, str) and ndc.strip()
    ))

    if not ndcs:
        return {
            "verified_products": [],
            "missing_ndcs": [],
            "catalog_status": "no_products_requested"
        }

    try:
        supabase = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_SECRET_KEY"]
        )

        response = (
            supabase.table("otc_products")
            .select(
                "product_ndc,brand_name,generic_name,"
                "active_ingredients,marketing_category"
            )
            .in_("product_ndc", ndcs)
            .execute()
        )

        products = response.data or []
        found = {p["product_ndc"] for p in products}

        return {
            "verified_products": products,
            "missing_ndcs": [
                ndc for ndc in ndcs if ndc not in found
            ],
            "catalog_status": "lookup_completed",
            "safety_screened": False,
            "approved_recommendations": []
        }

    except Exception as exc:
        return {
            "verified_products": [],
            "missing_ndcs": [],
            "catalog_status": "lookup_failed",
            "error": type(exc).__name__,
            "safety_screened": False,
            "approved_recommendations": []
        }
