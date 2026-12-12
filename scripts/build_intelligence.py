"""Build review queues from existing AD data; never infer clinical success or program status."""
import json, re, hashlib
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
NOW=datetime.now(timezone.utc); stamp=NOW.isoformat()

def load(name):
    p=DATA/name
    return json.loads(p.read_text()) if p.exists() else {}

def save(name, records, **extra):
    p=DATA/name; tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(last_updated=stamp,total_records=len(records),records=records,**extra),indent=2,ensure_ascii=False)); tmp.replace(p)

html=(ROOT/'index.html').read_text()
m=re.search(r'<script[^>]*id="dataset"[^>]*>(.*?)</script>',html,re.S)
if not m: raise ValueError('Embedded curated dataset not found')
base=json.loads(m.group(1)); sheet=base['AD Pipeline']; programs=[dict(zip(sheet['headers'],r)) for r in sheet['rows']]
registry=load('clinical_trials.json'); trials={r['nct_id']:r for r in registry.get('trials',[])}
news=load('company_news.json'); pub=load('pubmed.json'); queue=load('review_queue.json')
# Use source titles only. Matches are leads, not evidence of a conclusion.
patterns={
 'Preclinical lead':r'preclinical|drug discovery|ind.enabling|development candidate|mouse model|murine|organoid|lead optimization',
 'Potential clinical failure':r'did not meet|failed to meet|futility|discontinu(?:ed|ation|ing)|clinical hold|negative results',
 'Mechanistic evidence lead':r'target engagement|biomarker|mechanism|blood.brain barrier|pharmacodynamic',
 'Clinical evidence lead':r'clinical trial|phase [123]|primary endpoint|randomi[sz]ed|topline|efficacy|safety',
 'Potential regulatory event':r'\bfda\b|\bema\b|regulatory approval|complete response letter',
 'Potential corporate event':r'licensing|acquisition|collaboration|partnership'}

def aliases(name):
    # Match full candidate names and parenthesized codes only, excluding very short strings.
    s=str(name or ''); return [a.strip() for a in [re.sub(r'\([^)]*\)','',s),*re.findall(r'\(([^)]*)\)',s)] if len(a.strip())>=5]

def matches(title):
    return [p['Program ID'] for p in programs if any(re.search(r'(?<!\w)'+re.escape(a)+r'(?!\w)',title,re.I) for a in aliases(p.get('Candidate / asset')))]

records=[]; seen=set()
for source,items in [('Company announcement',news.get('articles',[])),('PubMed',pub.get('articles',[]))]:
    for a in items:
        title=a.get('title') or ''; url=a.get('source') or ''
        if not title or not url: continue
        id=hashlib.sha256(url.encode()).hexdigest()[:20]
        if id in seen: continue
        seen.add(id)
        cats=[k for k,v in patterns.items() if re.search(v,title,re.I)]
        if not cats: continue
        linked=matches(title)
        records.append(dict(id=id,title=title,source=url,source_type=source,company=a.get('company'),date=a.get('published') or a.get('date'),categories=cats,possible_program_ids=linked,review_status='Pending scientific review',method='Title keyword screening; possible exact-name matches only'))
pre=[r for r in records if 'Preclinical lead' in r['categories']]
fail=[]
for r in records:
    if 'Potential clinical failure' not in r['categories']: continue
    targets={p['Primary target / pathway'] for p in programs if p['Program ID'] in r['possible_program_ids'] and p.get('Primary target / pathway')}
    peers=[dict(program_id=p['Program ID'],candidate=p['Candidate / asset'],company=p['Developer / company'],stage=p['Latest documented stage']) for p in programs if p.get('Primary target / pathway') in targets and p['Program ID'] not in r['possible_program_ids']]
    fail.append(dict(r,possible_same_target_programs=peers,observed_failure=None,failure_explanation=None,differentiation=None))
evidence=[r for r in records if any(c in r['categories'] for c in ['Mechanistic evidence lead','Clinical evidence lead'])]
verification=[]
for p in programs:
    ids=re.findall(r'NCT\d{8}',str(p.get('NCT IDs') or '')); linked=[trials[i] for i in ids if i in trials]
    verification.append(dict(program_id=p['Program ID'],candidate=p['Candidate / asset'],company=p['Developer / company'],curated_stage=p['Latest documented stage'],curated_evidence_date=p['Stage/status source date'],curated_source=p['Stage evidence URL'],registry_snapshot=registry.get('last_updated'),linked_trials=[dict(nct_id=t['nct_id'],phase=t.get('phase'),status=t.get('status'),source=t.get('source')) for t in linked],registry_coverage=f'{len(linked)}/{len(ids)} linked IDs' if ids else 'No baseline NCT IDs',review_status='Drug-level review required'))
old=load('alerts.json'); old_records={r['id']:r for r in old.get('records',[])}
for r in records:
    if any(c in r['categories'] for c in ['Potential clinical failure','Potential regulatory event','Potential corporate event']):
        old_records.setdefault(r['id'],dict(r,first_detected=stamp,priority='Review promptly; not confirmed'))
# Keep an explicit source availability indicator, including partial feed coverage.
coverage=[dict(source='ClinicalTrials.gov',file='clinical_trials.json',timestamp=registry.get('last_updated'),count=len(trials)),dict(source='PubMed',file='pubmed.json',timestamp=pub.get('last_updated'),count=len(pub.get('articles',[]))),dict(source='Company RSS',file='company_news.json',timestamp=news.get('last_checked'),count=len(news.get('articles',[])),details=news.get('source_status',[]))]
for filename in ['fda.json','sec_filings.json','review_queue.json']:
    x=load(filename); coverage.append(dict(source=filename,file=filename,timestamp=x.get('last_updated'),count=len(x.get('records',x.get('filings',x.get('events',[]))))))
save('preclinical_discovery.json',pre,coverage=coverage);save('moa_failure_intelligence.json',fail);save('scientific_evidence.json',evidence);save('pipeline_revalidation.json',verification,coverage=coverage);save('alerts.json',list(old_records.values()),delivery='Website feed only; no email delivery')
print(f'{len(programs)} curated programs reviewed for registry coverage; {len(pre)} discovery leads; {len(fail)} failure leads; {len(evidence)} evidence leads')
