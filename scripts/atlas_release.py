"""Build sourced reader profiles and dated briefing, without updating the approval ledger."""
import json,re,html,datetime as dt,collections,hashlib
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
ROOT='https://neurodrugatlas.com/'
def read(key):return json.loads(Path('data',key+'.json').read_text())
def h(x):return html.escape(str(x or 'Not reported'))
def safe(x):
    try:return isinstance(x,str) and x.startswith('https://') and bool(urlsplit(x).hostname) and not re.search(r'\s',x)
    except ValueError:return False
def link(x,label='Source'):
    return f'<a rel="noopener noreferrer" href="{h(x)}">{h(label)} ↗</a>' if safe(x) else ''
def slug(x):
    return (re.sub('[^a-z0-9]+','-',x.lower()).strip('-')[:58] or 'entry')+'-'+hashlib.sha256(x.encode()).hexdigest()[:9]
def date(x):
    for fmt in ('%Y-%m-%d','%Y %b %d'):
        try:return dt.datetime.strptime(str(x),fmt).date().isoformat()
        except ValueError:pass
    return ''
def build(site,s,beacon):
    d=read('master'); stamp=d['updated'][:10]
    indexed=[];catalog=[];paths=set()
    trials={t['nct_id']:t for t in read('clinical_trials')['trials']}
    refs={t['nct_id']:t for t in read('registry_checks')['records']}
    review={r['pid']:r for r in read('review_desk')['rows'] if r.get('pid') and r['group']=='Programs'}
    pub=read('pubmed')['articles']
    from program_integrity import config, approved_info, index_eligible, comparisons_for
    regulatory=config(); comparisons=read('atlas_db')['comparisons']
    drug=d['science'];orgs=collections.defaultdict(list);mechs=collections.defaultdict(list)
    report=[];rows=[]
    sheet=json.loads(s.split('id="dataset" type="application/json">',1)[1].split('</script>',1)[0])['AD Pipeline']
    source_rows={r[0]:dict(zip(sheet['headers'],r)) for r in sheet['rows']}
    listings={r[0]:r[21] for r in sheet['rows']}
    assets=[(re.compile(r'(?<!\w)'+re.escape(x['asset'])+r'(?!\w)',re.I),x) for x in drug if len(x['asset'])>=4]
    def group(x):
        for pattern,label in [('discontinued','Discontinued'),('approved','Approved'),('in development|recruiting|trial ongoing','Active / reported ongoing'),('hold|paused','On hold'),('planned|not started','Planned'),('withdrawn','Withdrawn')]:
            if re.search(pattern,x,re.I):return label
        return 'Needs verification'
    def event(day,title,kind,url,extra='',**fields):
        day=date(day)
        if not day or day>stamp or not safe(url) or not title:return
        matches=bytrial.get(title[:11],[]) if kind=='Registry update' else [x for rx,x in assets if rx.search(title)]
        types=[{'Registry update':'Trial','FITE review':'FITE','Publication':'Publication','Deal':'Deal'}.get(kind,'Intelligence')]
        if matches:types.extend(['Drug','Mechanism','Company'])
        elif kind in ('Filing','Company news'):types.append('Company')
        fields.setdefault('families',[x['family'] for x in matches])
        fields.setdefault('stages',[x['stage'] for x in matches])
        for x in matches:
            phase=re.search(r'Phase [1-4](?:/[23])?',x['stage'],re.I)
            if phase:fields['stages'].append(phase[0])
        fields.update(types=types,states=[group(x['status']) for x in matches],listings=[listings.get(x['id']) for x in matches])
        rows.append(dict(date=day,title=' '.join(str(title).split())[:420],kind=kind,source=url,extra=str(extra or '')[:700],**fields))
    def page(group,key,title,fields,links,eligible=False,body='',tags=''):
        assert re.fullmatch('[a-zA-Z0-9_-]+',key)
        path=f'{group}/{key}/';folder=site/path
        if path in paths:raise ValueError(path)
        paths.add(path);folder.mkdir(parents=True,exist_ok=True)
        urls=list(dict.fromkeys(u for u in links if safe(u)))
        ok=bool(eligible and urls)
        if ok:indexed.append(path)
        summary=' · '.join(str(v) for _,v in fields if v)[:195]
        catalog.append(dict(group=group,name=title,path=path,summary=summary,tags=tags,indexed=ok))
        meta={'@context':'https://schema.org','@type':'WebPage','name':title,'url':ROOT+path,'description':summary,'isPartOf':{'@type':'WebSite','name':'NeuroDrug Atlas','url':ROOT},'citation':urls[:6]}
        table=''.join(f'<dt>{h(k)}</dt><dd>{h(v)}</dd>' for k,v in fields)
        source=' · '.join(link(u,'Evidence '+str(i+1)) for i,u in enumerate(urls[:10])) or 'No verified link available'
        (folder/'index.html').write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{h(title)} | NeuroDrug Atlas</title>
<meta name="description" content="{h(summary)}"><link rel="canonical" href="{ROOT+path}"><meta name="robots" content="{'index,follow' if ok else 'noindex,follow'}"><link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/reader.css">
<meta property="og:title" content="{h(title)}"><meta property="og:image" content="{ROOT}share.png"><script type="application/ld+json">{json.dumps(meta).replace('<',chr(92)+'u003c')}</script>{beacon}</head>
<body class="ndaProfile"><header><a href="/">NeuroDrug Atlas</a> / <a href="/#library">Research library</a></header><main>
<small>{group.upper()}　 /　 SNAPSHOT {stamp} UTC</small><h1>{h(title)}</h1>
<nav><a href="/#follow={path}">Follow in my account</a> <button onclick="window.print()">Print / Save PDF</button> <a href="/contact.html">Report an issue</a></nav>
<dl>{table}</dl>{body}<h2>Sources</h2>{source}<p>Automated snapshot. Confirm current status and attribution with original sources. A study status applies only to that study.</p>
<footer>NeuroDrug Atlas · {h(title)} · {stamp}<br>{ROOT+path}<br><a href="/methods.html">Methods</a> · <a href="/privacy.html">Privacy</a> · Research use only</footer></main></body></html>""")
    def related(a):
        return '<h2>Linked programs</h2>'+''.join(f'<p><a href="/drugs/{h(x["id"])}/">{h(x["asset"])}</a> · {h(x["stage"])} · {h(x["status"])}</p>' for x in a)
    def bars(items):
        counts=collections.Counter(items)
        return ''.join(f'<p>{h(k)} · {v}<br><meter max="{sum(counts.values())}" value="{v}"></meter></p>' for k,v in counts.most_common())
    bytrial=collections.defaultdict(list)
    for x in drug:
        for c in str(x['company']).split(' / '):orgs[c.strip().casefold()].append(x)
        mechs[x['family'] or 'Unclassified'].append(x)
        ids=sorted(set(re.findall(r'NCT\d{8}',str(x['studyLinks'])+' '+str(x['trials']))))
        for n in ids:bytrial[n].append(x)
        flags=list(x['issues'] or []); evidence=[]; trail=[]
        if x['baseline']:flags.insert(0,'Baseline status needs review')
        if not safe(x['source']):flags.append('Check primary source')
        for n in ids:
            t=trials.get(n,{})
            r=refs.get(n,{})
            status=r.get('status') or t.get('status')
            posted=r.get('posted') or t.get('last_update')
            if r.get('status') and t.get('status') and r['status']!=t['status']:flags.append(n+' · conflicting registry snapshots')
            if status in ('TERMINATED','WITHDRAWN','SUSPENDED'):flags.append(n+' · verify stop reason before assigning outcome')
            if not status:flags.append(n+' · link needs confirmation')
            if date(posted) and date(posted)>str(review.get(x['id'],{}).get('current',{}).get('Stage/status source date') or stamp):flags.append(n+' · newer registry posting')
            evidence.append('https://clinicaltrials.gov/study/'+n)
            trail.append(f'<p>{link(evidence[-1],n)} · {h(status)} · {h(posted)}<br>{h(r.get("reason") or "No stop reason recorded here")}</p>')
        flags=list(dict.fromkeys(str(i) for i in flags if i))
        if flags:report.append(dict(id=x['id'],asset=x['asset'],stage=x['stage'],flags=flags,source=x['source'],registry=evidence))
        reg=approved_info(x); event_info=regulatory['events'].get(x['id'])
        fields=[('Developer',x['company']),('Documented stage',x['stage']),('Program status',x['status']),('Target',x['target']),('Mechanism',x['moa']),('Modality',x['modality']),('Registry assessment',x['assessment']),('Review notes',' · '.join(flags) or 'No automated flags')]
        evidence_links=[x['source']]+evidence
        body='<h2>Registry evidence (individual studies)</h2>'+(''.join(trail) or 'No linked registry record')
        if reg:
            fields += [('US-approved treatment type',reg['category']),('Original US approval',reg['initial_us_approval']),('AD-specific regulatory milestone',reg['ad_indication_approval']),('Regulatory source checked',reg['source_checked'])]
            body += '<p>'+link(reg['source'],'FDA regulatory evidence')+' · '+h(reg['note'] or 'Dates reported only to supported precision.')+'</p>'
            evidence_links.insert(0,reg['source'])
        if event_info:
            body += '<h2>Documented clinical event</h2><p>'+h(event_info['date'])+' · '+h(event_info['description'])+' '+link(event_info['source'],'Sponsor announcement')+'</p>'
            evidence_links.append(event_info['source'])
        body += '<p>Database snapshot '+h(stamp)+' · Clinical source date(s) '+h(source_rows[x['id']].get('Stage/status source date'))+'. These dates are distinct from approval and event dates.</p>'
        matches=comparisons_for(x,comparisons)
        body += '<h2>What changed after failure?</h2>'
        if matches:
            for c in matches:
                body += '<p>'+link(ROOT+'failures/'+c['id']+'/',c['earlier']+' → '+c['later'])+' · '+h(c.get('uncertainty'))+'</p>'
        else:
            body += '<p>No direct comparison linked. Explore the therapeutic mechanisms and unresolved questions in <a href="/evolution/">Therapeutic Atlas</a>.</p>'
        body += '<p>Comparison explanations are hypotheses, not proof of causality or expert endorsements.</p>'
        page('drugs',x['id'],x['asset'],fields,evidence_links,index_eligible(x,flags,ids,reg,event_info),body,x['family']+' '+ ' '.join(x.get('aliases') or []))

    # One page per company. Other names of the same company forward to it.
    firms=read('atlas_db')['companies'];known={x['id']:x for x in drug};label={c['company']:c for c in d['companies']}
    from credibility import moved as redirect
    for c in firms:
        a=[known[i] for i in c['drugs'] if i in known];others=[m['name'] for m in c['members']]
        links=[label[n]['source'] for n in [c['name'],*others] if n in label]+[x['source'] for x in a]
        page('companies',slug(c['name']),c['name'],[('Country',c['country']),('Also listed as',', '.join(others) or 'No other names on record'),('Formerly',', '.join(r['former'] for r in c['former'])),('Alzheimer’s programs',str(len(a))),('Registered Alzheimer’s trials',str(c['trial_count']))],links,len(a)>=2 and any(map(safe,links)),bars([x['stage'] for x in a])+related(a))
        for other in others:
            if other in label and slug(other)!=slug(c['name']):redirect(site,'companies/'+slug(other)+'/','/companies/'+slug(c['name'])+'/',c['name'])
    for name,a in mechs.items():
        page('mechanisms',slug(name),name,[('Programs including historical',len(a)),('Status','A shared mechanism does not imply a class effect.')],[x['source'] for x in a],len(a)>2 and name!='Unclassified',bars([x['stage'] for x in a])+related(a))
    for n,t in trials.items():
        phase=', '.join(t.get('phase') or [])
        a=bytrial[n];extra=' '.join([t.get('company') or '',str(t.get('interventions'))]+[str(x['family'])+' '+str(x['asset']) for x in a])
        event(t.get('last_update'),n+' · '+str(t['status'])+' · '+t['title'],'Registry update',t['source'],extra,phase=phase,status=t['status'],families=[x['family'] for x in a],stages=[x['stage'] for x in a])
        page('trials',n,n+' · '+t['title'],[('Sponsor',t.get('company')),('Phase',phase),('Study status',t['status']),('Registry update',t.get('last_update')),('Interventions',', '.join(t.get('interventions') or [])),('Countries',', '.join(t.get('countries') or []))],[t['source']],bool(a and t.get('interventions') and phase and t.get('last_update')),related(a))
    for item in pub:
        event(item.get('date'),item['title'],'Publication',item['source'],item.get('journal'))
    for item in d['news']:
        c=item.get('channel','')
        event(item.get('date'),item['title'],'Filing' if c.startswith('SEC') else 'Syndicated headline' if c.startswith('Syndicated') else 'Publication' if c.startswith('Publication') else 'Company news',item['source'],item.get('company') if not c.startswith('Syndicated') else '')
    for x in d['deals']:event(x['date'],' · '.join(str(x.get(k) or '') for k in ('kind','buyer','seller','asset')),'Deal',x.get('source'),stage=x.get('stage'),dealType=x.get('kind'),scope=x.get('scope'))
    f=json.loads(s.split('id="dataset" type="application/json">',1)[1].split('</script>',1)[0])['MOA Failure Comparisons']['rows']
    moved=[]
    for r in f:
        moved.append((r[0],r[0],r[3]+' → '+r[8],str(r[1])+' · '+str(r[5])))
        event(r[16],r[3]+' → '+r[8],'FITE review',r[14],r[1],grade=r[17],stage=r[9],families=[r[1]])
    for r in read('evidence_center')['fite']:
        if r['decision']=='approved':
            moved.append((slug(r['id']),r['id'],r['from']+' → '+r['to'],str(r['difference'])))
    for old,ident,title,summary in moved:
        redirect(site,'comparisons/'+old+'/','/failures/'+ident+'/',title)
        catalog.append(dict(group='comparisons',name=title,path='failures/'+ident+'/',summary=summary[:195],tags='',indexed=True))
    # Additional hypotheses never promoted to reviewed comparisons.
    candidates=[];seen=set()
    for x in d['pairs']:
        k=(x['asset'],x['alternative'])
        if k in seen or k[0]==k[1]:continue
        seen.add(k)
        candidates.append(dict(left=k[0],right=k[1],target=x['targets'],design=x['mechanisms'],modality=x['modalities'],reason=x['reason'],evidence=x['studyLinks'],source=x['source'],difference=x['mechanisms'][0]!=x['mechanisms'][1],risk='Confirm direction, stop reason, population and endpoint. No causal link inferred.'))
    def dump(n,v):(site/'data'/n).write_text(json.dumps(v,ensure_ascii=False))
    dump('catalog.json',catalog)
    dump('audit.json',dict(programs=[dict(id=x["id"],family=x["family"],stage=x["stage"],status=group(x["status"]),asset=x["asset"]) for x in drug],flags=sorted(report,key=lambda r:-len(r['flags'])),pairs=candidates,coverage=d['coverage'],feeds=d['feeds'],warnings=read('platform')['health']['warnings'],updated=d['updated'],gaps=read('evidence_center')['gaps']))
    # Account emails read briefing.json. They use the same deduplicated items as the Intelligence page.
    feed=read('feed');first=min(r['date'] for r in feed['records']);listed={u['url'] for r in feed['records'] for u in r['sources'][:1]}
    rows[:]=[r for r in rows if r['kind'] not in ('Filing','Syndicated headline','Company news','Deal') or r['date']<first or r['source'] in listed]
    dump('briefing.json',dict(updated=d['updated'],records=sorted(rows,key=lambda r:r['date'],reverse=True)))
    folder=site/'library';folder.mkdir()
    links=[]
    for group in sorted(set(x['group'] for x in catalog)):
        links.append('<h2>'+group.title()+'</h2>')
        links.extend('<p><a href="/'+x['path']+'">'+h(x['name'])+'</a></p>' for x in catalog if x['group']==group)
    (folder/'index.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Research library | NeuroDrug Atlas</title><link rel="canonical" href="'+ROOT+'library/"><link rel="stylesheet" href="/reader.css">'+beacon+'</head><body class="ndaProfile"><header><a href="/">NeuroDrug Atlas</a></header><main><h1>Research library</h1><a href="/#library">Search all profiles, including provisional records →</a><p>Selected linked records. Each page includes a source and a print option. Confirm current status independently.</p>'+''.join(links)+'</main></body></html>')
    indexed.append('library/')
    xml=site/'sitemap.xml';xml.write_text(xml.read_text().replace('</urlset>',''.join('<url><loc>'+ROOT+p+'</loc></url>' for p in indexed)+'</urlset>'));ET.parse(xml)
    assert len(paths)==sum(x['group']!='comparisons' for x in catalog) and len(catalog)>len(trials) and len(rows)>0
    print('Reader pages',len(paths),'eligible',len(indexed),'programs flagged',len(report),'hypotheses',len(candidates))
