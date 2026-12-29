"""Read-only enrichment for the Therapeutic Evolution Atlas."""
import json,re,datetime,os,time
from urllib.request import urlopen,Request
from urllib.parse import urlencode
from pathlib import Path

# The secondary taxonomy is intentionally broader than the ten pathways.
MAP="""0082|synapse|α7 nicotinic receptor modulation • external association
0046|immune|Innate immunity
0062||Multi-target botanical
0118|immune|Innate immunity
0109|synapse|Cannabinoid signaling
0096|mitochondria|Oxidative injury
0043|neurons|Cortisol signaling
0089||Circulating factors
0002||Reproductive neuroendocrine signaling
0183|proteostasis|LRRK2 and vesicle trafficking
0067|synapse|Cannabinoid signaling
0136|neurons|Klotho and aging
0077|immune|Pathogen-associated proteases
0115||Reproductive neuroendocrine signaling
0141|synapse|Neuronal chloride balance
0088||Combination • components undisclosed
0158|immune|Microbiome and host signaling
0152|mitochondria|Oxidative injury
0102||Multi-target stress response
0085|synapse|Monoamine metabolism
0057|synapse|Sigma-2 and oligomer toxicity
0084|mitochondria|Reactive carbonyl stress
0053|synapse|Endocannabinoid metabolism
0045|mitochondria|Energy metabolism
0073|neurons|Glucocorticoid signaling
0035|synapse|Adenosine signaling
0114|neurons|Cellular senescence
0065|bbb|Vascular signaling
0127|tau|Tau lowering • external association
0128||Investigational biologic • target undisclosed
0040|bbb|Blood pressure regulation
0032|synapse|Cannabinoid signaling
0042|immune|Microbiome and host signaling
0030|immune|Peptide immunotherapy
0010|mitochondria|Ketone metabolism"""
# Identity guards populated from the original snapshot.
IDENTITIES={'0082': ['MK-1167', 'Undisclosed', 'Target not publicly disclosed in baseline'], '0046': ['Aluminum hydroxide', 'Innate immunity', 'Immunomodulation using aluminum adjuvant'], '0062': ['Astragalus', 'Multi-target', 'Botanical formulation'], '0118': ['BCG vaccine', 'Innate immunity', 'BCG-mediated immunomodulation'], '0109': ['Cannabidiol', 'Cannabinoid receptors', 'Cannabinoid signaling modulation'], '0096': ['Edaravone', 'Free radicals', 'Reactive oxygen species scavenger'], '0043': ['Emestedastat (Xanamem)', '11β-HSD1', '11β-HSD1 inhibition reduces brain cortisol'], '0089': ['Exercised plasma', 'Circulating factors', 'Plasma transfer from trained donors'], '0002': ['Gonadorelin', 'GnRH / LH', 'Neuroendocrine pathway modulation'], '0183': ['HT-4253', 'LRRK2 / RAB10', 'LRRK2 inhibition to reduce pRAB10'], '0067': ['IGC-AD1', 'CB1', 'THC-based CB1 receptor agonism'], '0136': ['KS101', 'Klotho', 'Klotho-restoring metabolic agent'], '0077': ['LHP588', 'P. gingivalis gingipains', 'Gingipain protease inhibition'], '0115': ['Leuprolide', 'GnRH / LH', 'GnRH agonist reducing luteinizing hormone'], '0141': ['NPT 2042', 'NKCC1', 'NKCC1 chloride cotransporter modulation'], '0088': ['Polypill', 'Undisclosed', 'Combination; components not specified'], '0158': ['Probiotics', 'Gut microbiome', 'Microbiome-directed intervention'], '0152': ['Recombinant human serum albumin', 'Oxidative stress', 'Albumin-mediated antioxidant activity'], '0102': ['Sodium pentaborate pentahydrate', 'Multi-target', 'Broad stress-signaling modulation'], '0085': ['Tisolagiline', 'MAO-B', 'Monoamine oxidase inhibition'], '0057': ['Zervimesine (CT1812)', 'Sigma-2 / TMEM97', 'Sigma-2 complex modulator; oligomer toxicity'], '0084': ['2-HOBA', 'Oxidative stress', 'Scavenges reactive dicarbonyl species'], '0053': ['BMS-986368', 'FAAH / MAGL', 'Endocannabinoid metabolism inhibition'], '0045': ['Benfotiamine', 'Thiamine metabolism', 'Thiamine analog; neuronal energy metabolism'], '0073': ['CORT108297', 'Glucocorticoid receptor', 'Selective GR antagonist'], '0035': ['Caffeine', 'Adenosine', 'Adenosine receptor antagonism'], '0114': ['Dasatinib + quercetin', 'Senescence / kinases', 'Senolytic combination'], '0065': ['Fasudil', 'Rho kinase / blood flow', 'ROCK inhibition and vascular modulation'], '0127': ['LY3954068', 'Undisclosed', 'Biologic mechanism not disclosed'], '0128': ['LY4006895', 'Undisclosed', 'Biologic mechanism not disclosed'], '0040': ['Losartan + amlodipine', 'Angiotensin / calcium channel', 'ARB plus calcium channel blocker'], '0032': ['Nabilone', 'CB1 / CB2', 'Cannabinoid agonist for agitation'], '0042': ['Rifaximin', 'Gut microbiome', 'Gut microbiome modulation via antibiotic'], '0030': ['Tertomotide', 'Telomerase peptide', 'hTERT-based peptide immunotherapy'], '0010': ['Tricaprilin', 'Ketone metabolism', 'Caprylic triglyceride; ketosis support']}
QUESTIONS={
'amyloid':'How does active vaccination differ from passive targeting of plaque-associated amyloid?',
'tau':'Can lowering tau synthesis address a limitation of blocking aggregation? Biomarkers alone cannot answer this.',
'immune':'Does a specific microglial receptor offer more selective intervention than broad inflammation control?',
'apoe':'Changing isoform expression differs from indirectly modulating lipid biology. Can mouse findings translate to people?',
'synapse':'These two symptomatic treatments act on different transmitter systems. Neither trial establishes comparative superiority.',
'mitochondria':'Would changing NAD availability affect a different injury process than antioxidant protection? The mouse models differ.',
'proteostasis':'Can a change in a clearance marker demonstrate actual cargo degradation in humans?',
'insulin':'Would measuring delivered insulin exposure clarify whether central delivery changes clinical response?',
'bbb':'Does temporarily increasing permeability improve local antibody exposure enough to change clinical outcomes?',
'neurons':'Do delivery location and tissue distribution explain the gap between early observations and controlled testing?'}
def get(base,params):
    req=Request(base+('?'+urlencode(params) if params else ''),headers={'User-Agent':'NeuroDrugAtlas/2 contact@neurodrugatlas.com'})
    with urlopen(req,timeout=12 if 'europepmc' in base else 25) as f:return json.load(f)
def norm(s):return re.sub('[^a-z0-9]','',s.lower())
def extra_category(x):
    for line in MAP.splitlines():
        num,key,label=line.split('|')
        if key and x['id']=='AD-'+num and [x['asset'],x['target'],x['moa']]==IDENTITIES[num]:
            return key
    return None

def enrich(d,site=None):
    paths={p['key']:p for p in d['paths']}
    index={x['id']:x for x in d['programs']}
    for line in MAP.splitlines():
        num,k,label=line.split('|')
        x=index.get('AD-'+num)
        if not x or [x['asset'],x['target'],x['moa']]!=IDENTITIES[num]:continue
        x['classification']=label
        if k:x['groups'].setdefault(k,'classification')
        if num=="0082":x["support"]="https://www.merck.com/news/merck-showcases-data-for-alzheimers-disease-candidates-mk-2214-and-mk-1167-at-ctad-2025/"
        if num=='0127':x['support']='https://www.alzheimers.org.uk/find-a-clinical-trial/study-ly3954068-early-symptomatic-alzheimers-disease'
    for x in index.values():
        x.setdefault('classification',x['target'] or 'Unresolved')
    for key,p in paths.items():
        a,b=p['history'][0],p['history'][-1]
        d['cases'].append(dict(id='Design-'+key,design=True,pathway=p['name'],groups=[key],earlier=a[1],alternative=b[1],
            observation=str(a[0])+' · '+a[4]+' — '+a[5],difference=str(b[0])+' · '+b[4]+' — '+b[5],
            hypothesis=QUESTIONS[key],risk='Selected reports may differ in model, population and endpoint. No direct ranking or causal link is implied.',old=a[6],new=b[6],open=False))
    refresh(d,site)

# Scientific evidence screening and archive
"""Source-backed research signals. Never writes approval or program status."""
import os,json,re,datetime,collections,concurrent.futures,hashlib
from pathlib import Path

TERMS={
'amyloid':('amyloid beta','BACE1','protofibril'),
'tau':('tau aggregation','MAPT','tau seeding'),
'immune':('microglia','TREM2','neuroinflammation'),
'apoe':('APOE4','apolipoprotein E','lipid transport'),
'synapse':('synaptic plasticity','synaptic dysfunction','NMDA receptor','synaptic loss','synaptic transmission','synapse loss','synaptic function','synaptogenesis'),
'mitochondria':('mitochondrial dysfunction','mitophagy','mitochondrial biogenesis','mitochondrial respiration','NAD supplementation'),
'proteostasis':('autophagy','lysosomal clearance','proteostasis','lysosomal dysfunction','lysosome','proteasome','autophagic flux','protein clearance'),
'insulin':('insulin resistance','intranasal insulin','insulin signaling'),
'bbb':('blood brain barrier','focused ultrasound','transferrin receptor','receptor mediated transcytosis','brain shuttle','neurovascular unit','brain barrier','BBB permeability','endothelial dysfunction','brain endothelial','neurovascular protection'),
'neurons':('neurotrophic','nerve growth factor','BDNF','neuronal survival','axon regeneration','neuroprotection','neuronal death','neuronal loss','neuronal injury','neurogenesis','neurite outgrowth')}
ARCHIVE=Path('data/evolution_archive.json')
BAD=r'corrigend|errat|correct(?:ion|ed article)|retract|withdrawn article|commentary|letter to|editorial|meta.analysis|review|protocol for|cost.effect|economic|budget impact|pricing|simulation|in silico|docking|molecular dynamics|analogues?|analogs?|expression of concern|reply to|donepezil.based'
NEG=r'\b(?:did not (?:meet|achieve|reach) (?:its |the |their )?(?:prespecified |pre.specified )?primary (?:efficacy )?end ?point|failed to meet (?:its |the )?primary (?:efficacy )?end ?point)\b'
def has(pattern,text):return bool(re.search(pattern,text,re.I))
def category(s):
    animals=has(r'\b(mouse|mice|rats?|murine|transgenic|zebrafish|monkeys?|primates?|drosophila)\b',s)
    cells=has(r'in vitro|organoid|cell culture|cell line|ipsc|cultured neurons',s)
    human=has(r'\b(participants|patients|volunteers|clinical trial|phase [123i]+[ab]?|randomi[sz]ed|people with|human subjects)\b',s)
    if animals or cells:return 'Mixed' if human else ('Animal' if animals else 'Cell')
    return 'Human' if human else 'Unclear'
def clean(s):return re.sub(r'\s+',' ',re.sub('<[^>]*>',' ',str(s))).strip()[:6000]
def make(k,y,name,title,url,kind,level,score,reason,branch,step=None,mode='Discovery',failure='',doi=''):
    return dict(key=k,row=[int(y),name,mode,step,kind,title,url],level=level,score=score,reason=reason,branch=branch,failure=failure,doi=doi.lower(),seen=datetime.date.today().isoformat())
def paper(p,it):
    title=clean(it.get('title',''));abstract=clean(it.get('abstractText',''))
    types=str(it.get('pubTypeList',''));pmid=str(it.get('pmid',''));year=str(it.get('pubYear',''))
    if not pmid.isdigit() or not year.isdigit() or not (has('alzheimer',title) or (p['key']=='bbb' and has('alzheimer',abstract) and has('blood.brain barrier|focused ultrasound|transferrin receptor|brain shuttle|neurovascular',title))) or has(BAD,title+' '+types) or str(it.get('isRetracted','')).lower() in ('y','true'):return
    hits=[r for r in p['history'] if has(r'(?<!\w)'+re.escape(r[1])+r'(?!\w)',title)]
    terms=[s for s in TERMS[p['key']] if has(r'(?<!\w)'+r'[\W_]*'.join(map(re.escape,s.split()))+r'(?!\w)',title)]
    if not hits and not terms:return
    r=hits[0] if len({h[1] for h in hits})==1 else None
    level=category(title+' '+abstract[:800])
    trial=has('clinical trial|randomi[sz]ed|phase [123i]+',title+' '+types)
    intervention=has('treatment|delivery|improves?|protects?|restores?|inhibit|modulat|therap|targeting|reduces?|stimulat|agonist|reverses?|antibody',title)
    if not (trial or intervention or r or terms):return
    adscore=20 if has('alzheimer',title) else 10
    reason=['Alzheimer title +20' if adscore==20 else 'Alzheimer abstract +10','named intervention +25' if r else 'pathway phrase +15']
    score=adscore+(25 if r else 15)
    for flag,value,tag in [(trial,20,'trial language'),(intervention,15,'intervention language'),(bool(abstract),10,'abstract'),(level in ('Cell','Animal','Human'),10,'model identified')]:
        if flag:score+=value;reason.append(tag+' +'+str(value))
    failure=''
    if trial and level=='Human' and r:
        failure=next((s[:500] for s in re.split(r'(?<=[.!?])\s+',abstract) if has(NEG,s) and not has('previous|prior|earlier|although|would|if |other trial',s)),'')
    branch=next((t for t in terms if t.lower() not in [v.lower() for v in p['nodes']]),'')
    return make(p['key'],year,r[1] if r else (terms or ['Multiple agents'])[0],title,'https://pubmed.ncbi.nlm.nih.gov/'+pmid+'/','Publication',level,score,', '.join(reason),branch,r[3] if r else None,r[2] if r else 'Discovery',failure,str(it.get('doi') or ''))
def pubmed_snapshot():
    try:
        feed=json.loads(Path('data/pubmed.json').read_text())
        stamp=feed['last_updated']
        age=datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(stamp.replace('Z','+00:00'))
        state=json.loads(os.getenv('AD_STEP_HEALTH') or '{}').get('pubmed')
        fresh=bool(feed['articles']) and -3600<=age.total_seconds()<=36*3600 and state in (None,'success')
        rows=[]
        for r in feed['articles']:
            y=re.search(r'\b(?:19|20)\d{2}\b',str(r.get('date')))
            if y and int(y[0])<=datetime.date.today().year:
                rows.append(dict(pmid=r.get('pmid'),pubYear=y[0],title=r.get('title'),pubTypeList=r.get('publication_types',[])))
        return rows,stamp,fresh and bool(rows)
    except Exception:return [],'',False

def scan(p,assets,items):
    candidates=[a for a in assets if len(a)>=5]
    rx=re.compile(r'(?<!\w)('+'|'.join(re.escape(a) for a in sorted(candidates,key=len,reverse=True))+r')(?!\w)',re.I) if candidates else None
    out={}
    for it in items:
        x=paper(p,it)
        if (not x or x['row'][2]=='Discovery') and rx:
            m=rx.search(str(it.get('title','')))
            if m:x=paper(dict(p,history=p['history']+[[0,m[0],'Program match',None]]),it) or x
        if x and valid(x):out[x['row'][6]]=x
    return list(out.values())

def search(p,assets):
    # Limit the number of terms and returned articles. Full text metadata is retained on the primary attempt.
    base='https://www.ebi.ac.uk/europepmc/webservices/rest/search'
    names=list(TERMS[p['key']])+[r[1] for r in p['history']]+assets[:4]
    errors=[]
    for mode,terms,size in [('core',names,8),('lite',names[:3],16)]:
        q='SRC:MED AND '+(' (TITLE:alzheimer* OR ABSTRACT:alzheimer*) AND (' if p['key']=='bbb' and mode=='core' else 'TITLE:alzheimer* AND (')+' OR '.join('TITLE:"'+t+'"' for t in dict.fromkeys(terms) if re.fullmatch(r'[A-Za-z0-9 -]{3,48}',t))+')'
        try:
            res=get(base,dict(query=q,format='json',resultType=mode,pageSize=size))
            if 'hitCount' not in res:raise ValueError('No hit count')
            rows=scan(p,assets,res['resultList']['result'])
            if p['key']=='bbb' and mode=='core' and not rows:continue
            return rows,mode,errors
        except Exception as exc:
            errors.append(str(getattr(exc,'code',type(exc).__name__)))
            if getattr(exc,'code',0) in (401,403,429):break
            if mode=='core':time.sleep(1)
    return [],'unavailable',errors

def registry(ids,links):
    js=get('https://clinicaltrials.gov/api/v2/studies',{'filter.ids':','.join(ids),'pageSize':50})
    rows=[]
    for s in js['studies']:
        a=s['protocolSection'];i=a['identificationModule'];n=i['nctId'];status=a['statusModule']
        date=status.get('resultsFirstPostDateStruct',{}).get('date','')
        stop=clean(status.get('whyStopped',''))
        failed=status.get('overallStatus')=='TERMINATED' and has('futility|lack of efficacy|lack of benefit|inefficacy',stop) and not has('unrelated|not due|no evidence of futility',stop)
        if 'alzheimer' not in str(a.get('conditionsModule')).lower():continue
        names={norm(v['name']) for v in a.get('armsInterventionsModule',{}).get('interventions',[])}
        for x in links.get(n,[]):
            if norm(x['asset'].split(' (')[0]) not in names:continue
            for k in x['groups']:
                for dt,label,f in [(date,'Results posted',''),(status.get('statusVerifiedDate','') if failed else '','Stop reason recorded',stop)]:
                    if not dt or not dt[:4].isdigit():continue
                    rows.append(make(k,dt[:4],x['asset'],dt+' • '+i['briefTitle']+' • '+('Status verification date. '+f if f else 'Posting alone does not establish benefit.'),'https://clinicaltrials.gov/study/'+n,label,'Human',90,'Registry ID, condition and intervention match. Contextual pathway association only.','',None,'Registry',f))
    return rows
def identity(x):
    r=x['row'];return (x['key'],r[6],r[4])
def valid(x):
    try:
        r=x['row']
        return (x['key'] in TERMS and len(r)==7 and type(r[0])==int and 1900<=r[0]<=datetime.date.today().year and
          (r[3] is None or type(r[3])==int and 0<=r[3]<=5) and re.fullmatch(r'https://(?:pubmed\.ncbi\.nlm\.nih\.gov/\d+/|clinicaltrials\.gov/study/NCT\d{8})',r[6]) and
          all(isinstance(v,str) for v in [r[1],r[2],r[4],r[5],*[x[k] for k in ['reason','level','branch','failure','doi','seen']]]) and type(x['score'])==int and 0<=x['score']<=100 and not has(BAD,r[5]))
    except Exception:return False
def refresh(d,site,prior=None,fixture=None):
    paths={p['key']:p for p in d['paths']}
    assert set(paths)==set(TERMS)
    references={
        'mitochondria':[2022,'Mitophagy inducers','Small molecule',3,'Animal models','Cross-species research examined compounds that promote removal of damaged mitochondria. Human efficacy remains unresolved.','https://pubmed.ncbi.nlm.nih.gov/34992270/'],
        'bbb':[2023,'Trontinemab','Antibody',3,'Animal models','A shuttle antibody was evaluated for brain delivery in nonhuman primates. Projected human dosing is modeling evidence.','https://pubmed.ncbi.nlm.nih.gov/37823690/'],
        'neurons':[2015,'Encapsulated NGF delivery','Cell therapy',1,'Exploratory human study','Investigators examined brain changes after implantation of cells releasing nerve growth factor. This comparison does not establish efficacy.','https://pubmed.ncbi.nlm.nih.gov/25147108/']}
    for k,row in references.items():
        if not any(r[6]==row[6] for r in paths[k]['history']):paths[k]['history'].append(row)
    online=site and os.getenv('GITHUB_EVENT_NAME')!='pull_request' and os.environ.get('ATLAS_OFFLINE')!='1' and fixture is None
    stats={};db={};live=set()
    if prior is None and site and fixture is None:
        try:prior=json.loads(ARCHIVE.read_text())
        except (OSError,ValueError):prior=None
        if not prior and online:
            # First run after installation: import the archive from the published site once.
            try:prior=get('https://neurodrugatlas.com/data/evolution-audit.json',{})
            except Exception:stats['archive']='unavailable'
    if online and fixture is None and (not isinstance(prior,dict) or not ('events' in prior or 'archive' in prior)):
        raise RuntimeError('Cannot retrieve previous evolution-audit.json. Preserving the deployed archive. Retry this build.')
    prior=prior or {}
    for x in prior.get('archive',[]):
        if valid(x):db[identity(x)]=x
    for k,l in prior.get('events',{}).items():
        if prior.get('schema')==3:break
        for r in l:
            if k not in paths:continue
            try:
                title=r[5].split(' • Title match')[0]
                x=paper(paths[k],dict(title=title,pmid=r[6].rstrip('/').split('/')[-1],pubYear=r[0])) if 'pubmed' in r[6] else make(k,r[0],r[1],title,r[6],'Results posted','Human',90,'Prior registry posting','',None,'Registry')
                if x and valid(x):db[identity(x)]=x
            except Exception:continue
    links=collections.defaultdict(list)
    for x in d['programs']:
        for u in x['studyLinks'] or []:
            m=re.search(r'NCT\d{8}',str(u))
            if m:links[m[0]].append(x)
    tasks={k:(search,p,sorted({x['asset'].split(' (')[0] for x in d['programs'] if k in x['groups']})) for k,p in paths.items()}
    ids=sorted(links)
    for i in range(0,len(ids),50):tasks['registry'+str(i//50)]=(registry,ids[i:i+50],links)
    def ingest(rows,fresh=True):
        for x in rows:
            if not valid(x):continue
            i=identity(x)
            previous=db.get(i)
            if not previous or (fresh and x['score']>=previous['score'] and not (previous['failure'] and not x['failure'])):
                db[i]=x
                if fresh:live.add(i)
            elif fresh and previous==x:live.add(i)
    diagnostics={};matchesByPath={}
    local,stamp,fresh=pubmed_snapshot()
    if fixture is None:
        for k in paths:
            matches=scan(paths[k],tasks[k][2],local)
            matchesByPath[k]=matches
            diagnostics[k]=dict(pubmed=len(matches),europe='offline',remote=0)
            ingest(matches,fresh)
            stats[k]=len(matches) if fresh else 'unavailable or stale PubMed'
    if online and os.getenv('ATLAS_COLLECT')!='no':
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futures={pool.submit(*v):k for k,v in tasks.items()}
            for future,k in futures.items():
                try:
                    result=future.result()
                    if k in paths:
                        rows,mode,errors=result
                        diagnostics[k].update(europe=mode,remote=len(rows),attemptErrors=errors)
                        if mode!='unavailable' or fresh:
                            stats[k]=len({i for i in db if i[0]==k and i in live}|{identity(x) for x in rows}|{identity(x) for x in matchesByPath[k] if fresh})
                    else:rows=result;stats[k]=len(rows)
                    ingest(rows)
                except Exception as exc:
                    if k in paths:diagnostics[k]['europe']='unavailable'
                    if k not in paths or not fresh:stats[k]='unavailable '+type(exc).__name__
    else:ingest(fixture or []);stats['mode']='saved archive'
    events={k:[] for k in paths};meta={};counts={}
    for k,p in paths.items():
        seed=list(p['history']);seen=set();p['related']=[];p['branches']={}
        for r in seed:
            seen.add(r[6].rstrip('/'))
            level='Regulatory' if has('approval|FDA',r[4]) else 'Cell' if 'cell model' in r[4] else 'Animal' if has('mouse|animal',r[4]) else 'Human'
            if level=='Unclear' and has('phase|pilot trial|human|clinical study',r[4]):level='Human'
            meta[k+r[6]]=dict(level=level,reason='Editorial selection • '+r[4],score=None)
        for x in sorted([v for v in db.values() if v['key']==k],key=lambda v:(-bool(v['failure']),-v['score'],-v['row'][0],v['row'][6],v['row'][4])):
            r=x['row'];url=r[6];tags={url.rstrip('/'),norm(r[5])}
            if x['doi']:tags.add(x['doi'])
            if tags&seen or any(x['doi'] and x['doi'] in a[6].lower() for a in seed):continue
            seen.update(tags)
            info=dict(x,retained=identity(x) not in live);meta[k+url]=info
            if x['branch']:p['branches'].setdefault(x['branch'],[]).append(url)
            if x['score']>=70 or x['failure']:p['history'].append(r);events[k].append(r)
            else:p['related'].append(r)
            if x['failure']:
                alt=next((v for v in reversed(seed) if norm(v[1])!=norm(r[1]) and v[6]!=url),None)
                if alt:
                    d['cases'].append(dict(id='Signal-'+hashlib.sha256((k+url).encode()).hexdigest()[:9],design=True,signal=True,pathway=p['name'],groups=[k],earlier=r[1],alternative=alt[1],observation=x['failure'],difference=str(alt[0])+' • '+alt[5],hypothesis='Does the comparison address a different intervention point or clinical population?',risk='Automated pairing by pathway. Verify the full endpoint, population and chronology. No causal succession assumed.',old=url,new=alt[6],open=False))
        counts[k]=dict(selected=len(events[k]),related=len(p['related']),comparisons=sum(k in c['groups'] for c in d['cases']))
        if not counts[k]['comparisons']:raise ValueError('Missing comparison '+k)
    errors=sum(isinstance(v,str) and 'unavailable' in v for v in stats.values())
    gaps=[k for k,v in counts.items() if not v['selected']]
    degraded=[k for k,v in diagnostics.items() if v["europe"]=="unavailable"]
    health=dict(literature=diagnostics,pubmedUpdated=stamp,pubmedFresh=fresh,pubmedScreened=len(local),degraded=degraded,noSelectedRetrieval=gaps,feeds=stats,coverage=counts,issues=errors,retained=sum(i not in live for i in db),records=len(db))
    d.update(meta=meta,health=health,sync=('Saved archive' if stats.get('mode') else 'Partial refresh' if errors else 'Backup coverage' if degraded or not fresh else 'Refresh complete')+' · '+str(sum(map(len,events.values())))+' selected automatic records')
    if site:
        audit=dict(schema=3,updated=d['updated'],sync=d['sync'],health=health,events=events,archive=list(db.values()),classification=[{k:x[k] for k in ['id','asset','classification','groups']} for x in d['programs']])
        (site/'data'/'evolution-audit.json').write_text(json.dumps(audit,ensure_ascii=False))
        if online:ARCHIVE.write_text(json.dumps(dict(schema=3,updated=d['updated'],archive=audit['archive']),ensure_ascii=False)+'\n')
        message=d['sync']+' • '+str(errors)+' source issues • '+str(len(d['cases']))+' comparisons including proposals'
        if degraded:print('::warning::Europe PMC incomplete on '+', '.join(degraded)+'. Check PubMed fallback in audit.')
        if gaps:print('::notice::No new records met selection criteria for '+', '.join(gaps)+'; curated and related evidence retained. See audit for source failures.')
        print(('::warning::' if errors else '')+message)
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write('\n### Evolution Atlas\n'+message+'\n\n'+json.dumps(health)+'\n')
