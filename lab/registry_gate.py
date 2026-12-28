"""Read only the gated registry projection. No changes to curated evidence."""
from identity_rules import match, names, indication, token, base, clean
import json, re, datetime as dt, urllib.request, collections, os
from pathlib import Path

FEED = os.getenv('ATLAS_GATED_REGISTRY_FEED','').strip()
STATUS = set('NOT_YET_RECRUITING RECRUITING ENROLLING_BY_INVITATION ACTIVE_NOT_RECRUITING SUSPENDED TERMINATED COMPLETED WITHDRAWN UNKNOWN'.split())
ROOT = 'https://clinicaltrials.gov/study/'
def require(ok, why):
    if not ok:
        raise ValueError(why)

def unique(pairs):
    obj = dict(pairs)
    require(len(obj)==len(pairs),'duplicate JSON key')
    return obj

def download():
    require(bool(re.fullmatch(r'https://raw\.githubusercontent\.com/hg2556/atlas-registry-feed/(?:main|[a-f0-9]{40})/trials\.json',FEED)), 'External feed not configured or not allowlisted')
    with urllib.request.urlopen(FEED,timeout=12) as response:
        require(response.geturl()==FEED,'unexpected location')
        raw=response.read(2000001)
    require(len(raw)<=2000000,'size limit')
    return json.loads(raw,object_pairs_hook=unique)

def date(v):
    d=dt.date.fromisoformat(v)
    require(str(d)==v,'invalid date')
    return d

def validate(feed,desk,today):
    require(set(feed)=={'receipt','scope','checked','records'} and feed['scope']=='Registry observations only. No program inference.','scope')
    checked=date(feed['checked'])
    require(0<=(today-checked).days<=1,'expired or future feed')
    receipt=feed['receipt']
    require(set(receipt)=={'version','days','benchmark','snapshot','issued'},'receipt')
    require(receipt['version']=='registry-2' and type(receipt['days']) is int and 7<=receipt['days']<=30 and type(receipt['benchmark']) is int and 50<=receipt['benchmark']<=len(feed['records']),'gate minimums')
    issued=dt.datetime.fromisoformat(receipt['issued'])
    snapshot=dt.datetime.fromisoformat(receipt['snapshot'])
    require(issued.utcoffset()==dt.timedelta(0) and issued.date()==checked and 0<=(issued-snapshot).total_seconds()<172800,'receipt timing')
    result={}
    expected=set(re.findall(r'\bNCT[0-9]{8}\b',json.dumps(desk['rows'])))
    require(expected and isinstance(feed['records'],list),'empty inventory')
    for row in feed['records']:
        require(set(row)=={'id','posted','source','status','drugs','sponsor'},'field allowlist')
        def text(v):
            return isinstance(v,str) and len(v)<=1000
        require(text(row['sponsor']) and type(row['drugs']) is list and len(row['drugs'])<=100,'identity shape')
        for drug in row['drugs']:
            require(set(drug)=={'name','aliases'} and text(drug['name']) and type(drug['aliases']) is list and len(drug['aliases'])<=200 and all(map(text,drug['aliases'])),'alias shape')
        k=row['id']
        require(k in expected and k not in result and row['source']==ROOT+k,'trial identity')
        require(row['status'] in STATUS and date(row['posted'])<=checked,'invalid fact')
        result[k]=row
    require(set(result)==expected,'inventory changed or incomplete')
    return result

def norm(s):
    return re.sub('[^a-z0-9]','',str(s).lower())

def classify(p, facts, local, today, ambiguous):
    links=p.get('studyLinks',[])
    if len(links)!=1 or not re.fullmatch(ROOT.replace('.','\\.')+r'NCT[0-9]{8}',links[0]):
        return 'pending','Needs a single linked trial',None
    k=links[0].split('/')[-1]
    if k not in facts or k not in local:
        return 'pending','Missing registry record',None
    f,t=facts[k],local[k]
    if t.get('status')!=f['status'] or t.get('last_update')!=f['posted']:
        return 'conflict','Registry snapshots disagree',k
    ok,method=match(p,f,t,ambiguous)
    if not ok:
        return 'pending',method,k
    if not any(indication(c) for c in t.get('conditions',[])):
        return 'pending','Indication needs reconciliation',k
    if p['stage'] not in ('Phase 1','Phase 2','Phase 3') or len(t.get('phase',[]))!=1:
        return 'pending','Phase needs reconciliation',k
    if norm(p['stage'])!=norm(t['phase'][0]):
        return 'conflict','Linked phase differs from program stage',k
    if (today-date(f['posted'])).days>365 or f['status']=='UNKNOWN':
        return 'pending','Registry evidence due for refresh',k
    return 'matched','Trial fields matched · '+method,k

def report(m,desk,registry,feed,today):
    require(desk['updated']==m['updated'],'mixed snapshots')
    require(0<=(today-date(m['updated'][:10])).days<=1,'old build')
    require(0<=(today-date(registry['last_updated'][:10])).days<=1,'old registry')
    facts=validate(feed,desk,today)
    local={t['nct_id']:t for t in registry['trials']}
    require(len(local)==len(registry['trials']) and local,'bad registry inventory')
    marks=m['evidenceMarks']
    require(set(marks)=={p['id'] for p in m['science']} and len(marks)==len(m['science']),'missing marks')
    owners=collections.defaultdict(set)
    for p in m['science']:
        for name in names(p['asset']):
            owners[name].add(p['id'])
    ambiguous={k for k,v in owners.items() if len(v)>1}
    for f in facts.values():
        for arm in f['drugs']:
            candidates={base(arm['name'])}|{token(a) for a in arm['aliases']}
            if len(set().union(*(owners.get(a,set()) for a in candidates)))>1:
                ambiguous.update(candidates)
    rows={}
    for p in m['science']:
        tag,reason,k=classify(p,facts,local,today,ambiguous)
        item=dict(tag=tag,reason=reason)
        if k:
            item.update(trial=k,posted=facts[k]['posted'],status=facts[k]['status'])
        if tag=='matched':
            item['leadSponsor']=facts[k]['sponsor']
            item['intervention']=next(a['name'] for a in facts[k]['drugs'] if clean(a['name']) not in ('placebo','matching placebo','placebo comparator'))
        rows[p['id']]=item
    counts=collections.Counter(r['tag'] for r in rows.values())
    baseline=[p for p in m['science'] if p['baseline']]
    return dict(rules="registry-2",available=True,checked=feed['checked'],counts=dict(counts),rows=rows,
                baseline=len(baseline),baselineMatches=sum(rows[p['id']]['tag']=='matched' for p in baseline),
                expert=sum(x['label']=='Verified' for x in marks.values()))

