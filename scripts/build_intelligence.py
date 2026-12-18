"""AD intelligence screening. Evidence leads, not automatic scientific conclusions.
Uses existing local data only; no API keys or extra packages. AD_ROOT supports tests.
"""
import json, re, hashlib, os
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import defaultdict
ROOT=Path(os.getenv('AD_ROOT',Path(__file__).resolve().parents[1])); DATA=ROOT/'data'; DATA.mkdir(parents=True,exist_ok=True)
STAMP=datetime.now(timezone.utc).isoformat(); health={}

def load(name):
    p=DATA/name
    if not p.exists():
        health[name]={'status':'missing'}; return {}
    d=json.loads(p.read_text())
    if not isinstance(d,dict): raise ValueError(f'{name}: expected object')
    health[name]={'status':'available','timestamp':d.get('last_updated') or d.get('last_checked')}; return d

def rows(d,key):
    a=d.get(key,[])
    if not isinstance(a,list) or any(not isinstance(x,dict) for x in a): raise ValueError(f'Invalid {key} collection')
    return a

def save(name,records,**extra):
    p=DATA/name; tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(dict(last_updated=STAMP,total_records=len(records),records=records,**extra),ensure_ascii=False,indent=2,allow_nan=False)+'\n'); tmp.replace(p)

def uid(*parts): return hashlib.sha256('|'.join(map(str,parts)).encode()).hexdigest()[:20]
def norm(v): return re.sub(r'[^a-z0-9]+',' ',str(v or '').lower()).strip()
def text(v): return v if isinstance(v,str) else ''
def aliases(v):
    s=text(v); a=[re.sub(r'\([^)]*\)','',s),*re.findall(r'\(([^)]*)\)',s)]
    return {x.strip() for x in a if len(norm(x))>=5 and norm(x) not in {'unknown','placebo','not verified','not disclosed','combination','other'}}
def hit(a,s):
    # Allow spacing or hyphen variation in development codes, not arbitrary substrings.
    if re.fullmatch(r'[A-Za-z]{2,8}[- ]?\d{2,8}[A-Za-z]?',a):
        pattern=re.escape(re.sub(r'[- ]','',a)); pattern=re.sub(r'(?<=[A-Za-z])(?=\d)',r'[- ]?',pattern,count=1)
    else: pattern=re.escape(a)
    return bool(re.search(r'(?<!\w)'+pattern+r'(?!\w)',s,re.I))
def ncts(v): return set(re.findall(r'NCT\d{8}',str(v or ''),re.I))
def url(v): return v if isinstance(v,str) and re.match(r'https?://',v) else None

m=re.search(r'<script\b[^>]*\bid=["\']dataset["\'][^>]*>(.*?)</script>',(ROOT/'index.html').read_text(),re.S)
if not m: raise ValueError('Embedded curated dataset missing')
base=json.loads(m[1])
def sheet(name):
    s=base[name]
    if any(len(r)!=len(s['headers']) for r in s['rows']): raise ValueError('Invalid sheet '+name)
    return [dict(zip(s['headers'],r)) for r in s['rows']]
programs=sheet('AD Pipeline'); byid={p['Program ID']:p for p in programs}
if len(byid)!=len(programs) or not programs: raise ValueError('Invalid curated program IDs')
A={pid:aliases(p.get('Candidate / asset')) for pid,p in byid.items()}
N=defaultdict(set)
for pid,p in byid.items():
    for n in ncts(p.get('NCT IDs')): N[n.upper()].add(pid)

def match(s): return sorted(pid for pid,aa in A.items() if any(hit(a,s) for a in aa))

def links(s):
    names=set(match(s)); ids=set().union(*(N.get(n.upper(),set()) for n in ncts(s))) if ncts(s) else set()
    # Conflicting registry/name evidence is retained as ambiguity, not resolved by guess.
    return sorted(names|ids)

failure_patterns={
 'Efficacy / endpoint signal':r'\b(?:did not|failed to) (?:meet|achieve|reach)\b|\bmiss(?:ed|es) (?:its |the |both )?(?:co[- ]?)?primary endpoint|\bno (?:significant |meaningful |clinical )?(?:benefit|efficacy|improvement|difference)\b|\bnegative (?:trial|results)\b',
 'Futility signal':r'\bfutil(?:ity|e)\b',
 'Safety signal':r'\b(?:unacceptable safety|safety concerns|dose[- ]limiting toxicit\w*|clinical hold|stopp\w+ due to adverse events)\b',
 'Operational / commercial signal':r'\b(?:lack of funding|financial constraints|business decision|strategic decision|portfolio prioritization|slow recruitment|poor enrollment)\b',
 'Discontinuation signal — reason unverified':r'\b(?:discontinu(?:e|es|ed|ation|ing)|terminat(?:ed|ion)|suspend(?:ed|s)|deprioriti[sz](?:ed|ation)|halted|withdrawn|stopped)\b'}
patterns={
 'Preclinical lead':r'preclinical|drug discovery|ind.enabling|development candidate|mouse model|murine|organoid|lead optimization',
 'Mechanistic evidence lead':r'target engagement|biomarker|mechanism|blood.brain barrier|pharmacodynamic',
 'Clinical evidence lead':r'clinical trial|phase [123]|primary endpoint|randomi[sz]ed|topline|efficacy|safety',
 'Potential regulatory event':r'\bfda\b|\bema\b|regulatory approval|complete response letter',
 'Potential corporate event':r'licensing|acquisition|collaboration|partnership'}
AD=r'\balzheimer\w*\b|\bamyloid[- ]?beta\b|\bAD dementia\b'
def signals(s): return [k for k,v in failure_patterns.items() if re.search(v,s,re.I)]
def peers(ids):
    if len(ids)!=1: return []
    target=norm(byid[ids[0]].get('Primary target / pathway'))
    if target in {'','unknown','not disclosed','other','not specified'}: return []
    return [dict(program_id=pid,candidate=p.get('Candidate / asset'),company=p.get('Developer / company'),stage=p.get('Latest documented stage')) for pid,p in byid.items() if pid not in ids and norm(p.get('Primary target / pathway'))==target]

def failrow(r,reason,**extra):
    return dict(r,failure_signal_types=reason,possible_same_target_programs=peers(r['possible_program_ids']),observed_failure=None,failure_explanation=None,differentiation=None,**extra)

registry=load('clinical_trials.json'); trials={r['nct_id']:r for r in rows(registry,'trials') if re.fullmatch(r'NCT\d{8}',str(r.get('nct_id','')))}
news=load('company_news.json'); pub=load('pubmed.json'); records=[]; failures={}
for source,items in [('Company announcement',rows(news,'articles')),('PubMed',rows(pub,'articles'))]:
    for a in items:
        title=text(a.get('title')); link=url(a.get('source') or a.get('url') or a.get('link'))
        if not title or not link: continue
        summary=' '.join(text(a.get(k)) for k in ('summary','description','abstract','snippet'))[:12000]
        content=title+' '+summary; ids=links(content); title_ids=links(title)
        source_type=a.get('source_type') or source
        # Require AD context or a known program; target words alone are not disease proof.
        if not ids and not re.search(AD,content,re.I): continue
        cats=[k for k,v in patterns.items() if re.search(v,content,re.I)]
        sig=signals(content)
        if sig: cats.append('Potential clinical failure')
        if not cats: continue
        r=dict(id=uid(link),title=title,source=link,source_type=source_type,company=a.get('company'),date=a.get('published') or a.get('date'),first_detected=a.get('first_detected'),categories=cats,possible_program_ids=ids,review_status='Pending scientific review',method='Title and available summary keyword screening; candidate/NCT links are unverified',match_scope='title' if title_ids else 'summary or unresolved')
        records.append(r)
        if sig:
            # Summary-only failure language may describe a comparator or background study.
            # If the title does not uniquely identify the same candidate, prevent confident FITE pairing.
            fid=ids if len(ids)==1 and title_ids==ids and signals(title) else []
            f=dict(r,possible_program_ids=fid,screened_program_ids=ids)
            failures[r['id']]=failrow(f,sig,screening_excerpt=summary[:1000],attribution_status='Candidate and failure signal in headline; verify' if fid else 'Failure attribution unresolved; review source')

# Unified event routing. Consolidate at source level, with conservative candidate attribution.
unified=load('unified_intelligence.json')
unified_groups=defaultdict(list)
for u in rows(unified,'records'):
    # Historical FDA submission inventory is retained in the unified ledger, not flooded into fresh alerts.
    if u.get('source_type')=='FDA record' and (u.get('date') or '')<(datetime.now(timezone.utc)-timedelta(days=90)).date().isoformat():continue
    if u.get('current_input') and u.get('event_type') in {'discontinuation','endpoint_failure','safety','clinical_progress','mechanistic','regulatory','corporate'} and url(u.get('source')):
        unified_groups[u['source']].append(u)
u_cats={'discontinuation':'Potential clinical failure','endpoint_failure':'Potential clinical failure','safety':'Potential clinical failure','clinical_progress':'Clinical evidence lead','mechanistic':'Mechanistic evidence lead','regulatory':'Potential regulatory event','corporate':'Potential corporate event'}
u_failure={'discontinuation':'Discontinuation signal — reason unverified','endpoint_failure':'Efficacy / endpoint signal','safety':'Safety signal'}
for link,group in unified_groups.items():
    # One source may describe multiple candidates. Never combine conflicting candidate attributions.
    group.sort(key=lambda r:(r.get('event_type') not in u_failure,not bool(r.get('possible_program_ids')),r['id']))
    u=group[0]; cats=sorted({u_cats[g['event_type']] for g in group})
    allids=sorted({pid for g in group for pid in g.get('screened_program_ids',[]) if pid in byid})
    ids=sorted({pid for g in group for pid in g.get('possible_program_ids',[]) if pid in byid})
    rid=uid(link)
    r=dict(id=rid,title=u['title'],source=link,source_type=u['source_type'],company=u.get('company'),date=u.get('date'),first_detected=u.get('first_detected'),categories=cats,possible_program_ids=ids if len(ids)==1 and len(allids)==1 else [],review_status='Pending scientific review',method='Unified cross-source screening; not a verified outcome',unified_event_ids=[g['id'] for g in group],related_primary_source=u.get('related_primary_source'))
    # Preserve richer native evidence categories, and replace duplicate source rows in final dedup.
    native=next((z for z in reversed(records) if z['id']==rid),None)
    if native:r['categories']=sorted(set(native['categories'])|set(cats))
    records.append(r)
    fg=[g for g in group if g['event_type'] in u_failure]
    if fg:
        fids=sorted({pid for g in fg for pid in g.get('possible_program_ids',[]) if pid in byid})
        # Every asset-specific failure signal must refer to one candidate; unresolved signals cannot establish a FITE pairing.
        fid=fids if len(fids)==1 and all(g.get('possible_program_ids')==fids for g in fg) and len(allids)==1 else []
        f=dict(r,possible_program_ids=fid,screened_program_ids=allids)
        failures[rid]=failrow(f,sorted({u_failure[g['event_type']] for g in fg}),screening_excerpt=' | '.join(dict.fromkeys(g.get('excerpt','') for g in fg))[:1000],attribution_status='Unified candidate attribution; verify source' if fid else 'Unresolved unified signal; no automatic candidate pairing')

# Manual source equivalence is recorded in the supplemental source file; retain each source
# but pass the explicitly linked references into FITE to avoid duplicate comparisons.
for r in failures.values():
    refs=[dict(title=g['title'],source=g['source'],source_type=g['source_type']) for g in rows(unified,'records') if g.get('current_input') and g.get('related_primary_source')==r.get('source')]
    if refs:r['supporting_sources']=list({x['source']:x for x in refs}.values())

# Registry stops are trial-level signals, never automatic program discontinuations.
for n,t in trials.items():
    status=norm(t.get('status') or t.get('overall_status'))
    if status not in {'terminated','withdrawn','suspended'}: continue
    reason=' '.join(text(t.get(k)) for k in ('why_stopped','whyStopped','stop_reason','termination_reason'))
    title=text(t.get('title') or t.get('brief_title') or t.get('briefTitle')) or n
    # Explicit baseline trial link is required for candidate-specific pairing; a title mention alone is insufficient.
    ids=sorted(N.get(n,set())); named=match(title); ids=ids if len(ids)==1 and (not named or named==ids) else []
    # No efficacy inference from status alone; withdrawal/operational stops not fed as specific failures.
    sig=signals(reason); relevant=any(x in sig for x in ('Efficacy / endpoint signal','Futility signal','Safety signal'))
    if not relevant or status=='withdrawn': ids=[]
    r=dict(id=uid('registry-stop',n),title=f'{n}: {status} — {title}',source=url(t.get('source')) or 'https://clinicaltrials.gov/study/'+n,source_type='Registry trial status',company=t.get('sponsor'),date=t.get('last_update') or t.get('last_update_date'),date_basis='Registry update date; not necessarily stop date',categories=['Potential clinical failure'],possible_program_ids=ids,review_status='Pending scientific review',method='Registry trial stop screening; not proof of program or target failure')
    failures[r['id']]=failrow(r,sig or ['Trial stopped — reason unavailable or unclassified'],nct_id=n,trial_status=status,reported_stop_reason=reason or None,screened_program_ids=sorted(N.get(n,set())|set(named)),attribution_status='Trial-level signal; verify AD population, intervention and outcome')

# Preserve historical evidence separately; do not relabel known FITE comparisons as new failures.
historical=[]
for c in sheet('MOA Failure Comparisons'):
    historical.append(dict(id=uid('curated',c['Comparison ID']),comparison_id=c['Comparison ID'],title=c.get('Failed candidate / MOA'),source=url(c.get('Historical evidence URL')),source_type='Curated historical FITE baseline',date=c.get('Failure phase / year'),observed_failure=c.get('Observed failure'),failure_explanation=c.get('Possible explanation (not proven)'),possible_program_ids=match(text(c.get('Failed candidate / MOA'))),review_status='Inherited curated evidence; not freshly revalidated'))

# Retain previous screened failure leads with provenance, without silently carrying unsafe candidate attribution forward.
old=load('moa_failure_intelligence.json')
for r in rows(old,'records'):
    if r.get('id') and r['id'] not in failures and url(r.get('source')):
        failures[r['id']]=dict(r,current_input=False,possible_program_ids=[],possible_same_target_programs=[],review_status='Historical screening lead; candidate attribution requires review')
# Deduplicate source records by stable URL ID.
records=list({r['id']:r for r in records}.values()); pre=[r for r in records if 'Preclinical lead' in r['categories']]; evidence=[r for r in records if any(c in r['categories'] for c in ('Mechanistic evidence lead','Clinical evidence lead'))]
verification=[]
for pid,p in byid.items():
    ids=sorted(n.upper() for n in ncts(p.get('NCT IDs'))); linked=[trials[n] for n in ids if n in trials]
    verification.append(dict(program_id=pid,candidate=p.get('Candidate / asset'),company=p.get('Developer / company'),curated_stage=p.get('Latest documented stage'),curated_evidence_date=p.get('Stage/status source date'),curated_source=p.get('Stage evidence URL'),registry_snapshot=registry.get('last_updated'),linked_trials=[{k:t.get(k) for k in ('nct_id','phase','status','source')} for t in linked],registry_coverage=f'{len(linked)}/{len(ids)} linked IDs' if ids else 'No baseline NCT IDs',review_status='Drug-level review required'))
old_alerts=load('alerts.json'); alerts={r['id']:r for r in rows(old_alerts,'records') if r.get('id')}
for r in records+list(failures.values()):
    if any(c in r.get('categories',[]) for c in ('Potential clinical failure','Potential regulatory event','Potential corporate event')):
        if r.get('unified_event_ids'):
            prior=alerts.get(r['id'],{})
            alerts[r['id']]=dict(r,first_detected=prior.get('first_detected') or r.get('first_detected') or STAMP,priority='Review promptly; not confirmed')
        else: alerts.setdefault(r['id'],dict(r,first_detected=r.get('first_detected') or STAMP,priority='Review promptly; not confirmed'))
coverage=[dict(source='ClinicalTrials.gov',file='clinical_trials.json',timestamp=registry.get('last_updated'),count=len(trials)),dict(source='PubMed',file='pubmed.json',timestamp=pub.get('last_updated'),count=len(rows(pub,'articles'))),dict(source='Company announcements',file='company_news.json',timestamp=news.get('last_checked'),count=len(rows(news,'articles')),details=news.get('source_status',[]))]
for fn in ('fda.json','sec_filings.json','review_queue.json'):
    x=load(fn); coverage.append(dict(source=fn,file=fn,timestamp=x.get('last_updated'),count=len(x.get('records',x.get('filings',x.get('events',[]))))))
# Fail before publication if required source is absent; no empty overwrite of all outputs.
if health['clinical_trials.json']['status']!='available' or not trials: raise ValueError('Clinical registry unavailable or empty; prior outputs retained')
save('preclinical_discovery.json',pre,coverage=coverage,source_health=health)
save('moa_failure_intelligence.json',list(failures.values()),historical_records=historical,historical_count=len(historical),source_health=health,limitations='Screening only; curated historical comparisons are separate, and trial stops do not prove efficacy failure.')
save('scientific_evidence.json',evidence,source_health=health)
save('pipeline_revalidation.json',verification,coverage=coverage)
save('alerts.json',list(alerts.values()),delivery='Website feed only; no email delivery')
print(f'{len(programs)} curated programs; {len(pre)} preclinical leads; {len(failures)} failure screening leads; {len(historical)} curated historical comparisons; {len(evidence)} evidence leads')
