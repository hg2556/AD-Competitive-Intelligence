"""Publish evidence views after the original Atlas build, before manifest hashing."""
import json,re,html,datetime as dt,hashlib,collections,csv,io,shutil
from pathlib import Path
from xml.etree import ElementTree as ET
from atlas_release import safe,slug,link,ROOT

def h(s):return html.escape(str(s if s is not None else ''),quote=True)
def read(p):return json.loads(Path(p).read_text())
def write(p,s):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True);p.write_text(s)
def js(x):return json.dumps(x,ensure_ascii=False,sort_keys=True).replace('<',r'\u003c')
def a(path,label):return f'<a href="{h(path)}">{h(label)} ↗</a>'
def key(s):return re.sub('[^a-z0-9]','',str(s).lower())
TAX=['Target hypothesis','Target engagement','Brain exposure','Dose and pharmacokinetics','Disease stage','Population selection','Biomarker selection','Endpoint or duration','Safety and tolerability','Study operations or statistics','Commercial strategy','Data integrity']
QUESTIONS=['Does the study test the same biological hypothesis?','How is engagement measured in people?','Is there evidence of exposure in the brain?','What supports the dose and dosing interval?','When does treatment begin relative to symptoms?','Are entry criteria tied to the proposed mechanism?','Does a biomarker confirm the intended pathology?','Is the outcome meaningful over this follow-up period?','How are treatment risks detected and managed?','Can recruitment and power support the primary analysis?','Is there a documented change in sponsorship or funding?','Are the methods, amendments and results traceable?']
# Codes are discussion prompts, never assigned causes.
MAP={'M01':[2,5,6,7],'M02':[1,2],'M03':[3,4],'M04':[1,9],'M05':[1,9],'M06':[1,2],'M07':[2,3],'M08':[1,7],'M09':[2,3],'M10':[1,2],'M11':[6,8],'M12':[7,8],'M13':[8,10],'M14':[5,6,7],'M15':[1,8]}
ALT={'M01':'Lecanemab','M02':'Remternetug','M03':'Trontinemab','M07':'BIIB080 (diranersen)','M08':'Etalanetug + lecanemab','M09':'SAR448851','M10':'VHB937','M11':'Masupirdine','M14':'Lecanemab'}
FAMILY={'Amyloid-beta':'Amyloid-beta','Amyloid-beta / BBB':'Amyloid-beta','Gamma-secretase':'Amyloid-beta','BACE1 / amyloid production':'Amyloid-beta','Tau':'Tau / MAPT','Tau + amyloid':'Tau / MAPT','TREM2 / microglia':'Inflammation / immune','5-HT6 / symptoms':'Neurotransmission / synapses','GLP-1 / metabolic':'Metabolism','RAGE / inflammation':'Inflammation / immune'}
STATES=['Addressed','Partially addressed','Unresolved','Contradictory evidence','Insufficient evidence','Not applicable']
def validate(x,msg):
    if not x:raise ValueError(msg)
def moved(site,path,target,title):
    '''Keep an old address working after its page has been merged into another.'''
    write(site/path/'index.html',f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{h(title)} | NeuroDrug Atlas</title><meta name="robots" content="noindex,follow"><link rel="canonical" href="{ROOT.rstrip("/")+target.split("#")[0]}"><meta http-equiv="refresh" content="0;url={h(target)}"></head><body><p>This page moved to <a href="{h(target)}">{h(title)}</a>.</p></body></html>')
def literature(rows,day):
    import os,urllib.parse,urllib.request,time
    f=Path('data/atlas_literature.json')
    cache=read(f) if f.exists() else {}
    def fetch(x):
        name=x['asset']
        query=urllib.parse.urlencode(dict(query='TITLE_ABS:"'+name.replace('"','')+'" AND TITLE_ABS:Alzheimer*',format='json',pageSize=6))
        try:
            with urllib.request.urlopen('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+query,timeout=5) as f:
                hits=json.load(f)['resultList']['result']
            return [dict(title=p['title'],source='https://europepmc.org/article/'+p['source']+'/'+p['id']) for p in hits if p.get('title') and re.fullmatch('[A-Za-z0-9]+',str(p.get('id','')))]
        except Exception:return None
    if os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REF')=='refs/heads/main' and os.environ.get('GITHUB_EVENT_NAME') in ('push','schedule','workflow_dispatch'):
        batch=sorted([x for x in rows if not x['publications'] and 4<=len(x['asset'])<=65],key=lambda x:cache.get(x['id'],{}).get('attempt',''))
        for x in batch[:15]:
            k=x['id'];old=cache.get(k,{})
            if old.get('attempt')==day:continue
            hits=fetch(x);time.sleep(.4)
            if hits is not None:cache[k]=dict(papers=hits,checked=day,asset=x['asset'],attempt=day)
            else:cache[k]={**old,'attempt':day}
        write(f,js(cache))
    return cache

def build(site,beacon):
    m=read(site/'data/master.json'); day=m['updated'][:10];now=dt.date.fromisoformat(day)
    ed=read('scripts/editorial.json')
    rows=m['science'];byid={x['id']:x for x in rows}
    validate(len(byid)==len(rows) and all(re.fullmatch('AD-[0-9]+',k) for k in byid),'Program ID collision')
    log={e['key']:e for e in read('data/review_history.json')['entries']}
    desk={x['key']:x for x in read('data/review_desk.json')['rows']}
    papers=read('data/pubmed.json')['articles']
    audit={x['id']:x['flags'] for x in read(site/'data/audit.json')['flags']}
    def mark(e):
        return ed['publicReviewers'].get(e.get('reviewer')) or 'Authorized reviewer'
    # One verification result per program, decided in verification.py. Only the review workflow yields "Verified".
    db=read(site/'data/atlas_db.json')
    checks={x['id']:x['verification'] for x in db['drugs']}
    validate(set(checks)==set(byid),'Unified database is out of step with the program list')
    def proof(x):
        v=checks[x['id']];approved=v['state'] in ('verified','recheck')
        return dict(label=v['label'],state=v['state'],reason=v['reason'],date=(v.get('date') if approved else v.get('checked')) or '',reviewer=mark(log.get('P-'+x['id'],{})) if approved else '',source=v.get('evidence') or '')
    marks={k:proof(x) for k,x in byid.items()}
    verified=[x for x in rows if marks[x['id']]['label']=='Verified']
    urls=set()
    def page(path,title,summary,body,sources=(),index=True):
        schema={'@context':'https://schema.org','@type':'WebPage','name':title,'url':ROOT+path,'description':summary,'citation':[u for u in sources if safe(u)]}
        if index:urls.add(ROOT+path)
        write(site/path/'index.html',f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{h(title)} | NeuroDrug Atlas</title><meta name="description" content="{h(summary)}"><meta name="robots" content="{'index' if index else 'noindex'},follow"><link rel="canonical" href="{ROOT+path}"><link rel="stylesheet" href="/evidence.css"><link rel="icon" href="/mark.svg"><script type="application/ld+json">{js(schema)}</script>{beacon}</head><body class="evPage"><main><nav><a href="/">NeuroDrug Atlas</a><a href="/evolution/">Evolution</a><a href="/#atlas/programs">Pipeline</a><a href="/library/">Library</a><a href="/readouts/">Readouts</a><a href="/releases/">Data</a></nav><header><small>ALZHEIMER’S DISEASE　 /　 {day} UTC SNAPSHOT</small><h1>{h(title)}</h1><p>{h(summary)}</p></header>{body}<footer><a href="/evolution/methods/">Evidence methods</a> · <a href="/contact.html">Suggest a correction</a> · <a href="/#atlas/guide">User guide</a></footer></main><script src="/evidence.js"></script></body></html>''')
    def augment(path,content):
        p=site/path/'index.html'
        doc=p.read_text().replace('</head>','<link rel="stylesheet" href="/evidence.css"></head>',1)
        validate('</nav>' in doc or '</main>' in doc,'Missing reader shell')
        doc=doc.replace('</nav>','</nav>'+content,1) if '</nav>' in doc else doc.replace('</main>',content+'</main>',1)
        write(p,doc)
    for ext in ['js','css']:shutil.copy('scripts/evidence.'+ext,site/('evidence.'+ext))
    axes=''.join(f'<li><b>F{i:02} · {h(t)}</b><p>{h(QUESTIONS[i-1])}</p></li>' for i,t in enumerate(TAX,1))
    page('evolution/methods/','How to read the evidence','Each comparison separates the observed outcome from possible explanations. Design changes can be assessed without assuming that a previous trial caused the change.',f'''<h2>Stage and status</h2><p>Verified requires an authorized program review with matching stage and status, a dated source, no baseline flag, no newer linked registry posting or changed review flag, and a review within 90 days. The label covers those two fields only. A data refresh is not a review.</p><h2>What each program label means</h2><dl>'''+''.join(f'<dt><b>{h(db["labels"]["verification"][k])}</b></dt><dd>{h(v)}</dd>' for k,v in db['labels']['meaning'].items())+f'''</dl><p>Registry labels are produced by comparing the record with ClinicalTrials.gov every day. They confirm that a study exists and what it reports, not that the drug works.</p><h2>How designs are compared</h2><p>Each branch connects related approaches. A grade describes the evidence for the later approach. It cannot establish the cause of an earlier result. A common pathway alone is weak context. Automated publication matches are leads. See the <a href="/fite.html">FITE grading method</a>.</p><h2>Twelve review questions</h2><p>Codes mark questions for investigation. Count a cause only when a source documents it. Several factors can coexist.</p><ol>{axes}</ol><h2>Design assessment</h2><p>{h(" · ".join(STATES))}. A status other than insufficient evidence requires an attributed assessment. These assessments do not predict clinical success.</p>''')
    cases={};known=set();names={x['key']:x['name'] for x in db['mechanisms']}
    for src in read('data/fite_intelligence.json')['curated_profiles']:
        c=src['curated_comparison'];i=c['Comparison ID']
        validate(re.fullmatch(r'M\d+',i) and i not in cases,'Duplicate case ID')
        cases[i]=dict(pathway=c['Pathway'],earlier=c['Failed candidate / MOA'],observation=c['Observed failure'],hypothesis=c['Possible explanation (not proven)'],alternative=c['New candidate / approach'],difference=c['What is different / rationale'],risk=c['Remaining risk / next test'],grade=c['Evidence grade (conservative)'],date=c['Reviewed'],author='Reviewer not recorded',old=c['Historical evidence URL'],new=c['New program evidence URL'],other=c['Additional evidence URL'],open=i in ['M12','M13','M15'],codes=MAP.get(i,[]))
    for k,e in log.items():
        if not(k.startswith('F-') and e['action']=='approved' and e.get('authorization') and safe(e.get('source'))):continue
        i=k[2:];rec=e['record'];v=e['values'];c=rec['current']
        if i in cases or not re.fullmatch(r'[A-Za-z0-9-]+',i):continue
        cases[i]=dict(pathway='Reviewed comparisons',earlier=c['Original'],alternative=c['Alternative'],observation=e['reason'],hypothesis='No causal attribution',difference=v['difference'],risk=v['uncertainty'],grade='Reviewed comparison',date=e['reviewed_on'],author=mark(e),old=e['source'],new='',other='',open=False,codes=[])
    # Source-checked comparisons waiting for the owner's scientific review. They never count as reviewed.
    for c in db['comparisons']:
        i=c['id']
        if i in cases or not i.startswith('S'):continue
        waiting=c['review']!='curated'
        unanswered=c['later'].startswith('No confirmed')
        validate(re.fullmatch(r'S[0-9]+',i) and len(c['sources'])>=(1 if unanswered else 2) and all(safe(u) for u in c['sources']),'Comparison needs a public source for each side '+i)
        cases[i]=dict(pathway=names[c['categories'][0]],earlier=c['earlier'],alternative=c['later'],observation=c['observed'],hypothesis=c['hypothesis'],difference=c['difference'],risk=c['uncertainty'],grade='Sources linked · automated review, not expert-approved' if waiting else 'Reviewed comparison',result=c['result'],date=c['checked'],author='No expert approval' if waiting else 'Authorized reviewer',old=c['sources'][0],new='' if unanswered else c['sources'][1],other=(c['sources']+['',''])[2],open=unanswered,codes=[],pending=waiting)
        if c.get('program'):cases[i]['program']=c['program']
    for c in db['comparisons']:
        if c['id'] in cases:cases[c['id']]['categories']=c['categories']
    paths=collections.defaultdict(list)
    for i,c in cases.items():
        signature=tuple(key(c[k]) for k in ['earlier','alternative','observation'])
        validate(signature not in known,'Resolve duplicate comparison '+i);known.add(signature)
        paths[c['pathway']].append(i)
    def branch(i):
        c=cases[i];end='Open question' if c['open'] else c['alternative'].split(';')[0]
        return f'<a class="evBranch" href="/failures/{i}/"><span>{h(c["earlier"].split(";")[0])}</span><b>→</b><span>{h(end)}</span><small>{h(c["grade"])}</small></a>'
    def lineage(c):return '/therapies/#'+((c.get('categories') or [''])[0])
    for i,c in cases.items():
        code=''.join(f'<p>F{j:02} · {h(QUESTIONS[j-1])}</p>' for j in c['codes'])
        related=''.join(branch(j) for j in paths[c['pathway']] if j!=i)
        successor=''.join(a('/drugs/'+x['id']+'/',x['asset']) for x in rows if x['asset']==ALT.get(i) or x['id']==c.get('program'))
        page('failures/'+i+'/',i+' · '+c['earlier'].split(';')[0],c['pathway']+' · '+c['grade'],f'''<p>{a(lineage(c),"View pathway")}　 {'Sources linked' if c.get('pending') else 'Reviewed'} {h(c["date"])} · {h(c["author"])}</p>
        <div class="evPair"><section><small>OBSERVED SETBACK</small><h2>{h(c["earlier"])}</h2><p>{h(c["observation"])}</p>{link(c['old'],'Historical evidence')}<h3>Possible explanation</h3>{h(c["hypothesis"])}</section>
        <section><small>{'NO CONFIRMED DIRECT SUCCESSOR' if c['open'] else 'COMPARISON'}</small><h2>{h(c['alternative'])}</h2><p>{h(c['difference'])}</p>{link(c['new'],'Comparison source')} {successor}{('<h3>Later result</h3>'+h(c['result'])) if c.get('result') else ''}<h3>Remaining uncertainty</h3>{h(c['risk'])}</section></div>{'<h2>Design questions</h2>'+code if code else ''}{link(c['other'],'Additional evidence')}{related}''',[c['old'],c['new'],c['other']],safe(c['old']))
    forest=''
    for k,name in names.items():
        group=[i for i,c in cases.items() if k in c.get('categories',[])]
        validate(group,'No comparison for '+name)
        tree=''.join(branch(i) for i in group)
        pending=sum(bool(cases[i].get('pending')) for i in group)
        forest+=f'<details open class="evTree" id="{k}"><summary>{h(name)} · {len(group)}{" · "+str(pending)+" without expert approval" if pending else ""}</summary>{tree}{a("/therapies/#"+k,"Pathway, timeline and programs")}</details>'
    other=[i for i,c in cases.items() if not c.get('categories')]
    if other:forest+='<details open class="evTree"><summary>Other reviewed comparisons</summary>'+''.join(branch(i) for i in other)+'</details>'
    # Former pathway pages now live in the Therapeutic Atlas. Their addresses keep working.
    for p,group in paths.items():
        moved(site,'evolution/'+slug(p)+'/',lineage(cases[group[0]]),p)
    reviewed=len(cases)-sum(bool(c.get('pending')) for c in cases.values())
    page('evolution/','What changed after a setback?','Failure-Informed Therapeutic Evolution (FITE): documented setbacks compared with later designs, across ten therapeutic categories. Arrows indicate comparisons, not documented succession.',f'''<p>{len(cases)} comparisons · {reviewed} reviewed · {len(cases)-reviewed} with source-linked hypotheses (no expert approval). A comparison can appear in more than one category.</p><input id="evQuery" type="search" placeholder="Find a drug or pathway" aria-label="Filter comparisons"><button id="evExpand">Collapse all</button><p id="evTotal" aria-live="polite"></p>{forest}''')
    registry={t['nct_id']:t for t in read('data/clinical_trials.json')['trials']}
    derived={2:'target engagement|occupancy',3:'cerebrospinal|brain penetration',4:'dose|titration',5:'mild|early|prodromal|preclinical',6:'inclusion|eligibility|age ',7:'biomarker|amyloid pet|tau pet|p-tau',8:'CDR|ADAS|ADCS|MMSE|primary outcome',9:'safety|adverse|ARIA',10:'recruitment|enrollment|randomized'}
    ratings={}
    for r in ed['scorecards']:
        k=(r['id'],int(r['axis']))
        validate(k not in ratings and k[0] in byid and 1<=k[1]<=12 and r['state'] in STATES and r['reason'] and safe(r['source']) and r['by'] and dt.date.fromisoformat(r['date'])<=now,'Invalid risk assessment')
        ratings[k]=r
    cache=literature(rows,day)
    pubs=collections.defaultdict(list)
    for x in rows:
        k=x['id']
        terms=[t.strip() for t in re.split(r'[()]',x['asset']) if len(t.strip())>=5]
        rx=re.compile(r'(?<!\w)(?:'+'|'.join(map(re.escape,terms))+r')(?!\w)',re.I) if terms and '+' not in x['asset'] else None
        found=set()
        more=cache.get(k,{})
        hits=more.get('papers',[]) if more.get('asset')==x['asset'] else []
        for p in list(x['publications'] or [])+papers+hits:
            if not isinstance(p,dict):continue
            title=p.get('title','');url=p.get('source','')
            if not title or not safe(url) or key(title) in found:continue
            existing=p in x['publications']
            if not existing and not (rx and rx.search(title)):continue
            if (evidence_id:=ed['publicationMatches'].get(k,{}).get(url)):
                if evidence_id=='exclude':continue
            found.add(key(title))
            pubs[k].append({'title':title,'source':url,'type':'Existing link' if existing else 'Title match · candidate'})
    orgs=collections.defaultdict(list);scoreIndex='';index=''
    for k,x in sorted(byid.items(),key=lambda pair:pair[1]['asset'].casefold()):
        z=marks[k];asset=x['asset'];fam=x['family']
        for co in x['company'].split(' / '):orgs[key(co)].append(x)
        detail=' · '.join(filter(None,[z['label'],z['date'] and 'checked '+z['date'],z['reviewer']]))
        historical=[i for i,c in cases.items() if ALT.get(i)==asset]
        contextual=[i for i,c in cases.items() if FAMILY.get(c['pathway'])==fam and i not in historical]
        focus={j for i in historical for j in cases[i]['codes']}
        trials=[registry[n] for n in sorted(set(re.findall(r'NCT[0-9]{8}',js(x['studyLinks'])))) if n in registry]
        signals=collections.defaultdict(list)
        for trial in trials:
            nct=trial['nct_id'];source='https://clinicaltrials.gov/study/'+nct
            signals[10].append((nct+' · '+str(trial['status']),source))
            terms=[trial['title']]+[str(r.get('measure') or r.get('title') or '') for r in (trial.get('secondary') or []) if isinstance(r,dict)]
            for j,pattern in derived.items():
                hit=next((t for t in terms if re.search(r'(?i)\b(?:'+pattern+r')',t)),None)
                if hit:signals[j].append((hit[:185],source))
            for rec in m['ci']:
                if rec['trial']==nct:signals[8].append((rec['title'][:160],source))
            if any(rec['trial']==nct for rec in m['safety']):signals[9].append(('Safety table available for '+nct,source))
        score=''
        for j,q in enumerate(QUESTIONS,1):
            assessment=ratings.get((k,j))
            field={1:'moa',2:'target',5:'stage',6:'trials',8:'assessment',11:'company'}.get(j)
            evidence='Recorded context · '+h(str(x.get(field) or 'Unknown')[:210]) if field else ''
            if assessment:evidence=h(assessment['reason'])+' · '+h(assessment['by'])+' · '+h(assessment['date'])+' '+link(assessment['source'],'Evidence')
            if j in signals:
                evidence+='<p>Linked study context · '+ ' · '.join(link(src,label) for label,src in list(dict.fromkeys(signals[j]))[:3])+'</p>'
            if j in focus:
                evidence+=''.join('<p>Comparison rationale · '+h(cases[i]['difference'])+' '+a('/failures/'+i+'/',i)+'</p>' for i in historical if j in cases[i]['codes'])
            score+=f'<details><summary>F{j:02} · {h(TAX[j-1])} — {h(assessment["state"] if assessment else "Insufficient evidence")}</summary><p>{h(q)}</p>{evidence}</details>'
        papersHTML=''.join('<p>'+h(p['type'])+' · '+link(p['source'],p['title'])+'</p>' for p in pubs[k])
        badge=f'<div class="evBox"><b>{h(detail)}</b> {link(z["source"],"Evidence")}<p>{h(z["reason"])}</p><p>Stage and status · {link(x.get("source"),"Program record")} {a("/mechanisms/"+slug(fam)+"/",fam)}</p>'
        card=f'''<h2>Which design risks remain?</h2><p>{len([1 for t in ratings if t[0]==k])} of 12 questions assessed. {a('/evolution/methods/','Scoring method')}</p>'''
        card+='<p>'+str(len(signals))+' questions have related trial text. Text matches are prompts for review.</p>'
        if historical:card+='<h3>Matched comparisons</h3>'+''.join(branch(i) for i in historical)+'<p>Review first · '+', '.join(h(TAX[j-1]) for j in sorted(focus))+'</p>'
        if contextual:card+='<details><summary>Other comparisons in this broad family</summary>'+''.join(branch(i) for i in contextual)+'</details>'
        card+=score+'<h3>Publication evidence</h3>'+(papersHTML or 'No linked or title-matched publication in this snapshot.')
        badge+=f'<details id="design"><summary>Design-risk assessment and sources</summary>{card}</details></div>'
        path='drugs/'+k+'/'
        augment(path,badge)
        record=f'<p data-status="{h(z["label"])}">{a("/"+path,asset)} · {h(x["stage"])} · {h(detail)}</p>'
        index+=record
        if x['stage'] in ['Phase 2','Phase 3']:scoreIndex+=record
        if z['label']=='Verified':
            urls.add(ROOT+path)
            file=site/path/'index.html';write(file,file.read_text().replace('noindex,follow','index,follow'))
    controls='<input id="evQuery" type="search" placeholder="Find a program or stage" aria-label="Search records"><select id="evStatus" aria-label="Evidence status"><option value="">All evidence states</option>'+''.join(f'<option>{h(v)}</option>' for v in sorted({z['label'] for z in marks.values()}))+'</select><p id="evTotal" aria-live="polite"></p>'
    page('evidence/','Drug evidence directory','All records, including historical and provisional entries. Select a drug for its design assessment and publications.',controls+index)
    page('scorecards/','Phase 2 and 3 design risks','Recorded stages include provisional records. Open a drug and expand its design-risk assessment.',controls+scoreIndex)
    for fam in sorted(set(x['family'] for x in rows)):
        comparisons=''.join(branch(i) for i,c in cases.items() if FAMILY.get(c['pathway'])==fam)
        augment('mechanisms/'+slug(fam),'<div class="evBox"><h2>Therapeutic evolution</h2>'+(comparisons or 'No matched historical comparison yet.')+'</div>')
    screened=read('data/deal_intelligence.json')
    tidy={};hold=[]
    for t in screened['records']:
        title=t.get('title','')
        if 'potential ad transaction' in title.lower():
            hold.append(t);continue
        k=key(title) or t['id']
        if k not in tidy:tidy[k]=dict(t,also_reported=[])
        else:tidy[k]['also_reported'].append(t.get('source'))
    screened.update(records=list(tidy.values()),total_records=len(tidy),pending_screening=hold)
    write(site/'data/deal_intelligence.json',js(screened))
    # Merge exact duplicates only. Preserve distinct economics and sources.
    deals=[];seen=set()
    for d in m['deals']:
        sig=tuple(key(d.get(t)) for t in ('date','buyer','seller','asset','kind','total','source'))
        if sig not in seen:deals.append(d);seen.add(sig)
    from urllib.parse import quote
    for c in db['companies']:
        co=c['name'];same={key(n) for n in [co,*(x['name'] for x in c['members'])]};prog=[byid[i] for i in c['drugs'] if i in byid]
        related=[d for d in deals if same&{key(d.get('buyer')),key(d.get('seller'))}]
        finance=sorted([r for r in m['finance'] if key(r.get('company')) in same],key=lambda r:r.get('date') or '',reverse=True)
        block='<div class="evBox"><h2>Scientific and commercial evidence</h2>'+a('/equity/?company='+quote(co),'Financials, trials, deals and catalysts')+' · '+a('/research/?company='+quote(co),'Valuation worksheet')
        for x in prog:block+='<p>'+a('/drugs/'+x['id']+'/',x['asset'])+' · '+h(marks[x['id']]['label'])+'</p>'
        if finance:block+='<p>Latest matched financial period · '+h(finance[0]['date'])+' '+link(finance[0].get('source'),'Source')+'</p>'
        for d in related:block+='<p>'+h(' · '.join(str(d.get(t) or 'Unspecified') for t in ('date','asset','kind','stage','total')))+' '+link(d.get('source'),'Terms')+'</p>'
        augment('companies/'+slug(co),block+'</div>')
    augment('library','<div class="evBox">'+a('/evidence/','All program records')+' · '+a('/evolution/','Evolution trees')+' · '+a('/scorecards/','Design assessments')+' · '+a('/releases/','Quarterly data')+'</div>')
    # Preserve original forecasts and require a later build to record outcomes.
    history=Path('data/atlas_editions.json')
    state=read(history) if history.exists() else {'quarters':{},'ledger':{},'outcomes':{}}
    ledger=state['ledger'];outcomes=state['outcomes']
    prior=set(ledger)
    for r in ed['readouts']:
        k=r['id']
        if k in ledger:
            validate(ledger[k]['entry']==r,'Cannot edit a published forecast');continue
        validate(re.fullmatch('NCT[0-9]{8}',k) and dt.date.fromisoformat(r['expected'])>now and safe(r['source']) and r['risk'] and r['expectation'],'Invalid prospective record')
        ledger[k]=dict(posted=day,entry=r)
    for r in ed['outcomes']:
        k=r['id']
        if k in outcomes:
            validate(outcomes[k]['entry']==r,'Cannot edit published outcome');continue
        validate(k in prior and ledger[k]['posted']<r['date']<=day and safe(r['source']) and r['score'] in ['Consistent','Mixed','Contradicted','Inconclusive'] and r['result'],'Invalid outcome')
        outcomes[k]=dict(posted=day,entry=r)
    entries=''
    for k,l in ledger.items():
        r=l['entry'];o=outcomes.get(k,{}).get('entry')
        entries+=f'<section><small>{h(k)} · Posted {l["posted"]} · Expected {h(r["expected"])}</small><h2>{h(r["expectation"])}</h2><p>{h(r["risk"])}</p>{link(r["source"],"Basis")}'
        if o:entries+='<p>'+h(o['date']+' · '+o['score']+' · '+o['result'])+' '+link(o['source'],'Outcome')+'</p>'
        entries+='</section>'
    watch=sorted([x for x in m['events'] if x['date']>=day[:7]],key=lambda x:x['date'])
    timeline=state.setdefault('estimates',{})
    for x in watch:
        key_id=x['id']
        if re.fullmatch('NCT[0-9]{8}',key_id):
            history_list=timeline.setdefault(key_id,[])
            if not history_list or history_list[-1]['month']!=x['date']:
                history_list.append(dict(month=x['date'],seen=day))
    revised=''.join('<p>'+link('https://clinicaltrials.gov/study/'+k,k)+' · '+' → '.join(h(v['month'])+' (seen '+h(v['seen'])+')' for v in changes)+'</p>' for k,changes in timeline.items() if len(changes)>1)
    entries=(entries or '<p>No prospective expectations have been published.</p>')+'<details><summary>Changes to estimated completion months</summary>'+(revised or 'No date changes observed since logging began.')+'</details>'
    page('readouts/','Readout ledger','Forecasts are dated before a readout. Outcome assessments are recorded separately.',(entries or '<p>No prospective expectations have been published.</p>')+'<h2>Registry watchlist</h2><p>Estimated primary completion months can change and are not forecast results dates.</p>'+''.join('<p>'+h(x['date'])+' · '+link(x['source'],x['name'])+'</p>' for x in watch))
    quarter=f'{now.year}-Q{(now.month-1)//3+1}'
    payload={'date':day,'records':[dict(id=k,asset=x['asset'],stage=x['stage'],status=x['status'],label=marks[k]['label'],baseline=bool(x['baseline']),reviewed=marks[k]['date'],evidence=marks[k]['source'] or x['source'],family=x['family']) for k,x in byid.items()],'cases':[{k:c[k] for k in ['pathway','old','new','grade','open','codes']}|{'id':i,'reviewed':not c.get('pending')} for i,c in cases.items()]}
    state['quarters'].setdefault(quarter,payload)
    write(history,js(state));write(site/history,js(state))
    if Path('data/atlas_literature.json').exists():write(site/'data/atlas_literature.json',js(cache))
    listing=''
    for tag,d in sorted(state['quarters'].items(),reverse=True):
        validate(re.fullmatch(r'\d{4}-Q[1-4]',tag),'Bad quarter')
        path='releases/'+tag+'/'
        write(site/path/'atlas.json',js(d))
        for typ in ['records','cases']:
            buf=io.StringIO();w=csv.writer(buf);keys=sorted(d[typ][0]);w.writerow(keys)
            for x in d[typ]:
                vals=[str(x[k] or '') if x[k] is not False else 'False' for k in keys]
                w.writerow(["'"+t if t.lstrip().startswith(('=','+','-','@')) else t for t in vals])
            write(site/path/(typ+'.csv'),'\ufeff'+buf.getvalue())
        listing+='<p>'+a('/'+path,tag+' · '+d['date'])+'</p>'
        n=sum(x['label']=='Verified' for x in d['records']);b=sum(x.get('baseline',x['label'].startswith('Baseline')) for x in d['records'])
        counts=collections.Counter(x['pathway'] for x in d['cases'])
        report=f'<h2>Evidence coverage</h2><p>{n} of {len(d["records"])} programs met the stage and status verification criteria. {b} were marked baseline. {sum(x["open"] for x in d["cases"])} of {len(d["cases"])} comparisons have no confirmed direct successor.</p><h2>Comparisons by pathway</h2>'+''.join(f'<p>{h(k)} · {v}</p>' for k,v in counts.most_common())
        report+='<p>These counts describe coverage, not failure rates. The first build in each quarter is retained.</p><nav>'+a('atlas.json','JSON')+a('records.csv','Programs CSV')+a('cases.csv','Comparisons CSV')+'</nav><p>Cite NeuroDrug Atlas, '+tag+' edition, '+d['date']+'. SHA-256 of JSON</p><code>'+hashlib.sha256(js(d).encode()).hexdigest()+'</code>'
        page(path,tag+' · Evidence report','Snapshot dated '+d['date']+'. Compare the evidence states before using the data.',report)
    page('releases/','Quarterly data and reports','Each edition preserves the first available snapshot of the quarter. Later corrections appear in the current directory.',listing)
    # Static navigation remains available even before the app loads.
    home=site/'index.html'
    markup='<noscript><h1>NeuroDrug Atlas</h1><p>Compare Alzheimer’s trial setbacks and subsequent design choices.</p>'+a('/evolution/','Therapeutic evolution')+' · '+a('/evidence/','Drug records')+' · '+a('/readouts/','Readouts')+'</noscript>'
    write(home,home.read_text().replace('</body>',markup+'</body>',1))
    # Build a read-only presentation layer. No changes to source decisions.
    m['evidenceMarks']=marks;m['deals']=deals;m['quality']=db['quality']
    m['metrics'].update(verified=len(verified),v2=sum(x['stage']=='Phase 2' for x in verified),v3=sum(x['stage']=='Phase 3' for x in verified),vpre=sum(x['stage']=='Preclinical' for x in verified))
    write(site/'data/master.json',js(m))
    # The homepage needs a fraction of master.json. Detailed tools still load the full file when opened.
    light={k:v for k,v in m.items() if k not in ('news','leads','safety','ci','pairs','land','feeds','coverage')}
    light['organizationMeta']={c['name']:{k:c.get(k) for k in ('classification','classification_status','country','listing','ticker','trial_count','source')} for c in db['companies']}
    light['sites']=[{k:x.get(k) for k in ('country','trial','name','source') if x.get(k)} for x in m['sites']]
    write(site/'data/home.json',json.dumps(light,ensure_ascii=False,separators=(',',':')))
    import therapy_build
    therapy_build.build(site,m,cases)
    urls.add(ROOT+"therapies/")
    xml=site/'sitemap.xml'
    entries=set(re.findall(r'<loc>(.*?)</loc>',xml.read_text()))|urls
    write(xml,'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+u+'</loc></url>' for u in sorted(entries))+'</urlset>')
    ET.parse(xml)
    print('Evidence views',len(cases),'cases,',len(verified),'verified programs,',sum(len(v) for v in pubs.values()),'publication links')
