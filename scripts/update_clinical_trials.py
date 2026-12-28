from master_outcomes import summary
from registry_identity import details
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone

BASE_URL = "https://clinicaltrials.gov/api/v2/studies"

params = {
    "query.cond": "Alzheimer Disease",
    "pageSize": 100,
    "format": "json"
}

trials = {}

while True:
    url = BASE_URL + "?" + urllib.parse.urlencode(params)

    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=40) as response:
                data = json.load(response)
            if not isinstance(data.get('studies'),list):raise ValueError('Registry result missing')
            break
        except (OSError,ValueError):
            if attempt==2:raise
            time.sleep(2**attempt)


    for study in data.get("studies", []):
        protocol = study.get("protocolSection", {})
        identity = protocol.get("identificationModule", {})
        status = protocol.get("statusModule", {})
        design = protocol.get("designModule", {})
        sponsor = protocol.get("sponsorCollaboratorsModule", {})
        arms = protocol.get("armsInterventionsModule", {})

        if design.get("studyType") != "INTERVENTIONAL":
            continue

        interventions = [
            i.get("name", "")
            for i in arms.get("interventions", [])
            if i.get("type") in ["DRUG", "BIOLOGICAL", "GENETIC"]
        ]

        if not interventions:
            continue

        nct_id = identity.get("nctId")
        if not nct_id:
            continue

        trials[nct_id] = {
            "nct_id": nct_id,
            "master_results": summary(study),
            "countries": sorted({x["country"] for x in protocol.get("contactsLocationsModule",{}).get("locations",[]) if x.get("country")}),
            "secondary": identity.get("secondaryIdInfos",[]),
            "conditions": protocol.get("conditionsModule",{}).get("conditions",[]),
            "title": identity.get("briefTitle"),
            "company": sponsor.get("leadSponsor", {}).get("name"),
            "phase": design.get("phases", []),
            "status": status.get("overallStatus"),
            "interventions": interventions,
            "intervention_details": details(arms),
            "primary_completion": status.get(
                "primaryCompletionDateStruct", {}
            ),
            "actual_start": (status.get("startDateStruct") or {}).get("date") if (status.get("startDateStruct") or {}).get("type")=="ACTUAL" else None,
            "last_update": status.get(
                "lastUpdatePostDateStruct", {}
            ).get("date"),
            "source": f"https://clinicaltrials.gov/study/{nct_id}"
        }

    token = data.get("nextPageToken")

    if not token:
        break

    if token==params.get('pageToken'):raise ValueError('Repeated registry page token')
    params["pageToken"] = token

path = Path("data")
path.mkdir(exist_ok=True)

output = path / "clinical_trials.json"
previous = {}

if output.exists():
    old = json.loads(output.read_text())
    previous = {t["nct_id"]: t for t in old.get("trials", [])}

if not trials or (previous and len(trials)<.90*len(previous)):raise ValueError('Registry snapshot unexpectedly small; retaining previous data')

changes = []

for nct_id, trial in trials.items():
    if nct_id not in previous:
        changes.append({
            "nct_id": nct_id,
            "type": "Newly tracked trial"
        })
    else:
        for field in ["phase", "status", "primary_completion"]:
            if trial[field] != previous[nct_id].get(field):
                changes.append({
                    "nct_id": nct_id,
                    "field": field,
                    "old": previous[nct_id].get(field),
                    "new": trial[field]
                })

if not trials or len(trials)<0.85*len(previous):
    raise RuntimeError("Empty registry or unexpected loss above 15%; refusing to overwrite.")

timestamp = datetime.now(timezone.utc).isoformat()

output.write_text(json.dumps({
    "last_updated": timestamp,
    "total_trials": len(trials),
    "trials": list(trials.values())
}, indent=2))

(path / "latest_changes.json").write_text(json.dumps({
    "checked_at": timestamp,
    "changes": changes
}, indent=2))

print(f"Retrieved {len(trials)} trials; {len(changes)} changes.")
