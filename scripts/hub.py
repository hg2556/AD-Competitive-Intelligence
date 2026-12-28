"""The Intelligence page and the platform status page. Both only display unified_db.py and pipeline.py output."""
from html import escape as h
from pathlib import Path
import hashlib, json, shutil

import pipeline

HERE = Path(__file__).parent
ROOT = 'https://neurodrugatlas.com/'


def document(path, title, summary, body, beacon, index=True, script=''):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{h(title)} | NeuroDrug Atlas</title><meta name="description" content="{h(summary)}"><meta name="robots" content="{"index" if index else "noindex"},follow">'
            f'<link rel="canonical" href="{ROOT}{path}"><link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/hub.css">{beacon}</head>'
            f'<body class="hub"><main><h1>{h(title)}</h1><p class="lead">{h(summary)}</p>{body}</main>{script}</body></html>')


def write(site, path, text):
    folder = site / path
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'index.html').write_text(text)


def table(headers, rows, label):
    head = ''.join(f'<th scope="col">{h(x)}</th>' for x in headers)
    body = ''.join('<tr>' + ''.join(f'<td data-label="{h(n)}">{x}</td>' for n, x in zip(headers, row)) + '</tr>' for row in rows)
    return f'<div class="scroll" tabindex="0" role="region" aria-label="{h(label)}"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def intelligence(site, feed, beacon):
    version = hashlib.sha256((HERE / 'hub.js').read_bytes()).hexdigest()[:12]
    tiers = ''.join(f'<option value="{h(k)}">{h(v)}</option>' for k, v in feed['tiers'].items())
    kinds = ''.join(f'<option>{h(k)}</option>' for k in feed['kinds'] if any(r['kind'] == k for r in feed['records']))
    c = feed['counts']
    body = f'''<nav class="views" aria-label="Views"><a href="#latest">Latest</a><a href="#week">This week</a><a href="#calendar">Trial calendar</a></nav>
<div class="filters"><label>Search<input id="q" type="search" placeholder="Drug, company, trial ID"></label>
<label class="updates">Type<select id="kind"><option value="">All types</option>{kinds}</select></label>
<label class="updates">Period<select id="period"><option value="">All available dates</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option></select></label><label class="updates">Source<select id="tier"><option value="">Primary and registry</option><option value="all">All, including news coverage</option>{tiers}</select></label>
<label class="updates check"><input id="broad" type="checkbox"> Include items not specific to Alzheimer’s</label></div>
<div class="brief-tools" aria-label="Research exports"><div><strong>Build your research brief</strong><p class="note" id="brief-note">Select events below to include their dates, evidence labels and original sources. No login required; selection stays in this page.</p></div><div class="brief-actions"><button id="brief-export" type="button" disabled>Download selected brief</button><button id="csv-export" type="button" disabled>Export filtered CSV</button><button id="brief-clear" type="button" disabled>Clear selection</button></div><p id="brief-status" role="status"></p></div>
<p id="count" role="status">Loading updates…</p><div id="list"></div><button id="more" hidden>Show more</button>
<noscript><p>This list needs JavaScript. The same data: <a href="/data/feed.json">feed.json</a>.</p></noscript>
<details><summary>How this list is built</summary><p>{c["collected"]} items were collected for the last {feed["window_days"]} days. {c["merged"]} repeats were merged into {c["published"]} updates. {c["held"].get("off topic", 0)} off-topic and {c["held"].get("undated", 0)} undated items were left out.</p>
<p><b>Primary source</b> means a company newsroom, SEC filing or publication. <b>Registry record</b> means ClinicalTrials.gov. <b>Secondary coverage</b> is reporting by others. A <b>screened lead</b> was found by keyword and is not confirmed. Source labels do not mean that the Atlas has independently checked the claim itself.</p>
<p><a href="/data/feed.json">Download the feed</a></p></details>
<p class="note">Want this by email? <a href="/#atlas/home">Sign in on the home page</a> and choose weekly delivery.</p>'''
    write(site, 'intelligence/', document('intelligence/', 'Intelligence', 'Alzheimer’s drug development updates, one entry per event, newest first. Primary and registry sources are shown by default.',
                                          body, beacon, script=f'<script defer src="/hub.js?v={version}"></script>'))


def share(value):
    return f'{value["count"]} of {value["total"]} ({value["percent"]}%)'


def evidence_queue(release):
    """Historical baseline cohort and source coverage gaps; machine claims separate."""
    def link(url, text):
        return f'<a href="{h(url)}">{h(text)}</a>' if str(url or '').startswith('https://') else h(text)
    programs = [[f'<a href="/drugs/{h(r["id"])}/">{h(r["asset"])}</a>', ' · '.join(link(x['source'], f'{x["id"]} {x["status"] or "unknown"}') for x in r['links']) or 'No linked study',
                 h(r['evidence_state'])] for r in release['baseline']]
    companies = [[h(r['name']), link(r['official'], 'Company website') if r['official'] else 'Unknown', h(str(r['news_status']).replace('_', ' '))] for r in release['source_queue']]
    warnings = ''.join(f'<li>{h(x["message"])}</li>' for x in release['validation_issues'])
    return (f'<h2>Evidence work</h2><p><a href="/quality/#autonomous-scientific-review">Autonomous scientific review: checked facts and unresolved claims</a></p><details><summary>Historical baseline cohort (not an outstanding task count) · {len(programs)}</summary>{table(["Program", "Linked studies", "Evidence"], programs, "Baseline programs")}</details>'
            f'<details><summary>Directory names without a collected newsroom · {len(companies)}</summary>{table(["Name", "Website", "Newsroom"], companies, "Source queue")}</details>'
            + (f'<details><summary>Validation warnings · {len(release["validation_issues"])}</summary><ul>{warnings}</ul></details>' if warnings else ''))


def health(site, db, state, release, beacon):
    quality, labels = db['quality'], db['labels']
    rows = []
    for item in pipeline.STEPS:
        past = state['steps'].get(item['name'])
        if item['service'] == 'publication':
            continue
        status = {'ok': 'Complete', 'reused': 'Reused recent data', 'failed': 'Failed, earlier data kept'}.get(past and past['status'], 'No run recorded')
        rows.append([h(pipeline.SERVICES[item['service']]), h(item['name'].capitalize()),
                     f'<span class="{"bad" if past and past["status"] == "failed" else ""}">{status}</span>' + (f'<br><small>{h(past["error"])}</small>' if past and past.get('error') else ''),
                     h((past or {}).get('last_success') or 'Not recorded')[:16].replace('T', ' '), h(str((past or {}).get('seconds', ''))) + ('<br>'+h(past['rollback']) if past and past.get('rollback') else '')])
    failed = [r for r in rows if 'class="bad"' in r[2]]
    recorded = [r for r in rows if 'No run recorded' not in r[2]]
    if not recorded:
        lead = 'No automated run has been recorded yet.'
    elif failed:
        lead = f'{len(failed)} of {len(rows)} steps failed in the latest run. Their earlier data stay in use.'
    else:
        lead = 'Every step recorded in the latest run completed.'
    s = quality['sources']
    coverage = [['Any primary source, including the trial registry', s['any_primary']], ['Company website, newsroom or SEC filing', s['company_or_filing']],
                ['Official company or pipeline page checked', s['pipeline']], ['Newsroom items collected', s['news']], ['SEC filings matched', s['filings']]]
    checks = [['Programs with an explicit verification result', quality['explicit_outcome']], ['Programs with a source link', quality['source_link']],
              ['Programs linked to a registered trial', quality['registry_link']], ['Linked trials that clearly name the drug', quality['identity']]]
    proposals = db['proposals']
    body = f'''<p><b>{h(lead)}</b> Data as of {h(db["updated"][:16].replace("T", " "))} UTC.</p>
<h2>Verification of {quality["programs"]} programs</h2>{table(["Result", "Programs", "Meaning"], [[h(labels["verification"][k]), str(n), h(labels["meaning"][k])] for k, n in sorted(quality["verification"].items(), key=lambda x: -x[1])], "Verification results")}
<h2>Evidence links</h2>{table(["Measure", "Result"], [[h(k), share(v)] for k, v in checks], "Evidence links")}
<h2>Source coverage of {s["monitored"]} monitored companies</h2><p>The target is 95%. Each kind of source is counted separately, because a trial record is not a substitute for a company’s own disclosure.</p>{table(["Source", "Companies covered"], [[h(k), share(v)] for k, v in coverage], "Source coverage")}
{evidence_queue(release)}
<h2>Changes proposed for review · {len(proposals)}</h2><p>The registry disagrees with the recorded stage or status. Recorded stage and status are retained; automated trial-level facts appear separately. Authorized approval remains optional.</p><details><summary>Show proposals</summary>{table(["Program", "Field", "Recorded", "Registry", "Evidence"], [[f'<a href="/drugs/{h(p["program"])}/">{h(p["asset"])}</a>', h(p["field"]), h(p["current"]), h(p["registry"]), f'<a href="{h(p["evidence"])}">{h(p["trial"])}</a>'] for p in proposals], "Proposals")}</details>
<h2>Automation</h2><p>Latest recorded ingestion and build steps; publication outcome and scheduled alert status are verified in GitHub Actions. A successful collector can still have individual source gaps.</p>{table(["Service", "Step", "Latest result", "Last success, UTC", "Seconds"], rows, "Automation steps")}
<p>{'<a href="/data/pipeline_health.json">Run history</a> · ' if state["runs"] else ''}<a href="/data/atlas_db.json">Unified database</a> · <a href="/data/release-quality.json">Source checksums</a></p>'''
    write(site, 'health/', document('health/', 'Platform status', 'What the Atlas checked, what it could not check, and when each source last worked.', body, beacon, index=False))


def build(site, beacon):
    read = lambda name: json.loads((site / 'data' / name).read_text())
    for name in ('hub.css', 'hub.js'):
        shutil.copy(HERE / name, site / name)
    intelligence(site, read('feed.json'), beacon)
    path = site / 'data/pipeline_health.json'
    health(site, read('atlas_db.json'), json.loads(path.read_text()) if path.exists() else dict(steps={}, runs=[]),
           read('release-quality.json'), beacon)
    # The former coverage page is now part of the status page.
    quality=site/'quality/index.html'
    # Preserve the existing recovery page, and link the complementary operations view.
    health_page=site/'health/index.html'
    health_page.write_text(health_page.read_text().replace('</main>','<p><a href="/quality/">Drug-level evidence recovery, publication links and completeness</a></p></main>'))
    quality.write_text(quality.read_text().replace('</main>','<p><a href="/health/">Automation health and canonical verification results</a></p></main>'))
    sitemap = site / 'sitemap.xml'
    sitemap.write_text(sitemap.read_text().replace('</urlset>', f'<url><loc>{ROOT}intelligence/</loc></url></urlset>'))
    print('Intelligence and platform status pages built')
