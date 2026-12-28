"""Read-only evidence assessment. Update generated public outputs only."""
import json,sys,re,os,urllib.request,urllib.parse,datetime as dt,subprocess,collections,hashlib
from pathlib import Path
sys.path.insert(0,str(Path('lab').resolve()))
import registry_gate as gate
from identity_rules import token
site=Path('site')
out=site/'lab'
data=site/'data'
def read(path):return json.loads(path.read_text())
def write(path,x):path.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':')))
def get(key):return read(data/(key+'.json'))
def check(ok,msg):
    if not ok:raise ValueError(msg)
d=read(out/'model.json')
m=get('master')
registry=get('clinical_trials')
rows=d['rows']
day=dt.date.fromisoformat(d['updated'][:10])
trials={x['nct_id']:x for x in registry['trials']}
def key(v):return re.sub('[^a-z0-9]','',str(v).lower())
def valid(u):return isinstance(u,str) and u.startswith('https://')
def unique(xs):return list(dict.fromkeys(xs))
def index(records,k):return {x[k]:x for x in records}
def group(records,k):
    out=collections.defaultdict(list)
    for x in records:out[x.get(k)].append(x)
    return out
def records(name):return get(name)['records'] if (data/(name+'.json')).exists() else []
by=index(rows,'id')
assets=group(rows,'asset')
assess=index(records('scientific_assessments'),'program')
results=group(records('standardized_clinical_results'),'nct_id')
external={'available':False,'rows':{}}
offline=os.getenv('LAB_OFFLINE')=='1'
try:
    if offline or not gate.FEED:raise ValueError('Offline or not configured')
    external=gate.report(m,get('review_desk'),registry,gate.download(),dt.datetime.now(dt.timezone.utc).date())
except Exception as exc:
    external['reason']='Offline build; external verification not attempted' if offline else 'Optional external gated feed not configured; local registry review remains active' if not gate.FEED else ('External gated registry feed unavailable (HTTP %s); no automatic promotion' % exc.code if getattr(exc,'code',None) else 'External feed unavailable or rejected; no automatic promotion')
    print(('::notice::' if offline or not gate.FEED else '::warning::')+external['reason'])
write(data/'bridge_status.json',{k:v for k,v in external.items() if k!='rows'})
# Never infer efficacy or failure from a registry state or from a title.
patterns=[r'genetic|GWAS|variant|genome',r'postmortem|autopsy|neuropatholog',r'mouse|mice|rat model|preclinical',r'brain exposure|blood.brain|cerebrospinal|pharmacokinet',r'target engagement|receptor occupancy',r'biomarker|plasma|PET imaging|CSF',r'clinical efficacy|cognitive|CDR.SB|ADAS.Cog|iADRS',r'safety|adverse event|tolerab',r'inclusion criteria|enrichment|eligib',r'early.stage|prodromal|presymptomatic',r'strategic|sponsor decision|financing']
def lead(title,url,kind):
    if title and valid(url):return dict(title=title,source=url,kind=kind)
def audit(r):
    observed=[]
    for n in r['ids']:
        t=trials.get(n,{})
        target=key(r['asset'])
        direct=len(target)>=4 and any(key(i)==target for i in (t.get('interventions') or []))
        phases=t.get('phase') or []
        state='No local registry row'
        if t:
            state='Check intervention or alias'
            if direct:
                state='Intervention name matches'
                if len(phases)==1 and key(r['stage']) in ('phase1','phase2','phase3') and key(phases[0])!=key(r['stage']):
                    state='Check phase difference'
        observed.append(dict(id=n,state=state,status=t.get('status'),posted=t.get('last_update')))
    return observed
for r in rows:
    obs=audit(r)
    local=assess.get(r['id'],{})
    r['screen']={'local':obs,'external':external['rows'].get(r['id']),'registryReason':local.get('stopped_reason')}
    leads=[lead(v.get('title'),v.get('source'),kind) for kind,items in [('Publication title',r['publications']),('Sponsor mention',r['asset_mentions'])] for v in items]
    r['statistics']=[]
    for n in r['ids']:
        t=d['trials'][n]
        url='https://clinicaltrials.gov/study/'+n
        for s in [t['title'],t['reason'],*(t['endpoints'] or [])]:leads.append(lead(s,url,'Linked protocol'))
        for x in results[n]:
            leads.append(lead(x['reported_title'],url,'Registry results'))
            r['statistics'].append(dict(n=n,endpoint=x['endpoint'],time=x['time_frame'],analyses=[{k:v.get(k) for k in ['groupIds','paramType','paramValue','ciLowerLimit','ciUpperLimit','pValue']} for v in x.get('analyses') or []]))
    leads=[v for v in leads if v]
    r['signals']={a:[x for x in leads if re.search(pattern,x['title'],re.I)][:6] for a,pattern in zip(d['axes'],patterns)}
    # Opposing claims require the same curated question, not merely the same topic.
    opinions=[x for x in d['reviews'] if x['id']==r['id']]
    r['conflicts']=[]
    for a in d['axes']:
        sets=group([x for x in opinions if x['axis']==a],'question')
        for q,v in sets.items():
            if {'Supports','Challenges'}<={x['stance'] for x in v}:
                r['conflicts'].append(a+' · '+(q or 'Opposing assessments, check whether endpoints and populations match'))
    if any(x['state']=='Check phase difference' for x in obs):r['conflicts'].append('Registry phase differs from recorded program stage. Check trial timing and identity.')
    if re.search(r'ongoing|recruiting',str(r['status']),re.I) and any(x['status'] in ['TERMINATED','WITHDRAWN'] for x in obs):
        r['conflicts'].append('Stopped protocol and ongoing label coexist. Other studies may be active.')
    r['counter']=[x for x in leads if re.search(r'no (?:significant|benefit|effect)|did not meet|futil|retract|failed|lack of efficacy|not superior',x['title'],re.I)]
    r['gaps']=[k for k in d['axes'][:8] if not r['signals'][k] and not any(x['axis']==k for x in opinions)]
    r['mapping']='Mapped' if r['paths'] else ('Undisclosed mechanism' if r['target']=='Undisclosed' else 'Mechanism under investigation')
# FITE reconciliation is a triage queue, separate from reviewed comparisons.
for pair in d['pairs']:
    left,right=(assets[pair[k]] for k in ('asset','alternative'))
    reasons=[]
    if len(left)!=1 or len(right)!=1:reasons.append('Resolve identity')
    elif left==right:reasons.append('Same program')
    else:
        x,y=left[0],right[0]
        if not set(x['paths'])&set(y['paths']):reasons.append('No common mapped mechanism')
        if not any(d['trials'][n]['status'] in ('TERMINATED','WITHDRAWN','SUSPENDED') for n in x['ids']):reasons.append('Check stop evidence')
        if not y['ids']:reasons.append('Comparator registry gap')
        if set(x['ids'])&set(y['ids']):reasons.append('Shared protocol')
        if x['screen']['registryReason']:pair['stopText']=x['screen']['registryReason']
        pair['design']=[x['moa'],y['moa']]
        pair['linked']=[x['ids'],y['ids']]
    if not valid(pair.get('source')):reasons.append('Source missing')
    pair['checks']=reasons or ['Eligible for scientific review']
write(out/'comparison-queue.json',d['pairs'])
# Financial facts remain dated, units and periods are never silently converted.
d['facts']={}
d['assumptions']={}
limits={'eligible':10**10,'penetration':100,'net_price':10**8,'capacity':10**10,'retained':100,'displaced':100}
for x in read(Path('lab/assumptions.json')):
    check(x['id'] in by and x['company']==by[x['id']]['company'],'Check company and program')
    check(x['id'] not in d['assumptions'] and valid(x['source']) and x['market'].strip() and dt.date.fromisoformat(x['asof'])<=day,'Check dated market source')
    check(x['values'] and all(k in limits and type(v)==int and 0<=v<=limits[k] for k,v in x['values'].items()),'Check market values')
    d['assumptions'][x['id']]=x
for x in records('company_financials'):
    facts=x.get('reported_facts') or {}
    selected={}
    for k in ['Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','CashAndCashEquivalentsAtCarryingValue','NetCashProvidedByUsedInOperatingActivities']:
        v=facts.get(k)
        if v and v.get('unit')=='USD' and isinstance(v.get('val'),(int,float)) and valid(v.get('filing_url')):selected[k]=v
    if selected:d['facts'][x['company']]=selected
# Supplement existing company collection with dated, attributable records.
d['fallback']={}
news=group(m['news'],'company')
sources=index(records('source_directory'),'company')
companies=group(rows,'company')
gaps=sorted({x['company'] for x in d['gaps']})
rotation=day.toordinal()*8%max(1,len(gaps))
batch=set((gaps[rotation:]+gaps[:rotation])[:8])
cache=Path('data/lab-literature.json')
saved=read(cache) if cache.exists() else {}
for name in gaps:
    links=[]
    for r in companies[name]:
        for n in r['ids']:
            t=trials.get(n,{})
            if t:links.append(dict(title=t['title'],date=t.get('last_update'),source='https://clinicaltrials.gov/study/'+n,kind='Linked trial'))
    for v in d['facts'].get(name,{}).values():links.append(dict(title=name+' filing',source=v['filing_url'],date=v.get('filed'),kind='SEC'))
    for x in news[name]:
        if valid(x.get('source')):links.append(dict(title=x['title'],source=x['source'],date=x['date'],kind='News lead'))
    status='Scheduled rotation'
    if name in batch and not offline and len(name)>=4:
        try:
            query='AFF:"'+re.sub(r'[^\w .-]',' ',name)+'" AND TITLE_ABS:Alzheimer*'
            url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode(dict(query=query,format='json',pageSize=3))
            with urllib.request.urlopen(url,timeout=5) as resp:docs=json.loads(resp.read(500000))['resultList']['result']
            articles=[dict(title=x['title'],date=x.get('firstPublicationDate'),kind='Affiliation lead',source='https://pubmed.ncbi.nlm.nih.gov/'+x['pmid']+'/') for x in docs if str(x.get('pmid','')).isdigit()]
            saved[name]={'checked':day.isoformat(),'records':articles}
            status='Checked'
        except Exception:status='Lookup unavailable'
    other=saved.get(name,{})
    links.extend(other.get('records',[]))
    directory=sources.get(name,{})
    d['fallback'][name]=dict(status=status,checked=other.get('checked'),links=sorted(index(links,'source').values(),key=lambda v:v.get('date') or '',reverse=True)[:10],directory=unique([directory[k] for k in ['source_page','pipeline_url','rss'] if valid(directory.get(k))]))
if saved:write(cache,saved)
# Existing subscription Worker selects topics and sends the title and URL.
# Preserve dates, URLs, opt-ins and original titles in the source database.
feed=get('briefing')
tags={'Registry update':'Check protocol changes before inferring efficacy','Filing':'Check the reporting period and issuer','Deal':'Check rights and milestone terms','FITE review':'Compare residual risks','Publication':'Check endpoints and population','Company news':'Confirm sponsor guidance'}
enriched=0
for x in feed['records']:
    if x.get('kind') not in tags or ' · Lab guide — ' in x['title']:continue
    if not (day-dt.timedelta(days=8)).isoformat()<=x['date']<=day.isoformat():continue
    match=[r for r in rows if any(n in x['title'] for n in r['ids']) or (len(r['asset'])>=5 and re.search(r'(?<!\w)'+re.escape(r['asset'])+r'(?!\w)',x['title'],re.I))]
    if len(match)==1:
        r=match[0]
        x['title']+=' · Lab guide — '+tags[x['kind']]+' · https://neurodrugatlas.com/lab/?id='+r['id']+'&view=9'
        enriched+=1
write(data/'briefing.json',feed)
d['health']=dict(programs=len(rows),unmapped=sum(not r['paths'] for r in rows),pairs=len(d['pairs']),sources=sum(bool(v['links']) for v in d['fallback'].values()),signals=sum(any(r['signals'].values()) for r in rows),enriched=enriched,external=external['available'],financial=len(d['facts']))
write(out/'model.json',d)
write(out/'quality.json',d['health'])
print('Scientific validation',d['health'])
# Fail the Actions build before the existing data commit, manifest and deployment.
from html.parser import HTMLParser
class Routes(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dest=[]
    def handle_starttag(self,name,attrs):
        if name=='option' and dict(attrs).get('value','').startswith('mailto:'):
            self.dest.append(dict(attrs)['value'].split('?')[0])
page=Routes()
page.feed((site/'contact.html').read_text())
check(page.dest==['mailto:'+x+'@neurodrugatlas.com' for x in ['contact','corrections','feedback','research']],'Contact routing mismatch')
check(len(by)==len(m['science']) and set(by)=={x['id'] for x in m['science']},'Program parity')
check(len(d['pairs'])==len(m['pairs']) and all(x['checks'] for x in d['pairs']),'Comparison lost')
check(len(d['events'])==10 and all(set(x['paths'])<=set(d['events']) for x in rows),'Mechanism keys')
check(all(x['signals'].keys()==set(d['axes'][:11]) for x in rows),'Evidence category lost')
check(d['reviews']==read(Path('lab/reviews.json')),'Editorial data drift')
check(all(x['decision']==y['decision'] for x,y in zip(d['pairs'],m['pairs'])),'Unauthorized comparison promotion')
check((site/'index.html').read_text().count('/lab/entry.js')==1,'Lab entry missing or duplicated')
check((site/'member.js').exists() and (out/'history.json').exists(),'Account or archive missing')
check(all(x['paths'] or x['mapping']!='Mapped' for x in rows),'Unclassified program mapped')
for j in ['app.js','entry.js']:subprocess.run(['node','--check',str(out/j)],check=True)
subprocess.run(['node','lab/smoke.cjs'],check=True)
print('Research Lab publication checks passed')
