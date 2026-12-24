"""Public structured data only. Do not persist article bodies."""
import re,json,urllib.request,urllib.parse,time,datetime as dt,os,threading,xml.etree.ElementTree as ET
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
EPMC='https://www.ebi.ac.uk/europepmc/webservices/rest/'
PMC='https://www.ncbi.nlm.nih.gov/research/bionlp/RESTful/pmcoa.cgi/BioC_json/'
CT='https://clinicaltrials.gov/api/v2/studies/'
guard=threading.Lock()
last={}
def fetch(url,timeout=12):
    host=urllib.parse.urlsplit(url).hostname
    with guard:
        time.sleep(max(0,last.get(host,0)+(1.2 if 'ncbi' in host else .45)-time.monotonic()))
        last[host]=time.monotonic()
    req=urllib.request.Request(url,headers={'User-Agent':'NeuroDrugAtlas/1.0 (contact@neurodrugatlas.com)'})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        data=r.read(12000001)
        if len(data)>12000000:raise ValueError('oversize')
        return data
class AbstractOnly(Exception):pass
def extract(raw,bioc):
    if bioc:
        obj=json.loads(raw)
        docs=obj if isinstance(obj,list) else [obj]
        return [p.get('text','') for c in docs for doc in c.get('documents',[c]) for p in doc.get('passages',[]) if (p.get('infons',{}).get('section_type') or '').upper() not in ('REF','REFERENCES','TITLE','ABSTRACT','FRONT','SUPPL') and p.get('infons',{}).get('type')=='paragraph']
    root=ET.fromstring(raw)
    for node in root.iter():node.tag=node.tag.split('}')[-1]
    if root.get('article-type') in ('abstract','meeting-report','abstracts') and root.find('.//body') is None:raise AbstractOnly()
    return [' '.join(p.itertext()) for p in root.findall('.//body//p')]
def full(pmc,names,match):
    errors=[]
    for i,url in enumerate([EPMC+pmc+'/fullTextXML',PMC+pmc+'/unicode','https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?'+urllib.parse.urlencode({'db':'pmc','id':pmc[3:],'retmode':'xml','tool':'NeuroDrugAtlas','email':'contact@neurodrugatlas.com'})]):
        try:
            if i==2:time.sleep(1)
            paras=extract(fetch(url,22 if i==2 else 16),i==1)
            if not paras:raise ValueError('empty')
            text=' '.join(x for x in paras if any(match(n,x) for n in names))
            if not text:
                errors.append('No matching passage');continue
            return text,('BioC' if i==1 else 'NCBI PMC XML' if i==2 else 'Europe PMC') if text else 'No matching passage',errors
        except AbstractOnly:return '','Abstract only',errors
        except Exception as ex:
            msg=str(ex)
            errors.append(msg if msg in ['empty','oversize'] else str(getattr(ex,'code',type(ex).__name__)))
            if getattr(ex,'code',None)==429:time.sleep(3)
    return '','Unavailable',errors
def contextual(text,names,match):
    out=[]
    for s in re.split(r'(?<=[.!?])\s+|[;\n]',re.sub('<[^>]*>',' ',text)):
        if not any(match(n,s) for n in names):continue
        for topic,pat in [('Target engagement',r'target engagement|receptor occupancy'),('Biomarker',r'biomarker|tau PET|amyloid PET|CSF|p-tau'),('Clinical outcome',r'CDR.SB|ADAS.Cog|iADRS|cognitive decline|primary endpoint'),('Safety',r'adverse events?|safety|tolerability|ARIA')]:
            if not re.search(pat,s,re.I):continue
            if re.search(r'\b(mouse|mice|rat|rats|in vitro|murine)\b',s,re.I):tag='Preclinical context'
            elif re.search(r'\b(will|planned|hypothesi[sz]e|might|could|may)\b',s,re.I):tag='Planned or hypothetical'
            elif re.search(r'\b(no significant|not significant|did not|failed to|lack of|was not|without significant)\b',s,re.I):tag='Negation present'
            elif re.search(r'\b(reduced|increased|improved|decreased|slowed|demonstrated)\b',s,re.I):tag='Change language'
            else:tag='Mention only'
            out.append(topic+' · '+tag)
    return sorted(set(out))
def domain(t):
    flags=[]
    for name,pattern in [('Imaging',r'\bPET\b|SUVR|positron emission'),('Clinical scale',r'CDR|iADRS|ADAS|cognitive|dementia rat'),('Safety',r'safety|tolerability|adverse event'),('Exposure',r'pharmacokinetic|Cmax|AUC'),('Fluid biomarker',r'plasma|\bCSF\b|cerebrospinal')]:
        if any(re.search(pattern,s,re.I) for s in t['endpoints']):flags.append(name)
    return flags
def target(s):
    s=re.sub(r'[^a-z0-9]+',' ',str(s).lower().replace('β',' beta ')).strip()
    return {'a beta':'amyloid beta','abeta':'amyloid beta','mapt':'tau','tau mapt':'tau','amyloid beta peptide':'amyloid beta'}.get(s,s)
def target_check(a,b):
    if not a or not b:return 'Unresolved'
    x,y=target(a),target(b)
    if not x or not y or x in ['unknown','undisclosed','multi target'] or y in ['unknown','undisclosed','multi target']:return 'Unresolved'
    if x==y:return 'Exact' if a==b else 'Normalized synonym'
    if set(x.split())&set(y.split())-{'of','and','beta','receptor','protein','other','a'}:return 'Related terminology only'
    return 'Different or unproven'
def enrich(d,registry,day,offline,terms,match):
    file=Path('data/atlas-secondary.json')
    cache=json.loads(file.read_text()) if file.exists() else {}
    jobs={}
    for r in d['rows']:
        if not r['ids']:
            names=terms(r['asset'])
            if names:jobs[r['id']]=names
        for n in r['ids']:
            if not any(s['n']==n for s in r['statistics']):jobs[n]=None
    def job(k):
        try:
            if jobs[k]:
                query=urllib.parse.urlencode({'query.intr':' OR '.join(jobs[k]),'query.cond':'Alzheimer Disease','pageSize':8},quote_via=urllib.parse.quote)
                found=json.loads(fetch(CT.rstrip('/')+'?'+query))['studies']
                items=[]
                for row in found:
                    p=row['protocolSection'];z=p['identificationModule'];n=z['nctId']
                    if not re.fullmatch('NCT[0-9]{8}',n):continue
                    arms=p.get('armsInterventionsModule',{}).get('interventions',[])
                    if any(match(a,b) for a in jobs[k] for arm in arms for b in [arm['name']]+arm.get('otherNames',[])):
                        items.append(dict(n=n,title=z.get('briefTitle','Study'),source=CT+n))
            else:
                obj=json.loads(fetch(CT+k))
                if obj['protocolSection']['identificationModule']['nctId']!=k:raise ValueError()
                mod=obj.get('resultsSection',{}).get('outcomeMeasuresModule',{})
                items=[]
                for x in mod.get('outcomeMeasures',[]):
                    if x.get('type')!='PRIMARY':continue
                    groups={g['id']:g['title'] for g in x.get('groups',[])}
                    fields=['groupIds','paramType','paramValue','ciLowerLimit','ciUpperLimit','pValue','statisticalMethod']
                    tests=[{f:t.get(f) for f in fields} for t in x.get('analyses',[]) if t.get('pValue') is not None or t.get('paramValue') is not None]
                    for test in tests:test['groupIds']=[groups.get(g,g) for g in test['groupIds'] or []]
                    if tests:items.append(dict(n=k,endpoint=x['title'],time=x.get('timeFrame'),analyses=tests,units=x.get('unitOfMeasure'),provider='ClinicalTrials.gov'))
            return k,items
        except Exception:return k,None
    if not offline:
        ordered=sorted(jobs,key=lambda k:(cache.get(k,{}).get('attempt',''),jobs[k] is None,k))
        with ThreadPoolExecutor(max_workers=3) as pool:
            for k,items in pool.map(job,[k for k in ordered if cache.get(k,{}).get('attempt')!=str(day)][:48]):
                v=cache.setdefault(k,{})
                v.update(attempt=str(day),failed=items is None)
                if items is not None:v.update(day=str(day),items=items,terms=jobs[k])
        file.write_text(json.dumps(cache,ensure_ascii=False))
    for r in d['rows']:
        r['leads']=[]
        for n in r['ids'] or [r['id']]:
            v=cache.get(n,{})
            if n not in jobs or v.get('terms')!=jobs[n] or not v.get('day'):continue
            if (day-dt.date.fromisoformat(v['day'])).days>30:continue
            for x in v['items']:
                r['leads' if jobs[n] else 'statistics'].append(dict(x,checked=v['day']))
        if not r['ids']:
            seen={v['n'] for v in r['leads']}
            for n,t in registry.items():
                if n not in seen and any(match(a,label) for a in terms(r['asset']) for label in (t.get('interventions') or []) if 'placebo' not in label.lower()):
                    r['leads'].append(dict(n=n,title=t['title'],source=CT+n,checked=t.get('last_update')))
    return dict(attempted=sum(v.get('attempt')==str(day) for v in cache.values()),failed=sum(v.get('attempt')==str(day) and v.get('failed',False) for v in cache.values()),leads=sum(len(r['leads']) for r in d['rows']))
