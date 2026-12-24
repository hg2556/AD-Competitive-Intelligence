import json
import time
import os
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"

QUERY = """
(Alzheimer*[Title/Abstract])
AND
(
clinical trial[Title/Abstract]
OR therapeutic*[Title/Abstract]
OR drug development[Title/Abstract]
OR target engagement[Title/Abstract]
OR preclinical[Title/Abstract]
OR drug discovery[Title/Abstract]
OR treatment failure[Title/Abstract]
)
"""

def request(endpoint, params):
    params["tool"] = "ADIntelligencePlatform"
    params["retmode"] = "json"

    if os.getenv("NCBI_EMAIL"):
        params["email"] = os.environ["NCBI_EMAIL"]

    url = BASE + endpoint + "?" + urllib.parse.urlencode(params)

    time.sleep(0.5)

    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=35) as response:
                value=json.load(response)
            if value.get('error') or value.get('ERROR'):raise ValueError('PubMed response error')
            return value
        except (OSError,ValueError):
            if attempt==2:raise
            time.sleep(2**attempt)


search = request("esearch.fcgi", {
    "db": "pubmed",
    "term": QUERY,
    "reldate": 30,
    "datetype": "edat",
    "retmax": 500,
    "sort": "pub date"
})

ids = search["esearchresult"]["idlist"]
articles = []

for start in range(0, len(ids), 100):
    batch = ids[start:start + 100]

    result = request("esummary.fcgi", {
        "db": "pubmed",
        "id": ",".join(batch)
    })["result"]

    for pmid in batch:
        article = result.get(pmid, {})

        if not article.get("title"):
            continue

        articles.append({
            "pmid": pmid,
            "title": article.get("title"),
            "journal": article.get("fulljournalname"),
            "date": article.get("pubdate"),
            "publication_types": article.get("pubtype", []),
            "authors": [
                a["name"]
                for a in article.get("authors", [])
            ],
            "source": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "review_status": "Pending scientific review"
        })

if ids and len(articles)<len(ids):raise RuntimeError('Partial PubMed metadata response; retaining previous snapshot')
if not ids:raise RuntimeError('Empty PubMed response; previous snapshot retained')

path = Path("data/pubmed.json")
path.parent.mkdir(exist_ok=True)

previous = {}

if path.exists():
    old = json.loads(path.read_text())
    previous = {
        a["pmid"]: a
        for a in old.get("articles", [])
    }

new_articles = [
    a for a in articles
    if a["pmid"] not in previous
]

for article in articles:
    if article["pmid"] not in previous:
        previous[article["pmid"]] = article

path.write_text(json.dumps({
    "last_updated": datetime.now(timezone.utc).isoformat(),
    "total_articles": len(previous),
    "new_articles": len(new_articles),
    "search_window_days": 30,
    "search_result_count": int(search["esearchresult"]["count"]),
    "retrieval_limit": 500,
    "articles": list(previous.values())
}, indent=2))

print(f"New publications: {len(new_articles)}")
