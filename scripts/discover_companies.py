"""Expand AD company universe from curated programs and ClinicalTrials.gov industry roles.
Registry participation is NOT proof of current AD development or asset ownership.
Standard library only. Run from repository root before deployment.
"""
import json, re, time, urllib.request, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
NOW=datetime.now(timezone.utc).isoformat()

def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default

def key(s):
    return re.sub(r'[^a-z0-9]','',str(s).lower())

ALIASES={'bms':'Bristol Myers Squibb','jj':'Johnson & Johnson','ionis':'Ionis Pharmaceuticals','elilillyandcompany':'Eli Lilly','glaxosmithkline':'GSK'}
def canonical(name):
    return ALIASES.get(key(name),name.strip())

html=(ROOT/'index.html').read_text()
base=json.loads(re.search(r'<script[^>]*id="dataset"[^>]*>(.*?)</script>',html,re.S)[1])
companies={}
def entry(name):
    name=canonical(name); k=key(name)
    return companies.setdefault(k,dict(company=name,curated_names=[],curated_assets=[],registry_trials=[],registry_names=[],listing_status='Needs verification',ticker=None,official_source=None,rss=None))
for row in base['Company Index']['rows']:
    r=dict(zip(base['Company Index']['headers'],row)); name=r['Company / named development partner']; c=entry(name)
    c['curated_names'].append(name)
    c['curated_assets'].append(dict(examples=r.get('Example programs (up to 4)'),clinical_count=r.get('Clinical assets'),preclinical_count=r.get('Preclinical assets'),pathways=r.get('Major pathways (up to 3)')))
    if r.get('Listing status') not in (None,'Unknown / verify'):
        c['listing_status']=r['Listing status']; c['ticker']=r.get('Listing identifier (verify)'); c['listing_evidence']=r.get('Listing evidence URL'); c['listing_evidence_date']=r.get('Listing evidence checked')
    c['official_source']=r.get('Investor / company source') or c['official_source']
for r in load(ROOT/'config/company_sources.json',[]):
    c=entry(r['company']); c['official_source']=r.get('source_page') or c['official_source']; c['rss']=r.get('rss') or c['rss']

# Query all pages, including completed/terminated trials for historical coverage.
# Industry class supplied by registry; no heuristic guessing from organization names.
params={'query.cond':'Alzheimer Disease','pageSize':100,'format':'json','fields':'NCTId,BriefTitle,StudyType,OverallStatus,Phase,LeadSponsorName,LeadSponsorClass,CollaboratorName,CollaboratorClass,InterventionName,InterventionType,LastUpdatePostDate'}
seen=set(); pages=0
while True:
    url='https://clinicaltrials.gov/api/v2/studies?'+urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AD-Competitive-Intelligence/1.0'}),timeout=60) as response:
                result=json.load(response)
            break
        except (OSError,ValueError):
            if attempt==3: raise
            time.sleep(2**attempt)
    pages+=1
    for study in result.get('studies',[]):
        p=study.get('protocolSection',{}); i=p.get('identificationModule',{}); n=i.get('nctId')
        design=p.get('designModule',{}); arms=p.get('armsInterventionsModule',{}); sc=p.get('sponsorCollaboratorsModule',{}); status=p.get('statusModule',{})
        if not n or design.get('studyType')!='INTERVENTIONAL': continue
        drugs=[x.get('name') for x in arms.get('interventions',[]) if x.get('type') in ('DRUG','BIOLOGICAL','GENETIC') and x.get('name')]
        if not drugs: continue
        seen.add(n)
        for role,org in [('Lead sponsor',sc.get('leadSponsor',{}))]+[('Collaborator',x) for x in sc.get('collaborators',[])]:
            if org.get('class')!='INDUSTRY' or not org.get('name'): continue
            c=entry(org['name'])
            if org['name'] not in c['registry_names']: c['registry_names'].append(org['name'])
            c['registry_trials'].append(dict(nct_id=n,role=role,phase=design.get('phases',[]),status=status.get('overallStatus'),interventions=drugs,title=i.get('briefTitle'),source='https://clinicaltrials.gov/study/'+n))
    token=result.get('nextPageToken')
    if not token: break
    if token==params.get('pageToken'): raise RuntimeError('Repeated pagination token')
    params['pageToken']=token; time.sleep(.15)
if not seen: raise RuntimeError('Empty registry result; preserving previous output')
for c in companies.values():
    c['registry_trials']=list({(t['nct_id'],t['role']):t for t in c['registry_trials']}.values())
    c['registry_trial_count']=len({t['nct_id'] for t in c['registry_trials']})
    c['ongoing_trial_count']=len({t['nct_id'] for t in c['registry_trials'] if t['status'] in ('RECRUITING','ACTIVE_NOT_RECRUITING','ENROLLING_BY_INVITATION','NOT_YET_RECRUITING')})
    c['coverage']='Curated + registry' if c['curated_names'] and c['registry_trials'] else 'Curated / configured' if c['curated_names'] or c['official_source'] else 'Registry discovery lead'
    c['news_monitoring']='RSS configured (retrieval not confirmed)' if c['rss'] else 'Manual source review' if c['official_source'] else 'Official source needed'
    c['review_status']='Verify legal identity, ownership and current AD program status'
rows=sorted(companies.values(),key=lambda c:c['company'].casefold())
obj=dict(last_updated=NOW,total_records=len(rows),registry_pages=pages,qualifying_trials=len(seen),records=rows,limitations='Registry industry organizations include historical sponsors and collaborators, not necessarily current AD drug developers. Preclinical-only discovery requires external curation. Aliases are limited; duplicates may remain.')
p=DATA/'company_universe.json'; tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)); tmp.replace(p)
print(f'{len(rows)} company/organization records; {len(seen)} qualifying trials across {pages} pages')
