"""Expand AD company universe from curated programs and ClinicalTrials.gov industry roles.
Registry participation is NOT proof of current AD development or asset ownership.
Standard library only. Run from repository root before deployment.
"""
import json, re, time, urllib.request, urllib.parse, os
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(os.getenv('AD_ROOT',Path(__file__).resolve().parents[1]))
DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
NOW=datetime.now(timezone.utc).isoformat()

def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default

def key(s):
    return re.sub(r'[^a-z0-9]','',str(s).lower())

ALIASES={'bms':'Bristol Myers Squibb','jj':'Johnson & Johnson','ionis':'Ionis Pharmaceuticals','elilillyandcompany':'Eli Lilly','glaxosmithkline':'GSK'}
sources=load(ROOT/'config/company_sources.json',[])
for r in sources:
    if r.get('canonical_company'): ALIASES[key(r['company'])]=r['canonical_company']
# Explicit legal-name aliases only; do not collapse subsidiaries into parents.
ALIASES.update({'elilillyandcompany':'Eli Lilly','elilillyandco':'Eli Lilly','biogeninc':'Biogen','acumenpharmaceuticalsinc':'Acumen Pharmaceuticals','alectorinc':'Alector','ionispharmaceuticalsinc':'Ionis Pharmaceuticals'})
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
    c['official_source']=r.get('Investor / company source') or c['official_source']; c['country']=r.get('Country (selected)')
for r in sources:
    c=entry(r['company']); c['official_source']=r.get('source_page') or c['official_source']; c['rss']=r.get('rss') or c['rss']; c['configured']=True
    for field in ('pipeline_url','parent_company','relationship_note','evidence_urls','verification_date'):
        if r.get(field): c[field]=r[field]
    c.setdefault('configured_names',[]).append(r['company'])

# Link named developers/partners exactly, retaining shared attribution.
for row in base['AD Pipeline']['rows']:
    r=dict(zip(base['AD Pipeline']['headers'],row))
    if r.get('Organization category')!='Company / partner': continue
    names=[x.strip() for x in str(r['Developer / company']).split(' / ') if x.strip()]
    for name in names:
        c=entry(name); c.setdefault('programs',[]).append(dict(program_id=r['Program ID'],asset=r['Candidate / asset'],stage=r['Latest documented stage'],status=r['Program status'],evidence_date=r['Stage/status source date'],source=r['Stage evidence URL'],attribution='shared developer/partner label' if len(names)>1 else 'single named developer',target=r['Primary target / pathway']))
# Optional independently reviewed classification records; evidence and date mandatory.
review=load(ROOT/'config/company_classification_reviews.json',{})
CATEGORIES={'Active clinical-stage AD developer','Active preclinical AD developer','Commercial-stage AD developer','Historical / discontinued AD developer','Acquired biotechnology company','Licensing / development partner','Diagnostic developer','Contract research organization','Academic / nonprofit organization','Unverified discovery lead','Curated developer / partner — status unverified','Industry trial sponsor — developer unverified','Registry collaborator — role unverified'}
# Query all pages, including completed/terminated trials for historical coverage.
# Industry class supplied by registry; no heuristic guessing from organization names.
params={'query.cond':'Alzheimer Disease','pageSize':100,'format':'json','fields':'NCTId,BriefTitle,StudyType,OverallStatus,Phase,LeadSponsorName,LeadSponsorClass,CollaboratorName,CollaboratorClass,InterventionName,InterventionType,LastUpdatePostDate'}
seen=set(); pages=0
while True:
    url='https://clinicaltrials.gov/api/v2/studies?'+urllib.parse.urlencode(params)
    fixture=os.getenv('AD_REGISTRY_FIXTURE')
    for attempt in range(4):
        try:
            if fixture:
                result=json.loads(Path(fixture).read_text()); break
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
    if not token or fixture: break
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
    programs=c.get('programs',[]); sole=[p for p in programs if p['attribution']=='single named developer' and p.get('source')]
    c['programs']=programs
    c['registry_roles']=sorted({t['role'] for t in c['registry_trials']})
    c['lead_sponsor_trial_count']=len({t['nct_id'] for t in c['registry_trials'] if t['role']=='Lead sponsor'})
    c['collaborator_trial_count']=len({t['nct_id'] for t in c['registry_trials'] if t['role']=='Collaborator'})
    c['classification']='Unverified discovery lead'; c['classification_basis']='Configuration or discovery only'; c['classification_status']='Unverified'
    if c['registry_roles']:
        c['classification']='Industry trial sponsor — developer unverified' if c['lead_sponsor_trial_count'] else 'Registry collaborator — role unverified'; c['classification_basis']='Registry industry role; ownership not established'
    if programs or c['curated_names']:
        c['classification']='Curated developer / partner — status unverified'; c['classification_basis']='Curated asset attribution; current status requires review'
    # A dated curated record supports a provisional category, never independent verification.
    active=[p for p in sole if p['status'] in ('In development','Recruiting / screening','Preclinical (2026 confirmed)')]
    if any(p['status']=='Approved (AD)' for p in sole): c['classification']='Commercial-stage AD developer'; c['classification_basis']='Curated approved AD asset attribution'; c['classification_status']='Curated — revalidation required'
    elif any(p['status'] in ('In development','Recruiting / screening') and 'Phase' in str(p['stage']) for p in active): c['classification']='Active clinical-stage AD developer'; c['classification_basis']='Curated active clinical asset attribution'; c['classification_status']='Curated — revalidation required'
    elif any(p['status']=='Preclinical (2026 confirmed)' for p in active): c['classification']='Active preclinical AD developer'; c['classification_basis']='Curated confirmed preclinical asset attribution'; c['classification_status']='Curated — revalidation required'
    elif programs and len(sole)==len(programs) and all(p['status']=='Discontinued' for p in sole): c['classification']='Historical / discontinued AD developer'; c['classification_basis']='All singly attributed tracked assets discontinued; other assets may exist'; c['classification_status']='Curated — revalidation required'
    if c.get('parent_company') and c.get('evidence_urls'): c['classification']='Acquired biotechnology company'; c['classification_basis']='Configured parent and transaction evidence'; c['classification_status']='Curated — revalidation required'
    rv=review.get(c['company'],{})
    if rv.get('classification') in CATEGORIES and rv.get('source') and rv.get('review_date') and rv.get('reviewer'):
        c['classification']=rv['classification']; c['classification_basis']=rv.get('rationale','Explicit reviewed classification'); c['classification_status']='Source researched — human confirmation pending' if rv['reviewer'].startswith('Assistant') else 'Human reviewed'; c['classification_review']=rv
        for field in ('country','parent_company','listing_status','ticker'):
            if rv.get(field): c[field]=rv[field]
    c['pipeline_url']=c.get('pipeline_url'); c['country']=c.get('country'); c['parent_company']=c.get('parent_company')
    c['classification_evidence']=[{'source':p['source'],'date':p['evidence_date'],'asset':p['asset']} for p in programs if p.get('source')]
    c['classification_evidence']+= [{'source':x} for x in c.get('evidence_urls',[])]
    if c.get('classification_review'): c['classification_evidence'].append({'source':rv['source'],'date':rv['review_date']})
rows=sorted(companies.values(),key=lambda c:c['company'].casefold())
from collections import Counter
obj=dict(classification_counts=dict(Counter(c['classification'] for c in rows)),classification_status_counts=dict(Counter(c['classification_status'] for c in rows)),last_updated=NOW,total_records=len(rows),registry_pages=pages,qualifying_trials=len(seen),records=rows,limitations='Registry industry organizations include historical sponsors and collaborators, not necessarily current AD drug developers. Preclinical-only discovery requires external curation. Aliases are limited; duplicates may remain.')
p=DATA/'company_universe.json'; tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)); tmp.replace(p)
print(f'{len(rows)} company/organization records; {len(seen)} qualifying trials across {pages} pages')
