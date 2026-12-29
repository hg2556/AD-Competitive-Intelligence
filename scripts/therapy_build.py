"""Read-only presentation layer for the existing credibility build."""
from pathlib import Path
import json,re,hashlib,html
HERE=Path(__file__).parent
BASE='https://neurodrugatlas.com/'
def prepare(master,cases):
    paths=json.loads((HERE/'therapy_paths.json').read_text())
    if len({p['key'] for p in paths})!=10:raise ValueError('Expected ten distinct pathways')
    for p in paths:
        if len(p['nodes'])!=5 or len(p['art'])!=5 or not p['history']:raise ValueError(p['key'])
        for row in p['history']:
            if not (len(row)==7 and row[3] in range(6) and row[6].startswith('https://')):raise ValueError('Invalid milestone')
    def maptext(s):
        return [p['key'] for p in paths if re.search(p['pattern'],s,re.I)]
    programs=[]
    for x in master['science']:
        if not re.fullmatch(r'[A-Za-z0-9-]+',x['id']):raise ValueError('Unsafe program ID')
        row={k:x.get(k) or '' for k in ('id','asset','company','stage','status','target','moa','modality','family','studyLinks')}
        row['marks']=master.get('evidenceMarks',{}).get(x['id'],{}).get('label','Unverified')
        row['groups']={}
        for field in ['target','moa','family']:
            for k in maptext(row[field]):
                row['groups'].setdefault(k,field)
        programs.append(row)
    if not programs or len({x['id'] for x in programs})!=len(programs):raise ValueError('Incomplete or duplicate inventory')
    comparisons=[]
    for i,x in cases.items():
        if not re.fullmatch('[A-Za-z0-9-]+',i):raise ValueError('Bad case ID')
        groups=x.get('categories') or maptext(x['pathway'])
        if not groups:
            groups=maptext(x['earlier']+' '+x['alternative'])
            for row in programs:
                if row['asset'].casefold() in (x['earlier'].split(';')[0].casefold(),x['alternative'].split(';')[0].casefold()):
                    groups+=list(row['groups'])
        comparisons.append(dict(x,id=i,groups=sorted(set(groups))))
    return dict(updated=master['updated'],paths=paths,programs=programs,cases=comparisons)
def render(data,preview=False):
    content=json.dumps(dict(data,preview=preview),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return (HERE/'therapy.html').read_text().split('<!-- HOME MODULE START -->',1)[0].replace('/*PAYLOAD*/',content)
def build(site,master,cases):
    data=prepare(master,cases)
    import evolution_sync
    evolution_sync.enrich(data,site)
    (site/'data'/'mechanism-members.json').write_text(json.dumps({z['key']:sorted(x['id'] for x in data['programs'] if x['groups'].get(z['key'])) for z in data['paths']}))
    dest=site/'therapies';dest.mkdir(exist_ok=True)
    (dest/'index.html').write_text(render(data))
    for folder,records in [('failures',data['cases']),('drugs',data['programs'])]:
        for row in records:
            if row.get('design'):continue
            path=site/folder/row['id']/'index.html'
            if not path.exists():continue
            links=' '.join('<a href="/therapies/#'+x['key']+'">'+html.escape(x['name'])+' →</a>' for x in data['paths'] if x['key'] in row['groups'])
            if not links:continue
            text=path.read_text()
            nav='<aside style="padding:14px;background:#edf5f1;margin:14px auto;max-width:1100px">Therapeutic Atlas · '+links+'</aside>'
            path.write_text(text.replace('</nav>','</nav>'+nav,1) if '</nav>' in text else text.replace('</main>',nav+'</main>',1))
    src=site/'edition.js';text=src.read_text()
    text=integrated(site,text,data)
    src.write_text(text)
    home=site/'index.html'
    home.write_text(re.sub(r'edition\.js\?v=[a-f0-9]+','edition.js?v='+hashlib.sha256(src.read_bytes()).hexdigest()[:12],home.read_text().replace('src="member.js"','src="member.js?v='+hashlib.sha256((site/'member.js').read_bytes()).hexdigest()[:12]+'"').replace('</head>','<style>.ndaFold{margin:15px 0}.ndaFold>summary{cursor:pointer;padding:18px;font-weight:600;border-bottom:1px solid #c8d7d2}.ndaFold[open]{padding-bottom:16px}@media(min-width:1251px){.hybrid #mast nav{gap:1vw}.hybrid #mast nav a{font-size:14px}.hybrid #mast #edActions button{padding-inline:5px}.hybrid #mast #edActions #atlasLogin{padding:8px}}</style></head>',1)))
    print('Therapeutic Evolution Atlas',len(data['programs']),'programs,',len(data['cases']),'comparisons')

def integrated(site,text,data):
    # Compile the existing standalone template into an isolated section of the main application.
    content=render(data)
    css=content.split('<style>',1)[1].split('</style>',1)[0].replace('body{',':host{display:block;')
    markup='<style>'+css+'</style><main>'+content.split('<main>',1)[1].split('<script>',1)[0]
    js=content.split('<script>',1)[1].split('</script>',1)[0]
    js=js.replace('document.getElementById','root.getElementById').replace("history.pushState(null,'','#'+D.paths[i].key)","history.replaceState(history.state,'','#atlas/therapies?path='+D.paths[i].key)").replace('window.onpopstate=()=>select(location.hash.slice(1));select(location.hash.slice(1));','select(key);')
    module="export function mount(host,key){const root=host.attachShadow({mode:'open'});root.innerHTML="+json.dumps(markup)+";"+js+"\n}"
    rev=hashlib.sha256(module.encode()).hexdigest()[:12]
    (site/'therapies'/'section.js').write_text(module)
    import evolution_sync
    cards=[]
    for i,p in enumerate(data['paths']):
        rows=[r for r in p['history'] if data['meta'][p['key']+r[6]]['score'] is None]
        last=max(p['history'],key=lambda r:r[0])
        cards.append(dict(key=p['key'],name=p['name'],q=p['q'],art=p['art'],quiz=rows,
          terms=list(evolution_sync.TERMS[p['key']])+[['amyloid','Aβ','Abeta'],['tau','MAPT'],['neuroinflammation','microglial'],['APOE'],['synaptic'],['mitochondrial'],['lysosome'],['insulin'],['blood-brain barrier'],['neurodegeneration']][i],
          latest=str(last[0])+' · '+last[1]))
    info=dict(paths=cards,programs=sorted([{k:x[k] for k in ['id','asset','target','groups','company','modality','moa','marks','status','stage']} for x in data['programs']],key=lambda x:x['asset'].casefold()),
       cases=[x for x in data['cases'] if not x.get('design') and re.fullmatch('[MS][0-9]+',x['id'])])
    info['signals']=signals(data['updated'])
    info['briefing']=homepage_briefing(json.loads((site/'data/feed.json').read_text()),data['updated'])
    filings=Path('data/filing_evidence.json')
    info['forms']={}
    if filings.exists():
        for r in json.loads(filings.read_text()).get('records',[]):
            for key in ('source','link'):
                if r.get(key) and r.get('form'):info['forms'][r[key]]=r['form']

    info['sync']=data['sync']
    info['degraded']=data['health']['degraded']
    if not info['cases']:raise ValueError('FITE source missing')
    icons=content[content.index('function icon(id)'):content.index('let p,step=')]
    jsHome=(HERE/'therapy.html').read_text().split('id="homeModule">',1)[1].split('</script>',1)[0].replace('/*ATLAS_ICON*/',icons).replace('/*DISCOVERY_DATA*/null',json.dumps(info,ensure_ascii=False))
    for marker,code in [('/*HOME_MODULE*/',jsHome),('SECTION_VERSION',rev)]:
        if text.count(marker)!=1:raise ValueError('Missing marker in edition.js: '+marker)
        text=text.replace(marker,code)
    return text

def signals(stamp):
    """Only day-resolved, source-linked observations in two full 30-day windows."""
    from datetime import date, timedelta
    import calendar
    end=date.fromisoformat(stamp[:10])
    def load(key,collection):
        try:return json.loads((Path('data')/(key+'.json')).read_text())[collection]
        except (KeyError,OSError,ValueError):return []
    rows=[]
    def add(day,title,url,kind,detail=''):
        try:
            if not day or not 0<=(end-date.fromisoformat(day)).days<60:return
        except (ValueError,TypeError):return
        if title and str(url).startswith('https://'):rows.append(dict(date=day,title=title,source=url,kind=kind,detail=detail))
    for t in load('clinical_trials','trials'):
        if 'alzheimer' in str(t.get('conditions','')).lower() or 'alzheimer' in str(t.get('title','')).lower():
            add(t.get('actual_start'),t.get('title'),t.get('source'),'Trial starts',' '.join(t.get('interventions',[])))
    for r in load('fda','records'):
        for sub in r.get('submissions',[]):
            raw=str(sub.get('submission_status_date') or '')
            if not re.fullmatch('[0-9]{8}',raw):continue
            link=next((x.get('url') for x in sub.get('application_docs',[]) if str(x.get('url')).startswith('https://')),None)
            add(raw[:4]+'-'+raw[4:6]+'-'+raw[6:],str(r.get('drug'))+' • FDA submission status '+str(sub.get('submission_status')),link,'Regulatory')
    for r in load('deal_intelligence','records'):
        cats=' '.join(r.get('categories') or [])
        kind='Financing' if re.search('financ|invest|fund',cats,re.I) else 'Deals'
        add(r.get('date'),r.get('title'),r.get('source'),kind)
    return rows


def homepage_briefing(feed, stamp):
    """Read-only selection from the unified feed. Scores are editorial heuristics, not verification."""
    from datetime import date, timedelta
    import calendar
    end=date.fromisoformat(stamp[:10])
    def day(v):
        try:return date.fromisoformat(v)
        except (ValueError,TypeError):return None
    def source(v):return isinstance(v,str) and v.startswith('https://')
    rules=[
        ('Clinical setback',r'failed to meet|did not meet|missed (?:its |the )?primary endpoint|futility|discontinu(?:es|ed|ation) (?:development|trial)|terminated (?:the |its )?(?:study|trial)|trial .*terminated',30,25,10,'Reassess target biology, dosing, population and endpoint; a setback alone does not establish why it failed.','Check full results and any development decision.'),
        ('Regulatory development',r'\b(?:FDA|EMA|MHRA|regulatory|approval|approved|authori[sz]ation|clinical hold|complete response letter)\b',25,25,9,'Could affect access, timing or competitive positioning; confirm the jurisdiction and scope.','Check the regulator or original company disclosure.'),
        ('Clinical results',r'\b(?:topline|top-line|primary endpoint|trial results|clinical results|phase [23].{0,65}(?:results|data)|efficacy results)\b',30,22,10,'May change the evidence for efficacy or safety; compare study design, population and endpoints.','Read numerical results, safety data and the next planned milestone.'),
        ('Transaction',r'\b(?:acquisition|acquires|merger|licens(?:e|ing)|partnership|collaboration)\b',15,25,8,'Could change asset ownership, financing or development responsibility.','Confirm economics, rights and closing conditions.'),
        ('Financing or strategy',r'\b(?:financing|restructuring|workforce reduction|strategic alternatives|offering|debt repayment)\b',10,23,7,'Could change development resources and runway; assess the reported terms.','Read the filing and assess funding and program plans.'),
        ('Scientific publication',r'.+',23,8,7,'Adds a research observation; study design and reproducibility determine how far it generalizes.','Read the study methods, results and limitations.'),
    ]
    candidates=[];seen=set()
    trust={'primary':20,'registry':16,'secondary':6}
    for r in feed.get('records',[]):
        d=day(r.get('date'));tier=r.get('tier');title=str(r.get('title') or '').strip()
        urls=[s for s in r.get('sources',[]) if source(s.get('url'))]
        if not d or not 0<=(end-d).days<=30 or not title or not urls or not r.get('relevant') or r.get('flagged') or tier not in trust:continue
        if re.search(r'market (?:report|forecast|outlook)|stock price|price target|(?<!\w)webinar|investor conference|analyst rating|year in review',title,re.I):continue
        # Registry status updates alone are not clinical results; quarterly filings alone are not material events.
        matched=None
        for cat,rx,science,commercial,novel,why,next_step in rules:
            if cat=='Scientific publication' and r.get('kind')!='Publication':continue
            if cat in ('Transaction','Financing or strategy') and r.get('kind') not in ('Company','Financial','Deal'):continue
            if cat!='Scientific publication' and r.get('kind')=='Publication':continue
            if cat=='Clinical results' and re.search(r'expected|anticipat|will report|plans to|upcoming|enrollment',title,re.I):continue
            if re.search(rx,title,re.I):
                matched=(cat,science,commercial,novel,why,next_step);break
        if not matched:continue
        cat,science,commercial,novel,why,next_step=matched
        if r.get('kind')=='Clinical trial':
            # Only explicitly stated status, never an inferred outcome.
            if cat!='Clinical setback':continue
            cat='Registry status update';why='The registry lists a terminated study; a registry status does not establish efficacy or the reason for termination.';next_step='Read the registry reason and any sponsor announcement.';science=16;commercial=10
        age=(end-d).days
        # Novelty is a specificity proxy, not proof of novelty or independence.
        score=science+commercial+trust[tier]+round(15*(30-age)/30)+novel
        key=tuple(r.get('event_key') or r.get('signature') or []) or re.sub(r'[^a-z0-9]','',title.lower())
        candidates.append((score,str(d),title,key,dict(title=title,date=str(d),category=cat,tier=tier,basis=r.get('basis') or 'Source date',source=urls[0]['url'],source_label=urls[0].get('label') or r.get('channel') or 'Source',company=r.get('company') or '',drugs=r.get('drugs',[]),why=why,next=next_step,score=score)))
    candidates.sort(key=lambda x:(x[4]['tier'] in ('primary','registry'),x[0],x[1],x[2]),reverse=True)
    selected=[]
    for _,_,_,k,r in candidates:
        if k in seen or r['source'] in seen:continue
        seen.add(k);seen.add(r['source']);selected.append(r)
    # Prefer primary or registry evidence; secondary-only reporting is clearly marked if selected.
    material=[r for r in selected if r['tier'] in ('primary','registry') and r['category']!='Scientific publication']
    secondary=[r for r in selected if r['category']!='Scientific publication']
    development=(material or secondary or [None])[0]
    catalysts=[];ids=set()
    for r in feed.get('guidance',[]):
        by=day(r.get('by'));d=day(r.get('date'))
        if by and d and d<=end<=by and (by-end).days<=180 and (end-d).days<=180 and source(r.get('source')) and re.search(r'(?:topline|top-line|results|readout)',r.get('title',''),re.I):
            catalysts.append(dict(title=r['title'],date=r.get('window') or str(by),sort=str(by),company=r.get('company',''),basis='Company guidance · not reconfirmed',source=r['source'],source_date=str(d)))
    catalysts.sort(key=lambda r:r['sort'])
    timeline=[dict(r,kind='Company guidance',precision='window',earliest=str(end),latest=r['sort']) for r in catalysts]
    catalysts=catalysts[:1]
    rows=[]
    for r in feed.get('calendar',[]):
        month=r.get('month') or '';d=day(r.get('day'));trial=r.get('trial')
        if not trial or not source(r.get('source')) or not r.get('drugs') or not {'Phase 2','Phase 3'}.intersection(r.get('phase',[])):continue
        if not month or month<str(end)[:7] or month>str(end.year+1)+'-'+str(end.month).zfill(2) or (d and d<end):continue
        if r.get('confirmed') or not str(r.get('kind','')).startswith('Estimated') or str(r.get('status','')).lower() not in ('recruiting','active, not recruiting','active not recruiting','not yet recruiting','enrolling by invitation'):continue
        if trial in ids:continue
        ids.add(trial)
        rows.append(dict(title=r['title'],date=str(d) if d else month,sort=str(d) if d else month+'-31',company=r.get('company',''),basis='Registry estimated primary completion · not readout',source=r['source'],phase=' / '.join(r['phase']),trial=trial))
    rows.sort(key=lambda r:(r['sort'],0 if 'Phase 3' in r['phase'] else 1,r['trial']))
    catalysts.extend(rows[:3-len(catalysts)])
    for r in rows:
        d=day(r['date'])
        if d:
            earliest=latest=d
        else:
            try:
                year,month=map(int,r['date'].split('-'))
                earliest=date(year,month,1);latest=date(year,month,calendar.monthrange(year,month)[1])
            except (ValueError,TypeError):continue
        if latest>=end and earliest<=end+timedelta(days=90):
            timeline.append(dict(r,kind='Clinical completion',precision='day' if d else 'month',earliest=str(earliest),latest=str(latest)))
    timeline=[r for r in timeline if day(r['earliest'])<=end+timedelta(days=90) and day(r['latest'])>=end]
    # Guidance is a window, not a point estimate. Keep its original deadline visible.
    def category(r):
        if r['category']=='Scientific publication':return 'Scientific'
        if r['category'] in ('Transaction','Financing or strategy'):return 'Commercial'
        return 'Clinical'
    developments=[dict(r,topic=category(r)) for r in sorted(selected,key=lambda r:(r['date'],r['score'],r['title']),reverse=True)]
    return dict(asof=str(end),development=development,catalysts=catalysts,eligible=len(selected),developments=developments,timeline=timeline)
