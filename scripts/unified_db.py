"""Single source of truth. Joins every collected dataset into data/atlas_db.json and data/feed.json.

Inputs stay where the collectors write them. This module resolves names, attaches one verification outcome to
every program, and keeps the source of each statement. Public pages read these two files.
"""
import json, re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode

import entities, verification, corporate_events

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
SCHEMA = 1
WINDOW = 120


def need(ok, why):
    if not ok:
        raise ValueError(why)


def load(name, base=DATA, default=None):
    p = base / name
    if not p.exists() and default is not None:
        return default
    return json.loads(p.read_text())


def save(name, value):
    p = DATA / name
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    tmp.replace(p)


def https(u):
    return isinstance(u, str) and u.startswith('https://') and bool(urlsplit(u).hostname)


def full_day(v):
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# ---------------------------------------------------------------- intelligence feed
KINDS = ['Clinical trial', 'Regulatory', 'Company', 'Deal', 'Financial', 'Publication']
TIERS = {
    'primary': 'Primary source',
    'registry': 'Registry record',
    'secondary': 'Secondary coverage',
    'screened': 'Screened lead · unconfirmed',
}
AD = re.compile(r"alzheimer|dementia|amyloid|\btau\b|cognitive impairment|neurodegenerat|\bAPOE", re.I)
STOP = set('the a an of in for to and on with at from by its as is are new will be 2026 2027 inc announces announced reports reported'.split())


# Search feeds return market-report spam and unrelated uses of the words amyloid and tau.
OFF_TOPIC = re.compile(r'amyloid cardiomyopathy|transthyretin|ATTR\b|\bAL amyloidosis|alpha tau|tau ceti|stock price|share price target|stock (?:quote|forecast)|quote (?:&|and) history|market (?:size|share|report|research|outlook|forecast|insights|analysis)|\bCAGR\b|clinical trials assessment|, market$|\bmarket$|horoscope', re.I)
WIRES = ('businesswire.com', 'prnewswire.com', 'globenewswire.com', 'sec.gov', 'accessnewswire.com')


def host(u):
    return urlsplit(u).netloc.lower().removeprefix('www.')


def official(url, company, sites):
    """A company page or a press-release wire. Everything else is coverage by a third party."""
    h = host(url)
    if any(h == w or h.endswith('.' + w) for w in WIRES):
        return True
    if any(h.split('.')[-2:] == s.split('.')[-2:] for s in sites):
        return True
    word = re.sub('[^a-z0-9]', '', re.split(r'[ -]', company.lower())[0]) if company else ''
    return len(word) >= 4 and word in h.replace('-', '')


def clean_url(u):
    if not https(u):
        return ''
    x = urlsplit(u)
    q = [(k, v) for k, v in parse_qsl(x.query, keep_blank_values=True) if not re.match(r'utm_|fbclid$|gclid$', k, re.I)]
    return 'https://' + x.netloc.lower().removeprefix('www.') + x.path.rstrip('/') + ('?' + urlencode(sorted(q)) if q else '')


def words(title):
    return {w for w in re.findall(r'[a-z0-9]{3,}', title.lower()) if w not in STOP}


def tidy(title):
    """Whole sentences only. Filing extracts can start or end mid-sentence."""
    s = ' '.join(str(title or '').split())
    s = re.sub(r'\s+[-|–]\s+[^-|–]{2,40}$', '', s) if len(s) > 60 else s
    return s if len(s) <= 220 else s[:217].rsplit(' ', 1)[0] + '…'


def ad_trial(t):
    """Strict AD catalyst scope; healthy-volunteer-only studies stay in the general registry."""
    if not t:
        return False
    title = str(t.get('title') or '')
    conditions = ' '.join(t.get('conditions') or [])
    if OFF_TOPIC.search(title + ' ' + conditions) or re.search(r'\bhealthy (?:participants|volunteers|subjects|adults)\b', title, re.I) and not re.search(r'alzheimer', title, re.I):
        return False
    return bool(re.search(r'alzheimer', title + ' ' + conditions, re.I)) and t.get('status') not in ('WITHDRAWN','TERMINATED','SUSPENDED')


def event_signature(title):
    """Conservative explicit event anchors, not an embedding-based guess.
    Geography and action must agree; never merge different regulatory decisions."""
    t = title.casefold().replace('’', "'")
    if re.search(r'\b(?:kisunla|kisunra|donanemab)\b',t) and re.search(r'\b(?:south korea|korea|korean)\b',t) and re.search(r'\bapprov(?:al|ed|es|e)\b',t) and not re.search(r'not approved|reject|seek|pending|expected|application',t):
        return ('donanemab','approval','south-korea')
    if re.search(r'\bvoyager\b|\bvy7523\b',t) and re.search(r'discontinu|jettison|scrap|move on|fails?|failure|abandon|stopp',t) and re.search(r'tau|vy7523|alzheimer',t) and not re.search(r'vy1706.*(?:discontinu|fail)|(?:discontinu|fail).*vy1706',t):
        return ('vy7523','development-setback','voyager')
    return ()


def same_story(a, b):
    # Never collapse different trials or different publications merely because a URL is shared.
    if a['kind'] in ('Clinical trial','Publication') or b['kind'] in ('Clinical trial','Publication'):
        return a['kind']==b['kind'] and clean_url(a['source'])==clean_url(b['source'])
    aa,bb=corporate_events.accession(a['source']),corporate_events.accession(b['source'])
    if aa and bb:
        return aa==bb
    if clean_url(a['source']) and clean_url(a['source']) == clean_url(b['source']):
        return True
    if abs((full_day(a['date']) - full_day(b['date'])).days) > 4:
        return False
    sa,sb=a.get('signature') or event_signature(a['title']),b.get('signature') or event_signature(b['title'])
    if sa or sb:
        return bool(sa and sa==sb)
    x, y = words(a['title']), words(b['title'])
    if not x or not y:
        return False
    # Avoid joining different financial periods and opposing action/negation.
    filing=a.get('filing') or b.get('filing')
    if filing:
        other=b if a.get('filing') else a
        if not a['company'] or a['company']!=b['company'] or a['date']!=b['date'] or other['kind']!='Company':return False
        if filing.get('headline'):
            fx,fy=words(filing['headline']),words(other['title'])
            if len(fx&fy)>=7 and len(fx&fy)/max(len(fx),len(fy))>=.8:return True
        if '2.02' in filing.get('items',[]) and re.search(r'\b(?:reports?|announces?)\b.{0,80}\b(?:quarter|financial results|earnings)\b',other['title'],re.I) and re.search(r'financial results|earnings',other['title'],re.I):return True
        if not filing.get('asset'):return False
        return bool(re.search(r'(?<!\w)'+re.escape(filing['asset'])+r'(?!\w)',other['title'],re.I) and re.search(r'miss|did not meet|fail',other['title'],re.I))
    if a['kind'] != b['kind'] or bool(re.search(r'\b(?:not|failed|reject|discontinu)\w*',a['title'],re.I)) != bool(re.search(r'\b(?:not|failed|reject|discontinu)\w*',b['title'],re.I)):
        return False
    overlap = len(x & y) / min(len(x), len(y))
    who = a['company'] and a['company'] == b['company']
    if a['company'] and b['company'] and a['company']!=b['company']:return False
    return (overlap >= .8 and len(x & y) >= 5) or (who and overlap >= .65 and len(x & y) >= 4)


def cluster(items):
    """Deduplicate. The strongest source leads and every other source stays attached."""
    rank = {'primary': 0, 'registry': 1, 'secondary': 2, 'screened': 3}
    groups = []
    by_day = defaultdict(list)
    for item in sorted(items, key=lambda x: (x['date'], -rank[x['tier']], x['title']), reverse=True):
        d = full_day(item['date'])
        home = None
        for offset in range(-4, 5):
            for g in by_day[d + timedelta(days=offset)]:
                if same_story(item, g[0]):
                    home = g
                    break
            if home:
                break
        if home:
            home.append(item)
        else:
            home = [item]
            groups.append(home)
            by_day[d].append(home)
    out = []
    for g in groups:
        g.sort(key=lambda x: (rank[x['tier']], -len(x['title']) if len(x['title']) < 160 else 0))
        lead = dict(g[0])
        seen, links = set(), []
        for x in g:
            u = clean_url(x['source'])
            if u and u not in seen:
                seen.add(u)
                links.append(dict(label=x['channel'], url=x['source'], title=x['title'], date=x['date']))
        lead.update(event_key=list(lead.get('signature') or event_signature(lead['title'])), sources=links, drugs=sorted(set(sum((x['drugs'] for x in g), []))), companies=sorted({c for x in g for c in x['companies']}), merged=len(g) - 1, flagged=any(x['flagged'] for x in g))
        filings={x['filing']['accession']:x['filing'] for x in g if x.get('filing')}
        if filings:
            lead['filings']=list(filings.values())
            best=next(iter(filings.values()))
            lead.update(summary=best['summary'],implication=best['implication'],status_signal=best['status_signal'],category=best['category'],evidence_state=best['evidence_state'],reported_facts=best.get('reported_facts',[]))
            for f in filings.values():
                for u in (f['source'],f['detail_source']):
                    if clean_url(u) not in seen:
                        seen.add(clean_url(u));links.append(dict(label='SEC EDGAR',url=u,title=f['title'],date=f['date']))
        lead.pop('filing',None)
        lead.pop('source', None)
        out.append(lead)
    return out


def build_feed(master, db, companies, today):
    floor = today - timedelta(days=WINDOW)
    alert_urls = {clean_url(x.get('source')) for x in load('alerts.json', default={'records': []})['records']} - {''}
    patterns = []
    for d in db['drugs']:
        for name in [d['name']] + d['aliases_plain']:
            if len(name) >= 5 and name.lower() not in ('plasma', 'lithium', 'caffeine'):
                patterns.append((re.compile(r'(?<!\w)' + re.escape(name) + r'(?!\w)', re.I), d['id']))
    trial_drugs = defaultdict(set)
    for d in db['drugs']:
        for n in d['trials']:
            trial_drugs[n].add(d['id'])
    drug_company = {d['id']: d['companies'] for d in db['drugs']}
    items, held = [], Counter()
    sites = {f['name']: {host(u) for u in (f['site'], f['pipeline']) if https(u)} for f in db['companies']}
    firm_names = []
    for f in db['companies']:
        for n in {f['name']} | {m['name'] for m in f['members']}:
            short = entities.SUFFIX.sub('', n)
            if f['drugs'] and len(short) >= 5 and not re.search(r'academi|generic|university|hospital|clinic|college', short, re.I):
                firm_names.append((re.compile(r'(?<!\w)' + re.escape(short) + r'(?!\w)'), f['name']))

    def add(day, title, source, kind, tier, channel, company='', drugs=(), basis='', extra='', filing=None):
        d = full_day(day)
        if not d or len(str(day)) < 10:
            held['undated'] += 1
            return
        if d > today:
            held['future dated'] += 1
            return
        if d < floor:
            return
        if not https(source) or not str(title or '').strip():
            held['no public source'] += 1
            return
        if OFF_TOPIC.search(title):
            held['off topic'] += 1
            return
        if channel.startswith('Syndicated'):
            m = re.match(r'(.{25,}?)\s+-\s+([^-]{2,45})$', ' '.join(title.split()))
            title, channel = (m[1], m[2]) if m else (title, 'News search')
        title = tidy(title)
        sig=event_signature(title)
        if tier in ('secondary','screened') and (channel=='News search' or 'news.google.com' in host(source)):
            # Search query company is not evidence of the article subject.
            company=''
        if sig==('vy7523','development-setback','voyager'):
            company='Voyager Therapeutics'
        elif sig==('donanemab','approval','south-korea'):
            company='Eli Lilly'
        if not company:
            hits={n for rx,n in firm_names if rx.search(title)}
            company=next(iter(hits)) if len(hits)==1 else ''
        if tier == 'primary' and kind == 'Company' and not official(source, company, sites.get(companies.canonical(company), ())):
            tier, channel = 'secondary', host(source)
        who = companies.canonical(company) if company else ''
        ids = set(drugs)
        for rx, pid in patterns:
            if rx.search(title):
                ids.add(pid)
        if not sig and len(ids)==1 and re.search(r'\bapprov(?:al|ed|es|e)\b',title,re.I) and not re.search(r'not approved|reject|seek|pending|expected|application|recommend|committee',title,re.I):
            territories=[key for key,rx in [('US',r'\bFDA\b|United States|\bUS\b'),('EU',r'European Commission|European Union|\bEU\b'),('JP',r'Japan|Japanese'),('CN',r'China|Chinese'),('UK',r'United Kingdom|\bUK\b|MHRA'),('KR',r'Korea|Korean')] if re.search(rx,title,re.I)]
            if len(territories)==1:sig=(next(iter(ids)),'approval',territories[0])
        relevant = bool(ids or AD.search(title + ' ' + extra))
        near = sorted({who} | {c for i in ids for c in drug_company[i]} - {''}) if ids and len(ids) <= 3 else [who]
        items.append(dict(signature=sig,date=str(d), title=title, source=source, kind=kind, tier=tier, channel=channel, company=who, companies=[c for c in near if c], drugs=sorted(ids), relevant=relevant, basis=basis, flagged=clean_url(source) in alert_urls, filing=filing))

    for x in master['news']:
        ch = x.get('channel') or ''
        if ch.startswith('SEC'):
            continue  # The structured filing records below carry a proper title.
        if ch.startswith('Publication'):
            add(x.get('date'), x['title'], x['source'], 'Publication', 'primary', 'Publication', basis='Publication date')
        elif ch == 'Newsroom':
            add(x.get('date'), x['title'], x['source'], 'Company', 'primary', 'Company newsroom', x.get('company'), basis='Announcement date')
        else:
            add(x.get('date'), x['title'], x['source'], 'Company', 'secondary', ch or 'Secondary coverage', '' if ch.startswith('Syndicated') else x.get('company'), basis='Article date')
    forms = {'8-K': 'Current report', '6-K': 'Foreign issuer report', '10-Q': 'Quarterly report', '10-K': 'Annual report', '20-F': 'Annual report'}
    filings=corporate_events.project(load('sec_filings.json',default={'filings':[]})['filings'],load('company_financials.json')['records'],load('filing_evidence.json',default={'records':[]})['records'],companies.canonical)
    evidence={x['accession']:x for x in load('filing_evidence.json',default={'records':[]})['records']}
    for f in filings:
        detail=evidence.get(f['accession'],{})
        # All filings are available in the register; include material AD hits and source notes in the feed.
        if not (detail.get('match') or f['accession'] in corporate_events.NOTES or f['form'] in ('10-Q','10-K','20-F')):continue
        kind='Company' if f['category']=='Clinical outcome' else 'Financial'
        add(f['date'],f['title'],f['detail_source'],kind,'primary','SEC EDGAR',f['company'],basis='SEC filing date',extra='alzheimer' if detail.get('match') or f['accession'] in corporate_events.NOTES else '',filing=f)
    for x in master['deals']:
        add(x.get('date'), f"{x['kind']}: {x['buyer']} and {x['seller']} · {x['asset']}", x.get('source'), 'Deal', 'primary', 'Transaction announcement', x['buyer'], basis='Announcement date', extra='alzheimer')
    for t in load('clinical_trials.json')['trials']:
        if not ad_trial(dict(t,status='')):
            held['non-AD registry update']+=1
            continue
        status = str(t.get('status') or '').replace('_', ' ').lower()
        add(t.get('last_update'), f"{t['nct_id']} updated · {status} · {t['title']}", t['source'], 'Clinical trial', 'registry', 'ClinicalTrials.gov', t.get('company'), trial_drugs.get(t['nct_id'], ()), 'Registry update date', str(t.get('conditions')))
    for r in load('fda.json', default={'records': []})['records']:
        for sub in r.get('submissions', []):
            raw = str(sub.get('submission_status_date') or '')
            url = next((v.get('url', '').replace('http://', 'https://') for v in sub.get('application_docs') or []), '')
            if re.fullmatch(r'\d{8}', raw):
                add(f'{raw[:4]}-{raw[4:6]}-{raw[6:]}', f"FDA {str(r['drug']).title()}: {str(sub.get('submission_type') or 'submission').lower()} {sub.get('submission_number') or ''} status {sub.get('submission_status')}", url, 'Regulatory', 'primary', 'Drugs@FDA', r.get('sponsor'), basis='FDA status date', extra='alzheimer')
    # Leads that only a screening step produced. They keep their own tier.
    for x in load('deal_intelligence.json', default={'records': []})['records']:
        if 'potential ad transaction' not in x.get('title', '').lower():
            add(x.get('date'), x['title'], x.get('source'), 'Deal', 'screened', 'Deal screening', x.get('company'), basis='Article date', extra='alzheimer')
    for x in load('alerts.json', default={'records': []})['records']:
        add(x.get('date'), x['title'], x.get('source'), 'Company', 'screened', x.get('source_type') or 'Screening', x.get('company') or '', x.get('possible_program_ids') or (), 'Reported date', 'alzheimer')

    rows = cluster(items)
    for r in rows:
        r['id'] = 'E' + entities.hashlib.sha256(('sec:'+r['filings'][0]['accession'] if r.get('filings') else r['title']+r['date']).encode()).hexdigest()[:12]
        r['drugs'] = r['drugs'][:8]
    collisions=Counter(r['id'] for r in rows)
    for r in rows:
        if collisions[r['id']]>1:
            r['id']='E'+entities.hashlib.sha256((r['title']+r['date']+r['kind']+clean_url(r['sources'][0]['url'])).encode()).hexdigest()[:16]
    by_accession={f['accession']:r['id'] for r in rows for f in r.get('filings',[])}
    for f in filings:f['event_id']=by_accession.get(f['accession'],'')
    for r in rows:
        r['related_events']=sorted({by_accession[a] for f in r.get('filings',[]) for a in f['related_accessions'] if a in by_accession and by_accession[a]!=r['id']})
    rows.sort(key=lambda r: (r['date'], r['relevant'], -list(TIERS).index(r['tier'])), reverse=True)
    trial_rows = {t['nct_id']: t for t in load('clinical_trials.json')['trials']}
    trial_company = {n: companies.canonical(t.get('company')) for n,t in trial_rows.items()}
    horizon = str(today + timedelta(days=730))[:7]
    calendar = []
    for e in master['events']:
        if not https(e.get('source')) or e['date'][:7] > horizon:
            continue
        if not ad_trial(trial_rows.get(e.get('id'))):
            held['catalyst indication or status unresolved'] += 1
            continue
        ids = sorted(trial_drugs.get(e.get('id'), ()))
        calendar.append(dict(month=e['date'][:7], day=e['date'] if len(e['date']) == 10 else '', trial=e.get('id') or '', title=tidy(e['name']), kind=e['kind'], company=trial_company.get(e.get('id')) or companies.canonical(e['company']), drugs=ids, phase=[str(p).replace('EARLY_PHASE1', 'Early Phase 1').replace('PHASE', 'Phase ') for p in e.get('phase') or [] if p != 'NA'], status=str(e.get('status') or '').replace('_', ' ').capitalize(), source=e['source'], confirmed=False))
    calendar.sort(key=lambda x:(x['month'],x['day'] or x['month']+'-99',x['trial']))
    guidance = []
    said = set()
    for w in sorted(master['windows'], key=lambda w: w['date'], reverse=True):
        end, company = window_end(w['window']), companies.canonical(w['company'])
        # "Reports Q3 2026 financial results" names a reporting period, not an event to wait for.
        period = re.search(re.escape(w['window']) + r'\s+(?:and [\w ]+)?(?:financial|results|earnings)', w['title'], re.I)
        if https(w['source']) and end and end >= str(today) and not period and (company, end) not in said:
            said.add((company, end))
            guidance.append(dict(window=w['window'], by=end, company=company, title=whole(tidy(w['title'])), date=w['date'], source=w['source']))
    guidance.sort(key=lambda w: w['by'])
    return dict(schema=SCHEMA, updated=master['updated'], window_days=WINDOW, drug_names={d['id']: d['name'] for d in db['drugs']}, tiers=TIERS, kinds=KINDS, records=rows, filings=filings, calendar=calendar, guidance=guidance, counts=dict(collected=len(items), merged=len(items) - len(rows), published=len(rows), alzheimer=sum(r['relevant'] for r in rows), calendar=len(calendar), held=dict(held)))


# ---------------------------------------------------------------- entities and evidence
def build():
    master = load('master.json')
    today = date.fromisoformat(master['updated'][:10])
    universe = load('company_universe.json')['records']
    registry = {r['nct_id']: r for r in load('registry_checks.json')['records']}
    trials = load('clinical_trials.json')['trials']
    finance = load('company_financials.json')['records']
    platform = {x['company']: x for x in load('platform.json')['issuers']}
    coverage = {r['company']: r for r in load('source_coverage.json')['records']}
    monitor = {r['company']: r for r in load('company_pipeline_monitor.json')['records']}
    curated = {p['Program ID']: p for p in sheet('AD Pipeline')}
    science = master['science']
    need(len({x['id'] for x in science}) == len(science) == len(curated), 'Program IDs must be unique and complete')

    labels = [u['company'] for u in universe] + [c.strip() for x in science for c in x['company'].split(' / ')]
    labels += [t.get('company') or '' for t in trials] + [f['company'] for f in finance]
    labels += [d[k] for d in master['deals'] for k in ('buyer', 'seller')]
    companies = entities.Companies(labels)
    alias = entities.drug_aliases()
    need(set(alias) <= set(curated), 'Drug alias names an unknown program')

    paths = json.loads((ROOT / 'scripts/therapy_paths.json').read_text())
    comparisons = compare(curated, paths)
    history = {e['key']: e for e in load('review_history.json', default={'entries': []})['entries']}
    approvals = fda_records()
    drugs, proposals = [], []
    for x in science:
        c = curated[x['id']]
        listed = alias.get(x['id'], [])
        x = dict(x, evidence_date=c['Stage/status source date'], source=c['Stage evidence URL'])
        v = verification.assess(x, registry, listed, today, authorized(x, history, today), approvals.get(re.split(r'\s*\(', x['asset'])[0].strip().lower()))
        ids = sorted(set(re.findall(r'NCT\d{8}', str(x['studyLinks']) + ' ' + str(x['trials']))))
        text = ' '.join(str(x.get(k) or '') for k in ('target', 'moa', 'family'))
        names = [a.strip() for a in re.findall(r'\(([^)]+)\)', x['asset']) if len(a.strip()) >= 4 and '/' not in a]
        from evolution_sync import extra_category
        extra=extra_category(x)
        row = dict(id=x['id'], name=x['asset'], aliases=[dict(name=a, source='') for a in names] + list({a['alias']: dict(name=a['alias'], source=a['source']) for a in listed}.values()),
                   aliases_plain=sorted({a for a in names} | {a['match'] for a in listed}), companies=companies.split(x['company']), company_label=x['company'],
                   target=x['target'], mechanism=x['moa'], modality=x['modality'], family=x['family'], categories=[p['key'] for p in paths if extra==p['key'] or any(re.search(p['pattern'],x.get(k) or '',re.I) for k in ('target','moa','family'))],
                   stage=x['stage'], status='Status not confirmed' if x['baseline'] else x['status'], recorded_status=x['status'], baseline=x['baseline'], source=x['source'], source_date=c['Stage/status source date'],
                   trials=ids, verification={k: w for k, w in v.items() if k != 'proposal'}, comparisons=[z['id'] for z in comparisons if z['program'] == x['id']], context=x['context'])
        drugs.append(row)
        if v['proposal']:
            proposals.append(dict(v['proposal'], program=x['id'], asset=x['asset'], trial=v['trial'], evidence=v['evidence'], reason=v['reason']))

    by_company = defaultdict(list)
    for d in drugs:
        for n in d['companies']:
            by_company[n].append(d['id'])
    sponsored = defaultdict(list)
    index = []
    for t in trials:
        n = companies.canonical(t.get('company'))
        sponsored[n].append(t['nct_id'])
        index.append(dict(id=t['nct_id'], title=t['title'], sponsor=n, phase=t.get('phase') or [], status=t.get('status'), updated=t.get('last_update'), completion=(t.get('primary_completion') or {}).get('date')))
    members = companies.members()
    records = {u['company']: u for u in universe}
    money = {companies.canonical(f['company']): f for f in finance}
    firms = []
    for name in sorted(set(members), key=str.casefold):
        labels_here = [name] + [m['name'] for m in members[name]]
        base = [records[n] for n in labels_here if n in records]
        if not base and not by_company[name]:
            continue
        pick = lambda k: next((b[k] for b in base if b.get(k)), None)
        cov = [coverage[n] for n in labels_here if n in coverage and coverage[n]['collector_entry']]
        f = money.get(name)
        news = any(r['news_status'] == 'retrieved' for r in cov)
        page = any(str(monitor.get(n, {}).get('status', '')).startswith(('Page checked', 'Official site checked')) for n in labels_here)
        firms.append(dict(id=entities.slug(name), name=name, members=members[name], country=pick('country'), listing=pick('listing_status'), ticker=(f or {}).get('ticker') or pick('ticker'),
                          classification=pick('classification'), classification_status=pick('classification_status'), site=pick('official_source'), pipeline=pick('pipeline_url'),
                          former=[r for r in companies.renames if companies.canonical(r['canonical']) == name],
                          acquired=[o for o in companies.ownership if o['sellerName'] == name], acquisitions=[o for o in companies.ownership if o['buyerName'] == name],
                          drugs=sorted(set(by_company[name])), trial_count=len(sponsored[name]), finance=snapshot(f, platform) if f else None,
                          source=dict(monitored=bool(cov), news=news, pipeline=page, filings=bool(f and f.get('filings')), registry=bool(sponsored[name]))))
    known = {f['name'] for f in firms}
    for d in drugs:
        need(set(d['companies']) <= known, 'Program without a company record: ' + d['id'])

    mechanisms = [dict(key=p['key'], name=p['name'], drugs=[d['id'] for d in drugs if p['key'] in d['categories']], comparisons=[c['id'] for c in comparisons if p['key'] in c['categories']]) for p in paths]
    db = dict(schema=SCHEMA, updated=master['updated'], drugs=drugs, companies=firms, trials=index, mechanisms=mechanisms, comparisons=comparisons, proposals=proposals,
              labels=dict(verification=verification.LABELS, meaning=verification.MEANING), quality=quality(drugs, firms, comparisons, universe, trials, companies))
    feed = build_feed(master, db, companies, today)
    db['quality']['feed'] = feed['counts']
    for d in drugs:
        d.pop('aliases_plain')
    check(db, feed)
    save('atlas_db.json', db)
    save('feed.json', feed)
    # Names used by the interactive dataset resolve through the same table.
    master['canonical'] = {n: v[0] for n, v in sorted(companies.link.items()) if v[0] != n}
    save('master.json', master)
    print('Unified database', {k: len(db[k]) for k in ('drugs', 'companies', 'trials', 'comparisons', 'proposals')}, dict(Counter(d['verification']['state'] for d in drugs)), feed['counts'])
    return db, feed


def sheet(name):
    s = json.loads(re.search(r'<script\b[^>]*\bid=["\']dataset["\'][^>]*>(.*?)</script>', (ROOT / 'index.html').read_text(), re.S)[1])[name]
    return [dict(zip(s['headers'], r)) for r in s['rows']]


def fda_records():
    """Original approvals listed in Drugs@FDA, by drug name."""
    out = {}
    for r in load('fda.json', default={'records': []})['records']:
        for sub in r.get('submissions') or []:
            raw = str(sub.get('submission_status_date') or '')
            if sub.get('submission_type') == 'ORIG' and sub.get('submission_status') == 'AP' and re.fullmatch(r'\d{8}', raw):
                when = f'{raw[:4]}-{raw[4:6]}-{raw[6:]}'
                number = re.sub(r'\D', '', r['application_number'])
                old = out.get(r['drug'].lower())
                if not old or when < old['date']:
                    out[r['drug'].lower()] = dict(application=r['application_number'], date=when, url='https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo=' + number)
    return out


def authorized(x, history, today):
    """The owner's approval workflow is the only route to "Verified"."""
    e = history.get('P-' + x['id'], {})
    v = e.get('values', {})
    when = full_day(e.get('reviewed_on') or (e.get('applied') or '')[:10])
    if not (e.get('action') == 'approved' and e.get('authorization') and https(e.get('source')) and when) or x['baseline'] or v.get('stage') != x['stage'] or v.get('status') != x['status']:
        return None
    posted = str(x.get('posted') or '')[:10]
    current = 0 <= (today - when).days <= 90 and posted <= str(when)
    return dict(label='Verified' if current else 'Recheck due', date=str(when), source=e['source'])


CATEGORY = {'Amyloid-beta': ['amyloid'], 'Amyloid-beta / BBB': ['amyloid', 'bbb'], 'Gamma-secretase': ['amyloid'], 'BACE1 / amyloid production': ['amyloid'], 'Tau': ['tau'], 'Tau + amyloid': ['tau', 'amyloid'],
            'TREM2 / microglia': ['immune'], '5-HT6 / symptoms': ['synapse'], 'GLP-1 / metabolic': ['insulin'], 'Progranulin / lysosomes': ['proteostasis'], 'RAGE / inflammation': ['immune']}


def compare(curated, paths):
    """One list for every failure comparison. The review state always travels with the record."""
    keys = {p['key'] for p in paths}
    asset = {p['Candidate / asset'].lower(): i for i, p in curated.items()}

    def program(label):
        s = label.split(';')[0].strip()
        for option in [s] + re.findall(r'\(([^)]+)\)', s) + [re.sub(r'\s*\([^)]*\)', '', s)]:
            for name, i in asset.items():
                if option.lower() == name or option.lower() in [p.strip(' )').lower() for p in name.split('(')]:
                    return i
        return ''
    out = []
    for r in sheet('MOA Failure Comparisons'):
        need(r['Pathway'] in CATEGORY, 'Assign a therapeutic category to pathway ' + r['Pathway'])
        i = r['Comparison ID']
        out.append(dict(id=i, categories=CATEGORY[r['Pathway']], earlier=r['Failed candidate / MOA'], later=r['New candidate / approach'], program=program(r['New candidate / approach']), observed=r['Observed failure'],
                        hypothesis=r['Possible explanation (not proven)'], difference=r['What is different / rationale'], uncertainty=r['Remaining risk / next test'], result=r['Evidence grade (conservative)'], review='curated', checked=r['Reviewed'],
                        sources=[u for u in (r['Historical evidence URL'], r['New program evidence URL'], r['Additional evidence URL']) if https(u)], page='/failures/' + i + '/'))
    extra = json.loads((ROOT / 'config/therapy_comparisons.json').read_text())['records']
    from apply_verified_updates import digest
    from review_center import history, latest
    decisions = latest(history())
    for r in extra:
        need(r['path'] in keys and re.fullmatch(r'S\d{2,3}', r['id']) and r['review_status'] in ('pending', 'approved', 'rejected'), 'Invalid comparison ' + r['id'])
        need(https(r['earlier_source']) and (https(r['later_source']) or r['later'].startswith('No confirmed')), 'Comparison needs sources: ' + r['id'])
        need(all(r[k].strip() for k in ('observed', 'hypothesis', 'difference', 'uncertainty', 'later_result')) and full_day(r['source_checked']), 'Incomplete comparison ' + r['id'])
        need(not r['program'] or r['program'] in curated, 'Unknown program in ' + r['id'])
        if r['review_status'] != 'pending':
            raise ValueError('Proposed FITE approvals must go through the authorized review workflow; direct config promotion forbidden')
        decision = decisions.get('Q-'+r['id'], {})
        approved = (decision.get('state') == 'approved' and bool(decision.get('authorization'))
                    and decision.get('record', {}).get('current', {}).get('Claim fingerprint') == digest(r)
                    and full_day(decision.get('reviewed_on', '')) and decision['reviewed_on'] <= date.today().isoformat())
        # Only a current, authenticated ledger decision can promote a proposal.
        if decision.get('state') == 'rejected' and decision.get('authorization') and decision.get('record',{}).get('current',{}).get('Claim fingerprint') == digest(r):
            continue
        out.append(dict(id=r['id'], categories=[r['path']], earlier=r['earlier'], later=r['later'], program=r['program'] or '', observed=r['observed'], hypothesis=r['hypothesis'], difference=r['difference'], uncertainty=r['uncertainty'],
                        result=r['later_result'], review='curated' if approved else 'source-checked', checked=decision['reviewed_on'] if approved else r['source_checked'], sources=[u for u in (r['earlier_source'], r['later_source'], r['extra_source']) if https(u)], page='/failures/' + r['id'] + '/'))
    need(len({c['id'] for c in out}) == len(out), 'Repeated comparison ID')
    lead = lambda text: 'open' if re.match(r'No (?:confirmed|direct)|Potential ', text) else re.split(r'[;,(]', text)[0].strip().lower()
    pairs = Counter((lead(c['earlier']), lead(c['later'])) for c in out)
    need(max(pairs.values()) == 1, 'The same comparison appears twice: ' + str([k for k, n in pairs.items() if n > 1]))
    need(all(any(k in c['categories'] for c in out) or any(r['path']==k for r in extra) for k in keys), 'Every therapeutic category needs a comparison or historical proposal')
    return out


def runway(cash, securities, use):
    """Months of cash at the reported operating cash use. Short-term securities count when the same balance sheet reports them."""
    if not use or not cash or not use.get('burn') or use['burn'] <= 0 or cash.get('end') != use.get('end') or cash.get('value',-1) < 0:
        return None
    included = bool(securities and securities['end'] == cash['end'] and securities.get('value',-1) >= 0 and (not cash.get('url') or not securities.get('url') or cash['url']==securities['url']))
    total = cash['value'] + (securities['value'] if included else 0)
    months=total/use['burn']
    return dict(use, months=round(months, 1), band='Under 12' if months<12 else '12–24' if months<=24 else 'Over 24', liquidity=total, securities_included=included)


def on_topic(title, conditions):
    """Strict Alzheimer-specific indication screen; not a general dementia classifier."""
    return ad_trial(dict(title=title, conditions=conditions or []))


def snapshot(f, platform):
    """Reported figures only, each with its period and filing."""
    facts = f.get('reported_facts') or {}

    def fact(*names):
        for n in names:
            v = facts.get(n)
            if v and v.get('unit') == 'USD':
                return dict(value=v['val'], start=v.get('start'), end=v['end'], form=v.get('form'), url=v.get('filing_url') or f.get('source'), concept=n)
    p = platform.get(f['company'], {})
    current = bool(p.get('current')) and f.get('source_status') not in ('fetch_failed','not_revalidated')
    market = f.get('market') or {}
    cash, securities = fact('CashAndCashEquivalentsAtCarryingValue'), fact('ShortTermInvestments')
    base = 'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=' + str(f['id']) + '&type=10-K'
    return dict(issuer=f.get('issuer'), cik=f['id'], period=(f.get('latest_report') or {}).get('end'), current=current, cash=cash, securities=securities,
                revenue=fact('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax'), rd=fact('ResearchAndDevelopmentExpense'), net=fact('NetIncomeLoss'), runway=runway(cash, securities, p.get('cash')) if current else None,
                float=dict(market['public_float'], value=market['public_float']['val'], url=base) if market.get('public_float') else None, shares=dict(market['shares_outstanding'], value=market['shares_outstanding']['val'], url=base) if market.get('shares_outstanding') else None, status=f.get('review_status'))


def whole(text):
    """Guidance quotes are cut from longer pages. Drop a broken first word and mark the cut."""
    return '… ' + text.split(' ', 1)[-1] if text[:1].islower() else text


def window_end(text):
    """Last day of a guidance window such as "Q4 2026", "First Quarter 2027" or "H2 2026"."""
    year = re.search(r'\b(20\d\d)\b', text)
    if not year:
        return None
    low = text.lower()
    ends = ('03-31', '06-30', '09-30', '12-31')
    for index, names in enumerate((('q1', 'first quarter'), ('q2', 'second quarter'), ('q3', 'third quarter'), ('q4', 'fourth quarter'))):
        if any(name in low for name in names):
            return year[1] + '-' + ends[index]
    if re.search(r'\bh1\b|first half|mid', low):
        return year[1] + '-06-30'
    return year[1] + '-12-31'


def quality(drugs, firms, comparisons, universe, trials, companies):
    """Measured coverage. Each metric states its own numerator and denominator."""
    n = len(drugs)
    states = Counter(d['verification']['state'] for d in drugs)
    base = [d for d in drugs if d['baseline']]
    watched = [f for f in firms if f['source']['monitored']]
    linked = [f for f in firms if f['drugs']]

    def share(part, whole):
        return dict(count=part, total=whole, percent=round(100 * part / whole, 1) if whole else 0)
    any_source = lambda f: f['source']['news'] or f['source']['pipeline'] or f['source']['filings'] or f['source']['registry']
    direct = lambda f: f['source']['news'] or f['source']['pipeline'] or f['source']['filings']
    return dict(programs=n, verification=dict(states), baseline=len(base), baseline_states=dict(Counter(d['verification']['state'] for d in base)),
                explicit_outcome=share(sum(bool(d['verification']['reason']) for d in drugs), n), source_link=share(sum(https(d['source']) for d in drugs), n),
                registry_link=share(sum(bool(d['trials']) for d in drugs), n), identity=share(sum(bool(d['verification']['method']) for d in drugs), sum(bool(d['trials']) for d in drugs)),
                company_labels=len(companies.link), companies=len(firms), merged=len(companies.link) - len({v[0] for v in companies.link.values()}), trials=len(trials),
                sources=dict(monitored=len(watched), news=share(sum(f['source']['news'] for f in watched), len(watched)), pipeline=share(sum(f['source']['pipeline'] for f in watched), len(watched)),
                             filings=share(sum(f['source']['filings'] for f in watched), len(watched)), company_or_filing=share(sum(direct(f) for f in watched), len(watched)), any_primary=share(sum(any_source(f) for f in watched), len(watched)),
                             developers_any=share(sum(any_source(f) for f in linked), len(linked))),
                comparisons=dict(total=len(comparisons), curated=sum(c['review'] == 'curated' for c in comparisons), awaiting_review=sum(c['review'] == 'source-checked' for c in comparisons),
                                 categories={k: sum(k in c['categories'] for c in comparisons) for k in sorted({k for c in comparisons for k in c['categories']})}, untraceable=sum(not c['sources'] for c in comparisons)))


def check(db, feed):
    """Refuse to publish a database that breaks its own references."""
    ids = {d['id'] for d in db['drugs']}
    names = {f['name'] for f in db['companies']}
    need(len(names) == len(db['companies']) and len({f['id'] for f in db['companies']}) == len(names), 'Repeated company')
    for f in db['companies']:
        need(set(f['drugs']) <= ids, 'Unknown program under ' + f['name'])
        need(not {m['name'] for m in f['members']} & names, 'Alias is also a company: ' + f['name'])
    for c in db['comparisons']:
        need(c['sources'] and (not c['program'] or c['program'] in ids), 'Untraceable comparison ' + c['id'])
    for d in db['drugs']:
        need(d['verification']['state'] in verification.LABELS and d['verification']['reason'], 'Missing outcome ' + d['id'])
    for r in feed['records']:
        need(r['sources'] and all(https(s['url']) for s in r['sources']) and r['tier'] in TIERS and r['kind'] in KINDS and set(r['drugs']) <= ids and r['date'] <= db['updated'][:10], 'Invalid feed record ' + r['title'])
    need(len({r['id'] for r in feed['records']}) == len(feed['records']), 'Repeated feed record')
    trial_map={t['nct_id']:t for t in load('clinical_trials.json')['trials']}
    need(all(ad_trial(trial_map.get(e['trial'])) for e in feed['calendar']), 'Non-AD or unverified catalyst')
    need(all(r['company']=='Voyager Therapeutics' for r in feed['records'] if r.get('event_key')==['vy7523','development-setback','voyager']), 'Voyager attribution mismatch')


if __name__ == '__main__':
    build()
