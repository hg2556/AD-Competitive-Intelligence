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
        groups=maptext(x['pathway'])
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
    dest=site/'therapies';dest.mkdir(exist_ok=True)
    (dest/'index.html').write_text(render(data))
    for folder,records in [('failures',data['cases']),('drugs',data['programs']),('evolution',[{'id':'','groups':[]}])]:
        for row in records:
            if row.get('design'):continue
            path=site/folder/row['id']/'index.html'
            if not path.exists():continue
            links=' '.join('<a href="/therapies/#'+x['key']+'">'+html.escape(x['name'])+' →</a>' for x in data['paths'] if x['key'] in row['groups'])
            if not links and folder=='drugs':continue
            text=path.read_text()
            nav='<aside style="padding:14px;background:#edf5f1;margin:14px auto;max-width:1100px"><a href="/therapies/">Therapeutic Evolution Atlas</a>　'+links+'</aside>'
            path.write_text(text.replace('</nav>','</nav>'+nav,1) if '</nav>' in text else text.replace('</main>',nav+'</main>',1))
    # Patch the generated asset only. Preserve the owner's full edition.js and bridge.
    src=site/'edition.js';text=src.read_text()
    anchor='<a href="therapies/">Therapeutic Evolution Atlas →</a>'
    for token,replacement in [
        ("'All pathways','<a href=\"evolution/", "'All pathways','"+anchor+"<a href=\"evolution/"),
        ("'All mechanisms',tool('Trial monitor')","'All mechanisms','"+anchor+"'+tool('Trial monitor')"),
        ("bars(data.science,'family',true)","'"+anchor+"'+bars(data.science,'family',true)")]:
        if token in text:text=text.replace(token,replacement,1)
        else:print('::warning::Check the Atlas navigation in edition.js')
    text=integrated(site,text,data)
    src.write_text(text)
    home=site/'index.html'
    home.write_text(re.sub(r'edition\.js\?v=[a-f0-9]+','edition.js?v='+hashlib.sha256(src.read_bytes()).hexdigest()[:12],home.read_text().replace('</head>','<style>@media(min-width:1251px){.hybrid #mast nav{gap:1vw}.hybrid #mast nav a{font-size:14px}.hybrid #mast #edActions button{padding-inline:5px}.hybrid #mast #edActions #atlasLogin{padding:8px}}</style></head>',1)))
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
    route="""if(i===6){
       site.innerHTML='<div id="atlasScience"><p>Opening the Atlas…</p></div>';
       const box=by('atlasScience'),key=params.get('path')||'amyloid';
       import('./therapies/section.js?v=VERSION').then(mod=>{if(box.isConnected){box.textContent='';mod.mount(box,key)}}).catch(()=>{if(box.isConnected)site.innerHTML='<a href="therapies/">Open the full Atlas →</a>'})
    }else if(i===0)home();""".replace('VERSION',rev)
    strip='<div id="ndaDiscover"></div>'
    import evolution_sync
    cards=[]
    for i,p in enumerate(data['paths']):
        rows=[r for r in p['history'] if data['meta'][p['key']+r[6]]['score'] is None]
        last=max(p['history'],key=lambda r:r[0])
        cards.append(dict(key=p['key'],name=p['name'],q=p['q'],art=p['art'],quiz=rows,
          terms=list(evolution_sync.TERMS[p['key']])+[['amyloid','Aβ','Abeta'],['tau','MAPT'],['neuroinflammation','microglial'],['APOE'],['synaptic'],['mitochondrial'],['lysosome'],['insulin'],['blood-brain barrier'],['neurodegeneration']][i],
          latest=str(last[0])+' · '+last[1]))
    info=dict(paths=cards,programs=sorted([{k:x[k] for k in ['id','asset','target','groups','company','modality','moa','marks','status','stage']} for x in data['programs']],key=lambda x:x['asset'].casefold()),
       cases=[x for x in data['cases'] if not x.get('design') and re.fullmatch('M[0-9]+',x['id'])])
    if not info['cases']:raise ValueError('FITE source missing')
    icons=content[content.index('function icon(id)'):content.index('let p,step=')]
    jsHome=(HERE/'therapy.html').read_text().split('id="homeModule">',1)[1].split('</script>',1)[0].replace('/*ATLAS_ICON*/',icons).replace('/*DISCOVERY_DATA*/null',json.dumps(info,ensure_ascii=False))
    text=text.replace('Why did Alzheimer’s<br>trials fall short?', 'How Alzheimer’s<br>therapies evolve').replace('Compare the evidence behind earlier setbacks with the design of today’s Alzheimer’s therapies.', 'Explore drug targets, learn why trials fell short and see what researchers are trying next.')
    if 'function home(){' not in text or 'const spot=site.querySelector' not in text:raise ValueError('Check homepage integration')
    text=text.replace('function home(){',jsHome+'\nfunction home(){',1).replace('const spot=site.querySelector',"""try{startDiscovery()}catch(error){console.error(error);by('ndaDiscover').innerHTML='<a href="#atlas/therapies">Explore mechanisms →</a>'}
 const spot=site.querySelector""",1)
    text=text.replace('href="therapies/"','href="#atlas/therapies"')
    for a,b in [
        ("'Intelligence','User Guide']","'Intelligence','User Guide','Therapeutic Atlas']"),
        ("'brief','guide']","'brief','guide','therapies']"),
        ("[0,3,1,2,4].map","[0,6,3,1,2,4].map"),
        ("[0,3,1,2,4,-2]","[0,6,3,1,2,4,-2]"),
        ('href="evolution/">Explore therapeutic evolution →','href="#atlas/therapies">Therapeutic Evolution Atlas →'),
        ('<div class="hMetrics">',strip+'<div class="hMetrics">'),
        ('if(i===0)home();',route)]:
        if a not in text:raise ValueError('Atlas navigation marker changed: '+a)
        text=text.replace(a,b,1)
    text=text.replace("'Companies','Evolution','Intelligence'","'Companies','FITE','Intelligence'")
    return text
