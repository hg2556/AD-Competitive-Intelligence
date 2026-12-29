"""Decision pages built from data the Atlas already holds: drug briefs, landscape, readouts to watch and trial design check.

Everything here is a count, a date or a quoted registry field. Nothing is scored, predicted or ranked by merit.
launch.py calls build() after the other page builders.
"""
from collections import defaultdict
from datetime import date
from html import escape as h
from pathlib import Path
from statistics import median, quantiles
from urllib.parse import quote
import hashlib, json, re, shutil
from unified_db import ad_trial
import verification

HERE = Path(__file__).parent
ONGOING = {'RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION', 'NOT_YET_RECRUITING'}
STAGES = ['Preclinical', 'Phase 1', 'Phase 2', 'Phase 3', 'Approved']
WINDOW = 18   # months ahead on the readouts page
# Outcome measures named in the registry's primary outcomes. Text matches only.
MEASURES = [
    ('CDR-SB', r'CDR[- ]?SB|clinical dementia rating.{0,30}sum of boxes'), ('ADAS-Cog', r'ADAS'), ('ADCS-ADL', r'ADCS.?ADL|activities of daily living'), ('iADRS', r'iADRS|integrated alzheimer'),
    ('PACC', r'PACC|preclinical alzheimer.{0,3} cognitive composite'), ('MMSE', r'MMSE|mini.?mental'),
    ('Agitation or behavior', r'agitation|CMAI|neuropsychiatric|\bNPI|psychosis|behavio'),
    ('Amyloid PET', r'amyloid.{0,40}(?:PET|plaque|positron|burden|centiloid)|(?:PET|positron|centiloid).{0,40}amyloid'),
    ('Tau PET or tau biomarker', r'tau.{0,30}PET|PET.{0,30}tau|p-?tau|t-?tau|MTBR|CSF tau|total tau'),
    ('Safety', r'adverse event|safety|tolerab|TEAE|\bSAE|ARIA'), ('Drug levels', r'\bCmax|\bAUC|pharmacokinetic|concentration'),
]
ENTRY = [('Amyloid confirmation', r'amyloid.{0,60}(?:positiv|PET|CSF|patholog|confirm|burden)|(?:positiv|PET|CSF|evidence).{0,60}amyloid'), ('Tau measure', r'\btau\b'),
         ('APOE genotype', r'apo ?e|apolipoprotein e'), ('MMSE score', r'MMSE|mini.?mental'), ('CDR score', r'\bCDR\b|clinical dementia rating'), ('MRI exclusion', r'\bMRI\b|microh(?:a?)emorrhage')]
SCALES = r'CDR|dementia rating|ADAS|iADRS|integrated alzheimer|ADCS|daily living|MMSE|mini.?mental|CMAI|agitation|neuropsychiatric|PACC'


def link(url, text):
    if str(url or '').startswith('https://'):
        return f'<a href="{h(url, quote=True)}" target="_blank" rel="noopener noreferrer">{h(str(text))}</a>'
    return h(str(text))


def plain(text):
    return str(text or 'Not reported').replace('_', ' ').lower().capitalize()


def phase(trial):
    found = sorted({int(x) for p in trial.get('phase') or [] for x in re.findall(r'[1-4]', p)})
    return 'Phase ' + '/'.join(map(str, found)) if found else 'Phase not given'


def top_phase(trial):
    return max((int(x) for p in trial.get('phase') or [] for x in re.findall(r'[1-4]', p)), default=0)


def months(a, b):
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def later(month, count):
    total = int(month[:4]) * 12 + int(month[5:7]) - 1 + count
    return '%04d-%02d' % (total // 12, total % 12 + 1)


def nice(month):
    return date(int(month[:4]), int(month[5:7]), 1).strftime('%b %Y') if re.match(r'\d{4}-\d\d', str(month or '')) else 'Not given'


def measures(texts):
    text = ' | '.join(texts)
    return [name for name, pattern in MEASURES if re.search(pattern, text, re.I)]


def stage(drug):
    text = drug['stage']
    if text.startswith('Approved'):
        return 'Approved'
    found = re.search(r'Phase ([123])', text)
    return 'Phase ' + max(x for a in re.findall(r'Phase ([1-3](?:/[1-3])?)',text) for x in a.split('/')) if found else 'Preclinical'


def stopped(drug):
    """Recorded as stopped or negative, or every matching registered study stopped."""
    return bool(re.search(r'stopped|negative|legacy|discontinu|withdrawn', drug['stage'] + ' ' + drug['recorded_status'], re.I)) or drug['verification']['state'] == 'registry_stopped'


def names_drug(asset):
    """Pattern test for a study's interventions. Every part of a combination must appear. Short names are skipped."""
    parts = [[n.strip() for n in [re.split(r'\s*\(', part)[0], *re.findall(r'\(([^)]+)\)', part)] if len(n.strip()) >= 5] for part in asset.split('+')]
    if not all(parts):
        return lambda text: False
    tests = [re.compile('|'.join(r'(?<![a-z0-9])' + re.escape(n) + r'(?![a-z0-9])' for n in names), re.I) for names in parts]
    return lambda text: all(t.search(text) for t in tests)


class Data:
    def __init__(self, site):
        read = lambda name: json.loads((site / 'data' / (name + '.json')).read_text())
        self.db, self.feed, master = read('atlas_db'), read('feed'), read('master')
        self.today = self.db['updated'][:10]
        self.month = self.today[:7]
        self.trials = {t['nct_id']: t for t in read('clinical_trials')['trials']}
        self.checks = {t['nct_id']: t for t in read('registry_checks')['records']}
        self.details = {t['nct_id']: t for t in read('clinical_results')['records']}
        self.drugs = {d['id']: d for d in self.db['drugs']}
        self.companies = {c['name']: c for c in self.db['companies']}
        self.cases = {c['id']: c for c in self.db['comparisons']}
        self.papers = {x['id']: [p for p in x['publications'] or [] if isinstance(p, dict)] for x in master['science']}
        self.ci, self.safety = defaultdict(list), defaultdict(list)
        for row in master['ci']:
            self.ci[row['trial']].append(row)
        for row in master['safety']:
            self.safety[row['trial']].append(row)
        self.linked = defaultdict(list)
        self.other = {}
        self.confirmed_links = defaultdict(list)
        for d in self.db['drugs']:
            for t in d['trials']:
                self.linked[t].append(d['id'])
                rec=self.checks.get(t) or self.trials.get(t) or {}
                # A linked ID alone is not evidence of drug identity or indication.
                alias_names=[dict(name=d['name'],match=a) for a in d.get('aliases_plain',[]) if a and '+' not in d['name']]
                if ad_trial(dict(rec,status='')) and verification.identity(d['name'],rec,alias_names):
                    self.confirmed_links[t].append(d['id'])
            test = names_drug(d['name'])
            self.other[d['id']] = [i for i, t in self.trials.items() if i not in d['trials'] and ad_trial(dict(t,status='')) and test(' | '.join(t.get('interventions') or []))]

    def study(self, nct):
        """One merged view. The dated registry check wins over the daily list when both exist."""
        listed, check = self.trials.get(nct, {}), self.checks.get(nct, {})
        done = listed.get('primary_completion') or {}
        newest=check if str(check.get('posted') or '')>=str(listed.get('last_update') or '') else listed
        return dict(id=nct, title=newest.get('title') or check.get('title') or listed.get('title') or nct, status=newest.get('status') or check.get('status') or listed.get('status'), phase=newest.get('phase') or check.get('phase') or listed.get('phase') or [],
                    count=(check.get('enrollment') or {}).get('count'), endpoints=[e for e in check.get('endpoints') or [] if e], start=listed.get('actual_start') or '', end=done.get('date') or '',
                    estimated=done.get('type') != 'ACTUAL', sponsor=listed.get('company') or check.get('sponsor') or '', results=bool(check.get('results') or listed.get('master_results')),
                    reason=re.sub(r'\\(?=\W)', '', check.get('reason') or ''), updated=max(str(listed.get('last_update') or ''), str(check.get('posted') or '')))

    def cash(self, name):
        """(month that reported cash reaches, months, source), using the runway already checked in unified_db.py."""
        finance = (self.companies.get(name) or {}).get('finance') or {}
        runway = finance.get('runway')
        if not finance.get('current') or not runway or not finance.get('cash'):
            return None
        return dict(company=name, until=later(finance['cash']['end'], int(runway['months'])), months=runway['months'], url=finance['cash']['url'], securities=runway['securities_included'])

    def precedents(self, drug):
        """Comparisons that name this program first, then others in the same category."""
        direct = [self.cases[i] for i in drug['comparisons'] if i in self.cases]
        near = [c for c in self.db['comparisons'] if c not in direct and set(c['categories']) & set(drug['categories'])]
        return direct, near


def page(site, path, title, lead, body, beacon, script=''):
    import hub
    hub.write(site, path, hub.document(path, title, lead, body, beacon, script=script).replace('<link rel="stylesheet" href="/hub.css">', '<link rel="stylesheet" href="/hub.css"><link rel="stylesheet" href="/insights.css">'))


def short(text):
    return text.split(';')[0].strip()


def case_link(case):
    return f'<a href="{h(case["page"])}">{h(short(case["earlier"]))}</a>: {h(case["observed"])}' + ('' if case['review'] == 'curated' else ' <small>(source-linked hypothesis; no expert approval)</small>')


# --- Drug briefs ---------------------------------------------------------------------------------------------------

def result_rows(data, ids):
    rows, seen = [], set()
    for nct in ids:
        for r in data.ci[nct]:
            low, value, high = (list(r['ci']) + [None] * 3)[:3]
            key = (nct, r['title'], tuple(r['arms']))
            if None in (low, value, high) or not re.search(SCALES, r['title'], re.I) or len(r['arms']) < 2 or key in seen:
                continue
            seen.add(key)
            rows.append([link(r['source'], nct), h(re.sub(r'^.*?Period:\s*', '', r['title'])), h(' vs '.join(re.sub(r'^.*?Period:\s*', '', a) for a in r['arms'])),
                         f'{value:g} ({low:g} to {high:g})<br><small>{h(r["metric"] or "")}{" · P " + h(str(r["p"])) if r["p"] else ""}</small>'])
    return rows


def safety_rows(data, ids):
    rows = []
    for nct in ids:
        for r in data.safety[nct]:
            hit, total = r['serious'] if r.get('serious') else (None, None)
            dead, base = r['deaths'] if r.get('deaths') else (None, None)
            share = lambda a, b: f'{a} of {b} ({100 * a / b:.1f}%)' if a is not None and b else 'Not reported'
            rows.append([link(r['source'], nct), h(r['arm']), share(hit, total), share(dead, base)])
    return rows


def fold(label, table, rows, size):
    """Keep a brief short: the first rows are open, the rest fold away."""
    head, rest = rows[:size], rows[size:]
    return table(head) + (f'<details><summary>{len(rest)} more {label if len(rest) > 1 else label.rstrip("s")}</summary>{table(rest)}</details>' if rest else '')


def brief(data, drug):
    from hub import table
    linked = [data.study(t) for t in drug['trials']]
    confirmed = [t for t in linked if drug['id'] in data.confirmed_links.get(t['id'],[])]
    unconfirmed = [t for t in linked if t not in confirmed]
    others = sorted((data.study(t) for t in data.other[drug['id']]), key=lambda t: (-top_phase(t), t['id']))
    # The developer's own Phase 3 trials belong beside the linked ones.
    own = [t for t in others if top_phase(t) == 3 and any(re.match(re.escape(c) + r'\b', t['sponsor'], re.I) for c in drug['companies'])]
    others = [t for t in others if t not in own]
    mechanism = ' · '.join(filter(None, [drug['target'], drug['mechanism'], drug['modality']]))
    makers = ', '.join(f'<a href="/equity/?company={quote(c)}">{h(c)}</a>' for c in drug['companies'])
    facts = [('Developer', makers or h(drug['company_label'])), ('Recorded stage', h(drug['stage'])), ('How it works', h(mechanism))]
    # The verification line above already says so when no status could be confirmed.
    if 'not confirmed' not in drug['status'].lower():
        facts.insert(2, ('Status', h(drug['status'])))
    upcoming = sorted((t for t in confirmed if t['status'] in ONGOING and t['end'][:7] >= data.month), key=lambda t: t['end'])
    if upcoming:
        facts.append(('Next trial date', f'{nice(upcoming[0]["end"])} · estimated primary completion of {link("https://clinicaltrials.gov/study/" + upcoming[0]["id"], upcoming[0]["id"])}'))
    for name in drug['companies']:
        cash = data.cash(name)
        if cash:
            facts.append(('Reported liquidity scenario', f'{h(name)}: covers {"more than three years of operating costs" if cash["months"] > 36 else "operating costs to about " + nice(cash["until"])} at the recent rate. {link(cash["url"], "Filing")}'))
    out = ['<dl class="brief">' + ''.join(f'<div><dt>{h(k)}</dt><dd>{v}</dd></div>' for k, v in facts) + '</dl>']
    if drug['context']:
        out.append(f'<p>{h(drug["context"])} {link(drug["source"], "Source")}</p>')

    def trial_table(rows):
        return table(['Study', 'Phase and status', 'People', 'Primary outcome', 'Primary completion'], [[
            link('https://clinicaltrials.gov/study/' + t['id'], t['id']) + '<br><small>' + h(t['title']) + '</small>',
            h(phase(t)) + '<br>' + h(plain(t['status'])) + (f'<br><small>Reason given: {h(t["reason"])}</small>' if t['reason'] else ''),
            h(f'{t["count"]:,}' if t['count'] else 'See the registry'), h('; '.join(t['endpoints'][:2]) or 'See the registry'),
            h(nice(t['end'])) + ('<br><small>Estimate</small>' if t['end'] and t['estimated'] else '')] for t in rows], 'Trials')
    out.append('<h2>Trials</h2>' + (trial_table(confirmed + own) if confirmed or own else '<p>No indication-and-identity-matched study was found in this snapshot.</p>'))
    if unconfirmed:
        out.append(f'<details><summary>{len(unconfirmed)} linked studies need identity or indication review</summary><p>These links are retained for traceability and excluded from the benchmark and catalyst calculations.</p>{trial_table(unconfirmed)}</details>')
    if others:
        out.append(f'<details><summary>{len(others)} more registered Alzheimer’s trials name this drug</summary><p class="note">Matched by intervention name. Some test the drug as a comparator or background treatment.</p>{trial_table(others[:40])}</details>')
    ids = [t['id'] for t in confirmed + own + others]
    results = result_rows(data, ids)
    if results:
        out.append('<h2>Reported results</h2><p class="note">Differences between groups as posted on ClinicalTrials.gov, with the reported confidence interval. The better direction depends on the scale. Do not compare across trials.</p>'
                   + fold('results', lambda r: table(['Study', 'Measure', 'Groups', 'Difference'], r, 'Reported results'), results, 6))
    harms = safety_rows(data, ids)
    if harms:
        out.append('<h2>Reported safety</h2><p class="note">People with at least one serious adverse event, and deaths from any cause, as posted. This does not show that the drug caused them.</p>'
                   + fold('groups', lambda r: table(['Study', 'Group', 'Serious adverse events', 'Deaths'], r, 'Reported safety'), harms, 6))
    if not results and not harms and linked:
        out.append('<h2>Reported results</h2><p>No usable result or safety extraction was found in the saved registry snapshot. Results may be available elsewhere or in other registry fields.</p>')
    direct, near = data.precedents(drug)
    if direct or near:
        out.append('<h2>What earlier setbacks suggest checking</h2><ul>' + ''.join(f'<li>{case_link(c)}<br><small>What differs: {h(c["difference"])} · Still open: {h(c["uncertainty"])}</small></li>' for c in direct) + '</ul>'
                   + (f'<details{"" if direct else " open"}><summary>{len(near)} more in the same mechanism group</summary><ul>' + ''.join(f'<li>{case_link(c)}</li>' for c in near) + '</ul></details>' if near else ''))
    rivals = [d for d in data.db['drugs'] if d['id'] != drug['id'] and d['family'] == drug['family'] and not stopped(d) and (d['target'].lower() == drug['target'].lower() or stage(d) == stage(drug))]
    rivals.sort(key=lambda d: (d['target'].lower() != drug['target'].lower(), -STAGES.index(stage(d)), d['name'].lower()))
    if rivals:
        out.append('<h2>Other programs to compare</h2><p class="note">Same recorded target first, then the same mechanism family and stage.</p>'
                   + table(['Drug', 'Developer', 'Target', 'Stage'], [[f'<a href="/drugs/{h(d["id"])}/">{h(d["name"])}</a>', h(d['company_label']), h(d['target']), h(d['stage'])] for d in rivals[:8]], 'Similar programs'))
    news = [r for r in data.feed['records'] if drug['id'] in r['drugs']][:5]
    if news:
        out.append('<h2>Latest updates</h2><ul>' + ''.join(f'<li>{h(r["date"])} · {link(r["sources"][0]["url"], r["title"])} <small>{h(data.feed["tiers"][r["tier"]])}</small></li>' for r in news) + '</ul>')
    return ''.join(out)


def briefs(site, data):
    for drug in data.db['drugs']:
        file = site / 'drugs' / drug['id'] / 'index.html'
        text = file.read_text()
        start, end = text.index('<dl><dt>Developer'), text.index('<h2>Sources</h2>')
        notes = text[start:end]
        box = re.search(r'<div class="evBox">.*?</details></div>(?=\s*<dl>)', text, re.S)
        if not box:
            raise ValueError('Drug page layout changed: ' + drug['id'])
        # Facts first. The evidence record and automatic checks follow them.
        label = drug['verification']
        chip = f'<p class="check"><b>{h(label["label"])}</b> · {h(label["reason"])} {link(label.get("evidence"), "Evidence")}</p>'
        text = text[:box.start()] + chip + brief(data, drug) + '<h2>Evidence record</h2>' + box[0] + f'<details><summary>Automatic checks on this record</summary>{notes}</details>' + text[end:]
        text = text.replace('<link rel="stylesheet" href="/reader.css">', '<link rel="stylesheet" href="/reader.css"><link rel="stylesheet" href="/insights.css">', 1)
        file.write_text(text)


# --- Landscape -----------------------------------------------------------------------------------------------------

def landscape(site, data, beacon):
    groups, stops = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    for d in data.db['drugs']:
        for key in d['categories']:
            (stops[key] if stopped(d) else groups[key][stage(d)]).append(d)
    names = {m['key']: m['name'] for m in data.db['mechanisms']}
    active = {k: sum(map(len, groups[k].values())) for k in names}
    order = sorted(names, key=lambda k: -active[k])
    top = max(len(groups[k][s]) for k in names for s in STAGES)
    cases = {k: [c for c in data.db['comparisons'] if k in c['categories']] for k in names}

    def cell(k, s):
        n = len(groups[k][s])
        if not n:
            return '<td class="cell none"><span>0</span></td>'
        step = min(5, 1 + int(4.999 * n / top))
        return f'<td class="cell s{step}"><a href="#{k}-{s.lower().replace(" ", "")}" aria-label="{n} {h(names[k])} programs, {s}">{n}</a></td>'
    late = [names[k] for k in order if not groups[k]['Phase 3'] and not groups[k]['Approved']]
    thin = [k for k in sorted(names, key=lambda k: active[k])][:3]
    unique = [d for d in data.db['drugs'] if d['categories'] and not stopped(d)]
    points = [f'<b>{h(names[order[0]])}</b> is the most crowded area, with {active[order[0]]} programs not explicitly marked stopped. <b>{h(names[order[1]])}</b> follows with {active[order[1]]}.',
              'The fewest programs not explicitly marked stopped are in ' + ', '.join(f'<b>{h(names[k])}</b> ({active[k]})' for k in thin) + '.',
              ('No non-stopped Phase 3 or approved record: ' + ', '.join(f'<b>{h(n)}</b>' for n in late) + '.') if late else 'Every mechanism has at least one recorded Phase 3 or approved program not explicitly stopped.']
    body = f'<ul class="points">{"".join(f"<li>{p}</li>" for p in points)}</ul>'
    body += '<div class="scroll" tabindex="0" role="region" aria-label="Programs by mechanism and stage"><table class="map"><thead><tr><th scope="col">Mechanism</th>' + ''.join(f'<th scope="col">{s}</th>' for s in STAGES) + '<th scope="col">Stopped / setback flag</th><th scope="col">Setbacks compared</th></tr></thead><tbody>'
    for k in order:
        body += f'<tr><th scope="row"><a href="#{k}">{h(names[k])}</a></th>' + ''.join(cell(k, s) for s in STAGES) + f'<td class="out">{len(stops[k])}</td><td class="out">{len(cases[k])}</td></tr>'
    body += f'''</tbody></table></div><p class="note">Darker cells hold more programs. Select a number to see the drugs. {len(unique)} programs not explicitly marked stopped are placed. A program can count under several mechanisms.
{sum(1 for d in unique if d["baseline"])} of them rest on a baseline record that no expert has approved. Counts are not measures of opportunity, investment attractiveness, target quality or confirmed active development.</p>'''
    for k in order:
        body += f'<section id="{k}"><h2>{h(names[k])}</h2><p><a href="/therapies/#{k}">Pathway and timeline</a></p>'
        for s in reversed(STAGES):
            if groups[k][s]:
                body += f'<h3 id="{k}-{s.lower().replace(" ", "")}">{s} · {len(groups[k][s])}</h3><ul class="chips">' + ''.join(f'<li><a href="/drugs/{h(d["id"])}/">{h(d["name"])}</a> <small>{h(d["company_label"])}</small></li>' for d in sorted(groups[k][s], key=lambda d: d['name'].lower())) + '</ul>'
        if stops[k]:
            body += f'<h3>Recorded stopped / historical setback · {len(stops[k])}</h3><ul class="chips">' + ''.join(f'<li><a href="/drugs/{h(d["id"])}/">{h(d["name"])}</a> <small>{h(d["company_label"])}</small></li>' for d in stops[k]) + '</ul>'
        if cases[k]:
            body += '<details><summary>Earlier setbacks and what changed</summary><ul>' + ''.join(f'<li>{case_link(c)}</li>' for c in cases[k]) + '</ul></details>'
        body += '</section>'
    page(site, 'landscape/', 'Alzheimer’s drug landscape', 'Compare recorded program counts by mechanism and stage, including the historical setback flags.', body, beacon)
    return dict(active=len(unique), crowded=names[order[0]], thin=names[thin[0]])


# --- Readouts to watch ---------------------------------------------------------------------------------------------

def coverage(cash, end):
    """Plain arithmetic between two reported dates."""
    if cash['months'] > 36:
        return f'{h(cash["company"])}: statement-date liquidity scenario covers more than three years of recent operating costs. {link(cash["url"], "Filing")}'
    gap = months(end, cash['until'])
    note = 'before' if gap < 0 else 'after'
    size = 'in the same month as' if gap == 0 else f'{abs(gap)} month{"" if abs(gap) == 1 else "s"} {note}'
    return f'{h(cash["company"])}: statement-date liquidity scenario extends to about {nice(cash["until"])}, {size} this date. {link(cash["url"], "Filing")}'


def watch(site, data, beacon):
    last = later(data.month, WINDOW)
    rows = sorted((t for t in map(data.study, (n for n, ids in data.confirmed_links.items() if ids)) if t['status'] in ONGOING and t['estimated'] and 1<=top_phase(t)<=3 and data.month <= t['end'][:7] <= last), key=lambda t: (t['end'][:7], t['id']))
    options, items = set(), []
    for t in rows:
        drugs = [data.drugs[i] for i in data.confirmed_links[t['id']]]
        keys = sorted({k for d in drugs for k in d['categories']})
        options |= set(keys)
        cash = [c for c in (data.cash(n) for n in dict.fromkeys(n for d in drugs for n in d['companies'])) if c]
        direct = list({c['id']: c for d in drugs for c in data.precedents(d)[0]}.values())
        near = list({c['id']: c for d in drugs for c in data.precedents(d)[1] if c['id'] not in {x['id'] for x in direct}}.values())
        past = ''.join(f'<li>{case_link(c)}</li>' for c in direct)
        if near:
            past += f'<li><a href="/landscape/#{h(near[0]["categories"][0])}">{len(near)} more in the same mechanism group</a></li>'
        items.append(f'''<article data-phase="{top_phase(t)}" data-keys="{h(' '.join(keys))}"><time datetime="{h(t['end'])}">{nice(t['end'])}</time><div>
<h3>{' · '.join(f'<a href="/drugs/{h(d["id"])}/">{h(d["name"])}</a>' for d in drugs)}</h3><p>{h(phase(t))} · {h(plain(t['status']))}{f" · {t['count']:,} people" if t['count'] else ''} · {h(t['sponsor'])} · {link('https://clinicaltrials.gov/study/' + t['id'], t['id'])}</p>
<dl><dt>Measured</dt><dd>{h('; '.join(t['endpoints'][:2]) or 'Primary outcome not in this check')}</dd>{f"<dt>Cash</dt><dd>{'<br>'.join(coverage(c, t['end']) for c in cash)}</dd>" if cash else ''}{f"<dt>Setbacks</dt><dd><ul>{past}</ul></dd>" if past else ''}</dl></div></article>''')
    guidance = [c for c in data.feed['calendar'] if c.get('confirmed')] + list(data.feed.get('guidance') or [])
    silent = [t for t in data.trials.values() if {'PHASE2', 'PHASE3'} & set(t.get('phase') or []) and t['status'] == 'COMPLETED' and (t.get('primary_completion') or {}).get('type') == 'ACTUAL'
              and ad_trial(dict(t,status=''))]
    old = [t for t in silent if months(t['primary_completion']['date'], data.month) > 12]
    unposted = sorted((t for t in old if not t.get('master_results')), key=lambda t: t['primary_completion']['date'], reverse=True)
    from hub import table
    late = sorted((t for t in map(data.study, (n for n, ids in data.confirmed_links.items() if ids)) if t['status'] in ONGOING and t['end'] and t['end'][:7] < data.month and t['estimated'] and 1<=top_phase(t)<=3), key=lambda t: t['end'])
    names = {m['key']: m['name'] for m in data.db['mechanisms']}
    body = f'''<div class="filters"><label>Phase<select id="phase"><option value="2">Phase 2 and 3</option><option value="3">Phase 3 only</option><option value="0">All phases</option></select></label>
<label>Mechanism<select id="mechanism"><option value="">All mechanisms</option>{''.join(f'<option value="{k}">{h(v)}</option>' for k, v in names.items() if k in options)}</select></label></div>
<p id="count" role="status">{len(items)} trials through {nice(last)}</p>
<p class="note">Dates are the sponsor’s estimate for collecting the last primary outcome. Results usually come later. The cash line divides reported cash and short-term securities by recent operating cash use. It is not a forecast.</p>
<div id="list">{''.join(items)}</div>'''
    if guidance:
        body += '<h2>Dates given by companies</h2>' + table(['When', 'Company', 'Statement'], [[h(str(g.get('window') or g.get('day') or g.get('month'))), h(g['company']), link(g['source'], g['title'])] for g in guidance], 'Company guidance')
    if late:
        body += f'<h2>Past their estimated date</h2><p>{len(late)} linked trials are still listed as ongoing after their estimated completion month. The registry entry may be out of date.</p>' + table(
            ['Study', 'Drug', 'Estimated', 'Status', 'Registry updated'], [[link('https://clinicaltrials.gov/study/' + t['id'], t['id']), ', '.join(f'<a href="/drugs/{i}/">{h(data.drugs[i]["name"])}</a>' for i in data.confirmed_links[t['id']]), nice(t['end']), h(plain(t['status'])), h(t['updated'])] for t in late], 'Overdue trials')
    body += f'''<h2 id="unposted">Completed, but no results posted</h2><p>{len(unposted)} of {len(old)} completed Phase 2 and 3 Alzheimer’s trials in the Atlas ({100 * len(unposted) // max(1, len(old))}%) finished more than a year ago and have no posted-results flag in this saved registry snapshot.
Results may be published elsewhere, and not every trial must post them.</p><details><summary>Show the trials, newest first</summary>''' + table(
        ['Study', 'Sponsor', 'Phase', 'Completed'], [[link(t['source'], t['nct_id']) + '<br><small>' + h(t['title']) + '</small>', h(t['company'] or ''), h(phase(t)), nice(t['primary_completion']['date'])] for t in unposted], 'Trials without posted results') + '</details>'
    page(site, 'watch/', 'Trial completions and readouts to watch', 'Identity-matched Alzheimer’s trials with estimated primary completion in the next 18 months, related setbacks and dated liquidity scenarios.', body, beacon, script=script(site, 'watch'))
    first = [(t, data.drugs[data.confirmed_links[t['id']][0]]) for t in rows if top_phase(t) >= 2]
    return dict(count=len(first), next=[dict(date=nice(t['end']), drug=d['id'], name=d['name'], phase=phase(t), company=t['sponsor'], trial=t['id']) for t, d in first[:4]], unposted=len(unposted), completed=len(old))


# --- Trial design check --------------------------------------------------------------------------------------------

def spread(values):
    values = sorted(values)
    if len(values) < 4:
        return f'{median(values):,.0f}' if values else 'Not enough trials'
    low, mid, high = quantiles(values, n=4)
    return f'{int(mid + 0.5):,} <small>(middle half {low:,.0f} to {high:,.0f})</small>'


def design(site, data, beacon):
    from hub import table
    studies = []
    for nct in sorted(data.checks):
        t = data.study(nct)
        if not 1<=top_phase(t)<=3 or not data.confirmed_links.get(nct):
            continue
        rule = str((data.details.get(nct, {}).get('eligibility') or {}).get('eligibilityCriteria') or '')
        length = months(t['start'], t['end']) if re.match(r'\d{4}-\d\d', t['start']) and re.match(r'\d{4}-\d\d', t['end']) else None
        drugs = data.confirmed_links.get(nct, [])
        studies.append(dict(id=nct, phase=top_phase(t), people=t['count'] or None, months=length if length and length > 0 else None, measures=measures(t['endpoints']), entry=[n for n, p in ENTRY if re.search(p, rule, re.I)] if rule else None,
                            status=t['status'], reason=t['reason'], results=t['results'], drug=data.drugs[drugs[0]]['name'] if drugs else t['title'][:80], page=drugs[0] if drugs else '',
                            keys=sorted({k for i in drugs for k in data.drugs[i]['categories']})))
    used = [s for s in studies if s['phase'] <= 3]
    by = {p: [s for s in used if s['phase'] == p] for p in (1, 2, 3)}
    size = [[f'Phase {p}', str(len(rows)), spread([s['people'] for s in rows if s['people']]), spread([s['months'] for s in rows if s['months']])] for p, rows in by.items()]
    counts = lambda field, names: [[h(n)] + [str(sum(n in (s[field] or []) for s in by[p])) for p in (1, 2, 3)] for n in names]
    known = {p: sum(s['entry'] is not None for s in by[p]) for p in by}
    names = {m['key']: m['name'] for m in data.db['mechanisms']}
    body = f'''<h2>Check a planned trial</h2><form id="plan" class="filters"><label>Phase<select id="phase"><option value="1">Phase 1</option><option value="2" selected>Phase 2</option><option value="3">Phase 3</option></select></label>
<label>Mechanism<select id="mechanism"><option value="">Any mechanism</option>{''.join(f'<option value="{k}">{h(v)}</option>' for k, v in names.items())}</select></label>
<label>People<input id="people" type="number" min="1" max="20000" value="200" inputmode="numeric"></label><label>Months, first start to primary completion<input id="months" type="number" min="1" max="240" value="30" inputmode="numeric"></label>
<label>Primary outcome<select id="measure">{''.join(f'<option>{h(n)}</option>' for n, _ in MEASURES)}</select></label></form><div id="answer" role="status"><p>Loading the comparison…</p></div>
<noscript><p>The check needs JavaScript. The tables below do not.</p></noscript>
<h2>How trials compare</h2><p class="note">Based on {len(used)} indication-and-identity-matched registered trials linked to Atlas programs. Mixed-phase studies are assigned to the highest listed phase. These are descriptive benchmarks, not trial design recommendations. Ongoing trials use planned enrollment and estimated dates.</p>{table(['Phase', 'Trials', 'People, median', 'Months to primary completion, median'], size, 'Trial size and length')}
<h2>What they measure first</h2>{table(['Primary outcome', 'Phase 1', 'Phase 2', 'Phase 3'], counts('measures', [n for n, _ in MEASURES]), 'Primary outcomes')}
<h2>What entry criteria mention</h2><p class="note">A word search of the criteria of {known[1]} Phase 1, {known[2]} Phase 2 and {known[3]} Phase 3 trials. A mention can be a requirement or an exclusion.</p>{table(['Topic', 'Phase 1', 'Phase 2', 'Phase 3'], counts('entry', [n for n, _ in ENTRY]), 'Entry criteria')}'''
    folder = site / 'data'
    (folder / 'trial_designs.json').write_text(json.dumps(dict(updated=data.db['updated'], names=names, trials=used, cases=[dict(id=c['id'], keys=c['categories'], earlier=short(c['earlier']), observed=c['observed'], difference=c['difference'], page=c['page'], reviewed=c['review'] == 'curated') for c in data.db['comparisons']]), ensure_ascii=False, separators=(',', ':')))
    page(site, 'design/', 'Trial design check', 'Compare a planned Alzheimer’s trial with registered ones, and see which earlier setbacks apply.', body, beacon, script=script(site, 'design'))
    return dict(trials=len(used))


def script(site, name):
    return f'<script defer src="/insights.js?v={hashlib.sha256((HERE / "insights.js").read_bytes()).hexdigest()[:12]}" data-page="{name}"></script>'


def build(site, beacon):
    for name in ('insights.css', 'insights.js'):
        shutil.copy(HERE / name, site / name)
    data = Data(site)
    briefs(site, data)
    summary = dict(landscape=landscape(site, data, beacon), watch=watch(site, data, beacon), design=design(site, data, beacon))
    # The homepage shows these figures, so they travel in the file that it already loads.
    home = site / 'data/home.json'
    light = json.loads(home.read_text())
    light['insights'] = summary
    light['compared'] = {m['key']: len(m['comparisons']) for m in data.db['mechanisms']}
    home.write_text(json.dumps(light, ensure_ascii=False, separators=(',', ':')))
    sitemap = site / 'sitemap.xml'
    sitemap.write_text(sitemap.read_text().replace('</urlset>', ''.join(f'<url><loc>https://neurodrugatlas.com/{p}/</loc></url>' for p in ('landscape', 'watch', 'design')) + '</urlset>'))
    print('Decision pages', json.dumps(summary, ensure_ascii=False)[:400])
