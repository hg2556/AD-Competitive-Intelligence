import json
from pathlib import Path
from datetime import datetime, timezone

CATEGORIES = {
    "Potential clinical failure": [
        "did not meet",
        "failed to meet",
        "discontinu",
        "futility",
        "negative results",
        "clinical hold"
    ],
    "Potential clinical advancement": [
        "initiates phase",
        "initiation of phase",
        "first patient dosed",
        "advances into phase"
    ],
    "Potential positive clinical data": [
        "positive topline",
        "met its primary endpoint",
        "met the primary endpoint",
        "statistically significant"
    ],
    "Preclinical discovery": [
        "preclinical",
        "drug discovery",
        "ind-enabling",
        "development candidate"
    ],
    "Regulatory development": [
        "fda",
        "ema",
        "fast track",
        "breakthrough therapy",
        "regulatory approval"
    ],
    "Business development": [
        "licensing",
        "acquisition",
        "collaboration",
        "partnership"
    ],
    "Mechanistic evidence": [
        "target engagement",
        "biomarker",
        "mechanism",
        "blood-brain barrier",
        "pharmacodynamic"
    ],
    "Potential upcoming catalyst": [
        "upcoming",
        "expected readout",
        "anticipated results",
        "to present"
    ]
}

inputs = [
    ("data/company_news.json", "articles",
     "Company announcement"),
    ("data/pubmed.json", "articles",
     "Scientific literature")
]

events = []

for filename, key, source_type in inputs:

    path = Path(filename)

    if not path.exists():
        continue

    data = json.loads(path.read_text())

    for record in data.get(key, []):

        title = record.get("title", "")
        text = title.lower()

        categories = [
            category
            for category, terms in CATEGORIES.items()
            if any(term in text for term in terms)
        ]

        if not categories:
            continue

        events.append({
            "title": title,
            "company": record.get("company"),
            "date": (
                record.get("published")
                or record.get("date")
            ),
            "source_type": source_type,
            "categories": categories,
            "source": record.get("source"),
            "review_status": "Pending scientific review",
            "classification_method": "Keyword screening"
        })

output = Path("data/review_queue.json")

output.write_text(json.dumps({
    "last_updated": datetime.now(
        timezone.utc
    ).isoformat(),
    "total_events": len(events),
    "events": events
}, indent=2))

print(f"Intelligence events identified: {len(events)}")
