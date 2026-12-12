import json
import time
import os
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

EMAIL = os.environ["SEC_EMAIL"]

HEADERS = {
    "User-Agent": f"ADIntelligencePlatform {EMAIL}",
    "Accept": "application/json"
}

def fetch(url):
    time.sleep(0.3)

    request = urllib.request.Request(
        url, headers=HEADERS
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)

companies = json.loads(
    Path("config/companies.json").read_text()
)

tickers = fetch(
    "https://www.sec.gov/files/company_tickers.json"
)

lookup = {
    v["ticker"].upper(): v["cik_str"]
    for v in tickers.values()
}

filings = []
unmatched = []

for company in companies:

    ticker = company.get("ticker")

    if not ticker or ticker.upper() not in lookup:
        unmatched.append(company["company"])
        continue

    cik = lookup[ticker.upper()]

    data = fetch(
        f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    )

    recent = data.get("filings", {}).get("recent", {})

    for i, form in enumerate(recent.get("form", [])):

        if form not in [
            "8-K", "10-K", "10-Q",
            "6-K", "20-F", "S-1"
        ]:
            continue

        accession = recent["accessionNumber"][i]
        document = recent["primaryDocument"][i]

        filings.append({
            "company": company["company"],
            "ticker": ticker,
            "form": form,
            "date": recent["filingDate"][i],
            "accession": accession,
            "source": (
                f"https://www.sec.gov/Archives/edgar/data/"
                f"{cik}/{accession.replace('-', '')}/{document}"
            ),
            "review_status": "Pending review"
        })

path = Path("data/sec_filings.json")
path.parent.mkdir(exist_ok=True)

path.write_text(json.dumps({
    "last_updated": datetime.now(timezone.utc).isoformat(),
    "total_filings": len(filings),
    "unmatched_companies": unmatched,
    "filings": filings
}, indent=2))

print(f"SEC filings retrieved: {len(filings)}")
