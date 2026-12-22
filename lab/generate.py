import json,os,datetime as dt,re,hashlib,collections,subprocess,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path('lab').resolve()))
from sources import collect,terms,matches
from research import domain,target_check,enrich
from digest import append
dest=Path('site/lab')
def load(p):return json.loads(Path(p).read_text())
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')))
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]
def require(c,msg):
    if not c:raise ValueError(msg)
def url(n):return 'https://clinicaltrials.gov/study/'+n
def reason(s):
    s=s or ''
    for tag,rx in [('Efficacy criterion reported unmet','did not achieve statistical significance|did not demonstrate effica|lack of efficacy|failed to meet|futility criteria'),('Sponsor or design decision','business|sponsor decision|strategic|strategy|resource allocation|improve study design|sponsor transition'),('Recruitment constraint','insufficient enrollment|slow recruitment|poor recruitment'),('Safety concern reported','terminated due to safety|stopped for safety')]:
        if re.search(rx,s,re.I):return tag
    return 'Reason requires review'
d=load(dest/'model.json')
rows=d['rows']
stamp=d['updated']
day=dt.date.fromisoformat(stamp[:10])
hist=Path('data/atlas-science-history.json')
ledger=load(hist) if hist.exists() else {'runs':[],'state':{}}
prior=ledger['state']
require(not ledger['runs'] or ledger['runs'][-1]['stamp']<=stamp,'Refuse out-of-order snapshot')
db,failed=collect(rows,day,os.getenv('LAB_OFFLINE')=='1')
registry={t['nct_id']:t for t in load('site/data/clinical_trials.json')['trials']}
secondary=enrich(d,registry,day,os.getenv('LAB_OFFLINE')=='1',terms,matches)
detail=load('site/data/evidence_center.json')['studies']
by={x['id']:x for x in rows}
names=collections.defaultdict(list)
for x in rows:names[x['asset']].append(x)
stops={'TERMINATED','WITHDRAWN','SUSPENDED'}
active={'RECRUITING','ENROLLING_BY_INVITATION','ACTIVE_NOT_RECRUITING','NOT_YET_RECRUITING'}
cards={};oldTrials=[];linked=set()
def exact(r,n):
    labels=registry.get(n,{}).get('interventions') or []
    return any(matches(a,b) for a in terms(r['asset']) for b in labels if 'placebo' not in b.lower())
for r in rows:
    i=r['id'];c=db.get(i,{})
    trials=[]
    for n in r['ids']:
        linked.add(n)
        t=d['trials'][n]
        why=t.get('reason') or ''
        trials.append(dict(id=n,status=t['status'],reason=why,category=reason(why) if t['status'] in stops else '',date=t['last_update'],start=t['actual_start'],source=url(n),direct=exact(r,n),endpoints=t['endpoints'] or []))
    papers=list(c.get('papers',{}).values())
    for x in r['publications']:
        if str(x.get('source')).startswith('https://') and not any(p['source']==x['source'] for p in papers):papers.append(dict(title=x['title'],date=x.get('date'),source=x['source'],tags=[],mode='Existing link'))
    signal=sorted({t for p in papers for t in p['tags']})
    flags=list(r['conflicts'])
    if 'Correction notice' in signal:flags.append('Check correction or retraction before relying on this literature.')
    if 'Negative language' in signal and 'Target engagement' in signal:flags.append('Inspect negative language alongside engagement reports. Check whether studies and endpoints match.')
    stop=[t for t in trials if t['category']]
    if stop and any(t['status'] in active for t in trials):flags.append('Stopped and active studies coexist. Do not infer program failure.')
    status='; '.join(t['id']+' '+t['category'] for t in stop) or ('Registry results linked' if r['statistics'] else 'Linked protocols only' if trials else 'No linked protocol')
    if flags:status+=' · check discrepancies'
    if r['statistics']:
        tested=0;crossed=0
        for stat in r['statistics']:
            for test in stat['analyses']:
                metric=str(test.get('paramType')).lower()
                null=1 if 'ratio' in metric else 0 if 'difference' in metric else None
                if null is None:continue
                try:lo,hi=float(test['ciLowerLimit']),float(test['ciUpperLimit'])
                except (ValueError,TypeError,KeyError):continue
                if not lo<=hi:continue
                tested+=1;crossed+=lo<=null<=hi
        if tested:status+=f' · {crossed} of {tested} reported intervals include the null. Check endpoint hierarchy and arm order.'
    if stop and all(t['category']=='Sponsor or design decision' for t in stop):
        status+=' · These stop reasons alone do not establish lack of efficacy.'
    if 'Target engagement' in signal and 'Clinical outcome' not in signal:
        status+=' · Engagement language found without matched clinical-outcome language. Clinical benefit remains unresolved.'
    cards[i]=dict(id=i,leads=r.get("leads",[]),asset=r['asset'],status=status,observations=trials,papers=papers,checked=c.get('day'),signals=signal,flags=flags,
        assessments=[v for v in d['reviews'] if v['id']==i],statistics=r['statistics'],paths=r['paths'],moa=r['moa'],target=r['target'],
        grade='Reported statistics' if r['statistics'] else 'Intervention text matched' if any(t['direct'] for t in trials) else 'Linked evidence only' if trials or papers else 'Insufficient links')
for n,t in registry.items():
    if t['status'] in stops:
        oldTrials.append(dict(id=n,title=t['title'],source=url(n),status=t['status'],linked=n in linked,reason=detail.get(n,{}).get('reason',''),interventions=t.get('interventions',[])))
# A later start is a temporal relationship only. Publish factual design contrasts.
def screen(a,b):
    if not a or not b or a==b:return 'Identity unresolved'
    x,y=by[a],by[b]
    shared=sorted(set(x['paths'])&set(y['paths']))
    if not shared:return 'No common mapped pathway'
    if target_check(x['target'],y['target']) not in ('Exact','Normalized synonym'):return 'Target equivalence not established'
    if any(matches(x['asset'],case['earlier']) and matches(y['asset'],case['alternative']) for case in d['cases']):return 'Already curated'
    if any({x['asset'],y['asset']}=={z['from'],z['to']} for z in d['fite']):return 'Existing supplemental case'
    if set(x['ids'])&set(y['ids']):return 'Shared trial'
    if not x['modality'] or not y['modality']:return 'Modality change not established'
    if any(y['asset']==z['from'] for z in d['fite']):return 'Check conflicting discontinuation evidence'
    if not x['moa'] or not y['moa']:return 'No documented design contrast'
    before=[t for t in cards[a]['observations'] if t['direct'] and t['category'] and t['reason'] and t['start']]
    after=[t for t in cards[b]['observations'] if t['direct'] and t['status'] in active and t['start']]
    if not before:return 'Earlier stop or intervention requires verification'
    if not after:return 'Later active protocol requires verification'
    for l in before:
        for r in after:
            if l['start']>=r['start'] or r['start']>str(day):continue
            if not all(str(z.get('source')).startswith('https://') for z in (x,y)):return 'Missing program source'
            if any(registry[t['id']]['status']!=t['status'] for t in (l,r)):return 'Status mismatch'
            contrast='Modality'
            domains=[domain(l),domain(r)]
            if x['modality']==y['modality']:
                if not all(domains) or domains[0]==domains[1]:continue
                contrast='Endpoint design'
            return dict(id=a+'-'+b,contrast=contrast,domains=domains,left=a,right=b,paths=shared,before=l,after=r,design=[x['moa'],y['moa']],sources=[x['source'],y['source']],targets=[x['target'],y['target']],modalities=[x['modality'],y['modality']])
    return 'No dated, supported endpoint or modality difference'
def resolve(name):return names[name][0]['id'] if len(names[name])==1 else None
allpairs={};queue=[]
def consider(a,b):
    result=screen(a,b)
    if isinstance(result,str):return result
    allpairs[result['id']]=result
    return 'Design contrast supported'
for p in d['pairs']:
    aa,bb=resolve(p['asset']),resolve(p['alternative'])
    ta,tb=[by[z]['target'] if z else None for z in (aa,bb)]
    queue.append(dict(targets=[ta,tb],relationship=target_check(ta,tb),earlier=p['asset'],later=p['alternative'],finding=consider(resolve(p['asset']),resolve(p['alternative']))))
for a in cards:
    if any(t['category'] for t in cards[a]['observations']):
        for b in cards:consider(a,b)
# An independent blinded reference set is supplied separately. Never train on it.
reference=load('lab/reference.json') if Path('lab/reference.json').exists() else []
counts=collections.Counter();seen=set()
for x in reference:
    k=(x['left'],x['right'])
    require(k not in seen and all(i in by for i in k) and x['reviewer'] and x['independent'] is True and type(x['eligible'])==bool and x['source'].startswith('https://') and dt.date.fromisoformat(x['date'])<=day,'Invalid reference')
    seen.add(k);pred=isinstance(screen(*k),dict)
    counts['TP' if pred and x['eligible'] else 'FP' if pred else 'FN' if x['eligible'] else 'TN']+=1
benchmark=dict(n=len(seen),counts=counts,precision=counts['TP']/max(1,counts['TP']+counts['FP']) if counts['TP']+counts['FP'] else None,recall=counts['TP']/max(1,counts['TP']+counts['FN']) if counts['TP']+counts['FN'] else None)
policy=load('lab/publication.json') if Path('lab/publication.json').exists() else {}
require(policy.get('mode','publish') in ['publish','hold'],'Bad publication mode')
if policy.get('mode')=='hold' or counts['FP']:allpairs={}
for k,x in list(allpairs.items()):
    if any((by[x[label]]['screen'].get('external') or {}).get('tag')=='conflict' for label in ('left','right')):allpairs.pop(k)
for k in policy.get('exclude',[]):allpairs.pop(k,None)
state={}
def fact(k,title,value,links,kind):
    state[k]=dict(title=title,value=value,links=list(dict.fromkeys(u for u in links if str(u).startswith('https://'))),kind=kind)
for i,c in cards.items():
    for item in c.get('leads',[]):
        fact(i+'/lead/'+item['n'],c['asset'],'Candidate link, verify identity · '+item['title'],[item['source']],'Protocol')
    links=[t['source'] for t in c['observations']]+[p['source'] for p in c['papers']]+[by[i].get('source')]
    fact(i,c['asset'],c['status']+' · '+', '.join(c['signals']+c['flags']),links,'Interpretation')
    for t in c['observations']:fact(i+'/'+t['id'],c['asset']+' · '+t['id'],str(t['status'])+' '+t['reason']+' '+str(t['endpoints']),[t['source']],'Protocol')
    for p in c['papers']:fact(i+'/'+p['source'],c['asset'],p['title']+' · '+', '.join(p['tags']),[p['source']],'Literature')
    for j,v in enumerate(c['assessments']):fact(i+'/review/'+str(j),c['asset'],v['axis']+' · '+v['stance']+' · '+v['claim'],[v['reference']],'Editorial')
    for v in c['statistics']:fact(i+'/result/'+digest([v['n'],v['endpoint'],v['time']]),c['asset'],v['endpoint']+' '+str(v['time'])+' '+json.dumps(v['analyses'],sort_keys=True),[url(v['n'])],'Results')
for k,x in allpairs.items():
    fact(k,by[x['left']]['asset']+' / '+by[x['right']]['asset'],x['before']['category']+' · '+' vs '.join(x['design'])+(' · '+str(x['domains']) if x['contrast']=='Endpoint design' else ''),[x['before']['source'],x['after']['source']]+x['sources'],'Comparison')
# Candidate pairs without predictions for a separate reviewer.
audit_sample=[]
for x in queue:
    a,b=resolve(x['earlier']),resolve(x['later'])
    if a and b and a!=b and (a,b) not in {(v['left'],v['right']) for v in audit_sample}:
        audit_sample.append(dict(left=a,right=b,programs=[by[a]['asset'],by[b]['asset']],links=[url(n) for n in by[a]['ids']+by[b]['ids']],reviewer='',date='',source='',independent=False,eligible=None))
for x in allpairs.values():
    a,b=x['left'],x['right']
    if not any(v['left']==a and v['right']==b for v in audit_sample):audit_sample.append(dict(left=a,right=b,programs=[by[a]['asset'],by[b]['asset']],links=[url(n) for n in by[a]['ids']+by[b]['ids']],reviewer='',date='',source='',independent=False,eligible=None))
audit_sample.sort(key=lambda v:digest([v['left'],v['right']]))
save(dest/'review-sample.json',audit_sample)
changes=[]
if ledger['runs']:
    for k in sorted(state.keys()|prior.keys()):
        x=prior.get(k);y=state.get(k)
        if x!=y:changes.append(dict(action='Added' if not x else 'Absent in current snapshot' if not y else 'Changed',old=x,new=y))
run=dict(stamp=stamp,baseline=not ledger['runs'],changes=changes,programs=len(cards),published=len(allpairs),papers=sum(len(c['papers']) for c in cards.values()),failed=failed)
if not ledger['runs'] or ledger['runs'][-1]['stamp']!=stamp:
    if ledger['runs'] and ledger['runs'][-1]['stamp'][:10]==str(day):
        previous=ledger['runs'].pop()
        run['baseline']=previous['baseline']
        old_day=ledger.get('daybase',{})
        run['changes']=[] if run['baseline'] else [dict(action='Added' if k not in old_day else 'Absent in current snapshot' if k not in state else 'Changed',old=old_day.get(k),new=state.get(k)) for k in sorted(state.keys()|old_day.keys()) if state.get(k)!=old_day.get(k)]
    else:ledger['daybase']=prior
    ledger['runs'].append(run)
else:require(state==prior,'Same snapshot changed. Rebuild from a fresh dataset.')
week=day.isocalendar()[:2]
if ledger.get('week')!=list(week):
    ledger['weekly']={'stamp':stamp,'cards':len(cards),'screened':len(queue),'published':len(allpairs),'new':len(set(allpairs)-set(ledger.get('weekly',{}).get('ids',[]))) if ledger.get('week') else None,'ids':sorted(allpairs)}
    ledger['week']=list(week)
ledger['state']=state
ledger['runs']=ledger['runs'][-90:]
papers=[p for c in cards.values() for p in c['papers']]
numeric=[]
for n,t in registry.items():
    measures=[]
    for x in (t.get('master_results') or {}).get('measures',[]):
        groups={g.get('id'):g.get('title') for g in x.get('groups') or []}
        tests=[]
        for q in x.get('analyses') or []:
            if q.get('pValue') is None and q.get('paramValue') is None:continue
            tests.append(dict(groups=[groups.get(g,g) for g in q.get('groupIds') or []],type=q.get('paramType'),estimate=q.get('paramValue'),ci=q.get('ciPctValue'),lo=q.get('ciLowerLimit'),hi=q.get('ciUpperLimit'),p=q.get('pValue')))
        if tests:measures.append(dict(title=x['title'],time=x.get('time'),unit=x.get('unit'),tests=tests))
    if measures:numeric.append(dict(n=n,title=t['title'],measures=measures,interventions=t.get('interventions',[])))
report={'numericTrials':len(numeric),'access':dict(collections.Counter(p.get('provider') or p['mode'] for p in papers)),
        'secondary':secondary,'full':sum(p['mode']=='Open text' for p in papers),
        'unresolved':sum(not c['observations'] for c in cards.values()),
        'email':append(ledger,day,cards,allpairs),'relationship':dict(collections.Counter(q['relationship'] for q in queue)),
        'same':sum(x['contrast']=='Endpoint design' for x in allpairs.values()),
        'quantitative':sum(bool(c['statistics']) for c in cards.values()),
        'crossChecks':sum(bool(r['screen']['external']) for r in rows),'registryGate':load('site/data/bridge_status.json').get('available',False)}
require(len(cards)==len(rows) and len(queue)==len(d['pairs']),'Audit incomplete')
require(all(x['source'].startswith('https://') for c in cards.values() for x in c['papers']),'Invalid publication URL')
require(len(set(v['n'] for v in numeric))==len(numeric),'Duplicate statistics')
save(dest/'retrieval.json',report)
save(dest/'daily.json',dict(numeric=numeric,report=report,stamp=stamp,weekly=ledger['weekly'],runs=ledger['runs'],cards=cards,comparisons=list(allpairs.values()),queue=queue,history=oldTrials,benchmark=benchmark,curated=len(d['cases']),held=policy.get('mode')=='hold' or bool(counts['FP'])))
for name in ['today.html','today.js']:shutil.copy('lab/'+name,dest/name)
page=dest/'today.html'
page.write_text(page.read_text().replace('src="today.js"','src="today.js?v='+digest((dest/'today.js').read_text())+'"'))
entry=dest/'entry.js'
entry.write_text(entry.read_text().replace('CURATED_TOTAL',str(len(d['cases']))).replace('COMPUTED_TOTAL',str(len(allpairs))))
for name in ['index.html','fite.html']:
    page=Path('site')/name
    if page.exists():page.write_text(re.sub(r'/lab/entry.js[?]v=[a-z0-9]+','/lab/entry.js?v='+digest((dest/'entry.js').read_text()),page.read_text()))
for name in ['index.html','fite.html']:
    p=dest/name if name=='index.html' else Path('site')/name
    if not p.exists():continue
    s=p.read_text()
    s=re.sub(r'<a style="display:block;padding:12px;background:#d6eee6;color:#12443d" href="/lab/today.html">[^<]*</a>','',s)
    if 'href="/lab/today.html"' not in s:
        s=re.sub(r'(<main\b[^>]*>)',r'\1<a style="display:block;padding:12px;background:#d6eee6;color:#12443d" href="/lab/today.html">Overnight findings · '+str(len(allpairs))+' computational comparisons →</a>',s,count=1)
        p.write_text(s)
require(len(cards)==len(rows) and len(queue)==len(d['pairs']),'Coverage changed')
require(len({(x['before']['id'],x['after']['id'],x['left'],x['right']) for x in allpairs.values()})==len(allpairs),'Duplicates')
require(reason('Sponsor decision. Not based on safety concerns.')=='Sponsor or design decision','Negation regression')
require(all(target_check(*x['targets']) in ('Exact','Normalized synonym') and x['before']['start']<x['after']['start'] and x['before']['id']!=x['after']['id'] for x in allpairs.values()),'Publication eligibility failed')
subprocess.run(['node','--check',str(dest/'today.js')],check=True)
require(all(v['modalities'][0]!=v['modalities'][1] or (all(v['domains']) and v['domains'][0]!=v['domains'][1]) for v in allpairs.values()),'Ambiguous contrast')
require(target_check('Tau','MAPT')=='Normalized synonym' and target_check('Amyloid-beta','Amyloid-beta oligomers')!='Exact','Target normalization')
save(hist,ledger)
final=ledger['runs'][-1]
if os.getenv('GITHUB_STEP_SUMMARY'):
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as summary:
        print('### Research Lab · '+str(day),file=summary)
        print('Baseline established' if final['baseline'] else str(len(final['changes']))+' changes since the previous recorded day',file=summary)
        print(f"\n{len(cards)} programs · {len(queue)} screened · {len(allpairs)} computational comparisons · {len(failed)} failed literature queries · {benchmark['n']} reference pairs",file=summary)
        print('\n[Open report after deployment](https://neurodrugatlas.com/lab/today.html)',file=summary)
print('Daily science',len(cards),'programs',len(queue),'screened',len(allpairs),'published',len(oldTrials),'historical',len(final['changes']),'changes',len(failed),'failed searches')
