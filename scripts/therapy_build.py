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
    return (HERE/'therapy.html').read_text().replace('/*PAYLOAD*/',content)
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
    src.write_text(text)
    home=site/'index.html'
    home.write_text(re.sub(r'edition\.js\?v=[a-f0-9]+','edition.js?v='+hashlib.sha256(src.read_bytes()).hexdigest()[:12],home.read_text()))
    print('Therapeutic Evolution Atlas',len(data['programs']),'programs,',len(data['cases']),'comparisons')
