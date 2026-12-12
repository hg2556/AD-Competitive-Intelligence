import json
import hashlib
import re
import html
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone

NOW = datetime.now(timezone.utc).isoformat()

sources = json.loads(
    Path("config/company_sources.json").read_text()
)

path = Path("data/company_news.json")
path.parent.mkdir(exist_ok=True)

previous = {}

if path.exists():
    old = json.loads(path.read_text())
    previous = {
        item["id"]: item
        for item in old.get("articles", [])
    }

source_status = []
new_count = 0

def clean(text):
    return html.unescape(
        re.sub(r"<[^>]+>", " ", text or "")
    ).strip()

for company in sources:

    name = company["company"]
    url = company.get("rss")

    if not url:
        source_status.append({
            "company": name,
            "status": "Manual review required",
            "source": company["source_page"]
        })
        continue

    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "ADIntelligencePlatform/1.0"
            }
        )

        with urllib.request.urlopen(
            request, timeout=45
        ) as response:
            root = ET.fromstring(response.read())

        items = root.findall(".//item")

        if not items:
            raise ValueError("No RSS items found")

        matched = 0

        for item in items:

            title = clean(item.findtext("title"))
            description = clean(
                item.findtext("description")
            )
            link = item.findtext("link") or ""
            date = item.findtext("pubDate") or ""

            if not link:
                continue

            text = (title + " " + description).lower()

            keywords = [
                k for k in company["keywords"]
                if k.lower() in text
            ]

            if not keywords:
                continue

            matched += 1

            record_id = hashlib.sha256(
                (name + link).encode()
            ).hexdigest()[:20]

            if record_id in previous:
                continue

            previous[record_id] = {
                "id": record_id,
                "company": name,
                "title": title,
                "published": date,
                "first_detected": NOW,
                "matched_keywords": keywords,
                "source": link,
                "review_status": "Pending review"
            }

            new_count += 1

        source_status.append({
            "company": name,
            "status": "Success",
            "items_retrieved": len(items),
            "relevant_items": matched
        })

    except Exception as error:

        source_status.append({
            "company": name,
            "status": "Collection failed",
            "error": str(error)
        })

path.write_text(json.dumps({
    "last_checked": NOW,
    "total_articles": len(previous),
    "new_articles": new_count,
    "source_status": source_status,
    "articles": list(previous.values())
}, indent=2))

print(f"New company announcements: {new_count}")
