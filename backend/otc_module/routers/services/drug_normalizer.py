
import requests

RXNORM_BASE = "https://rxnav.nlm.nih.gov/REST"


def get_json(url, params=None):
    response = requests.get(
        url,
        params=params,
        timeout=10
    )
    response.raise_for_status()
    return response.json()


def normalize_drug(drug_name):
    name = " ".join(drug_name.strip().split())

    if not name:
        return {
            "input_name": drug_name,
            "status": "not_found",
            "ingredients": []
        }

    lookup = get_json(
        f"{RXNORM_BASE}/rxcui.json",
        {"name": name, "search": 2}
    )

    rx_ids = lookup.get(
        "idGroup", {}
    ).get("rxnormId", [])

    if not rx_ids:
        return {
            "input_name": name,
            "status": "not_found",
            "ingredients": []
        }

    if len(rx_ids) != 1:
        return {
            "input_name": name,
            "status": "ambiguous",
            "candidate_rxcuis": rx_ids,
            "ingredients": []
        }

    rxcui = rx_ids[0]

    related = get_json(
        f"{RXNORM_BASE}/rxcui/{rxcui}/related.json",
        {"tty": "IN+MIN+PIN"}
    )

    groups = related.get(
        "relatedGroup", {}
    ).get("conceptGroup", [])

    ingredients = []

    for group in groups:
        if group.get("tty") not in ("IN", "MIN", "PIN"):
            continue

        for item in group.get("conceptProperties", []):
            ingredients.append({
                "name": item["name"],
                "rxcui": item["rxcui"],
                "type": group["tty"]
            })

    ingredients = list({
        item["rxcui"]: item
        for item in ingredients
    }.values())

    return {
        "input_name": name,
        "rxcui": rxcui,
        "ingredients": ingredients,
        "status": (
            "identified"
            if ingredients
            else "unresolved"
        ),
        "source": "RxNorm"
    }
