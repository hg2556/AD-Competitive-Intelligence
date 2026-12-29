import json
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

DRUGS = [
    "lecanemab",
    "donanemab",
    "aducanumab",
    "donepezil",
    "memantine",
    "rivastigmine",
    "galantamine",
    "brexpiprazole",
    "benzgalantamine",
    "auvelity"
]
# Combination products are found by brand, because their ingredients have many other listings.
BRANDS = {"auvelity"}

records = []

for drug in DRUGS:

    params = {
        "search": f'openfda.{"brand" if drug in BRANDS else "generic"}_name:"{drug}"',
        "limit": 99
    }

    url = (
        "https://api.fda.gov/drug/drugsfda.json?"
        + urllib.parse.urlencode(params)
    )

    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            data = json.load(response)

    except urllib.error.HTTPError as error:
        if error.code == 404:
            continue
        raise

    for item in data.get("results", []):

        records.append({
            "drug": drug,
            "application_number": item.get("application_number"),
            "sponsor": item.get("sponsor_name"),
            "submissions": item.get("submissions", []),
            "products": item.get("products", []),
            "source": url,
            "review_status": "Pending indication verification"
        })

if not records:
    raise RuntimeError("No FDA records retrieved.")

path = Path("data/fda.json")
path.parent.mkdir(exist_ok=True)

path.write_text(json.dumps({
    "last_updated": datetime.now(timezone.utc).isoformat(),
    "total_records": len(records),
    "tracked_drugs": DRUGS,
    "records": records
}, indent=2))

print(f"FDA records retrieved: {len(records)}")
