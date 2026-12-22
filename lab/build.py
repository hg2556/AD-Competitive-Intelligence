"""Run from repository root just before launch generates the public manifest."""
import json,re,shutil,hashlib
from pathlib import Path
from datetime import date
source=Path('lab')
site=Path('site')
out=site/'lab'
out.mkdir(exist_ok=True)
def read(path):return json.loads(path.read_text())
def load(key):return read(site/'data'/f'{key}.json')
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
m=load('master')
e=load('evidence_center')
a=load('evolution-audit')
f=load('briefing')
rows=m['science']
edition=(site/'edition.js').read_text()
cases=json.JSONDecoder().raw_decode(edition.split('const discovery=',1)[1].lstrip())[0]['cases']
def recent(item):
    try:return 0<=(date.fromisoformat(day)-date.fromisoformat(item['date'][:10])).days<7
    except (ValueError,TypeError,KeyError):return False
by={r['id']:r for r in rows}
if not rows or len(by)!=len(rows):raise ValueError('Check program IDs')
day=m['updated'][:10]
date.fromisoformat(day)
groups={r['id']:list(r['groups']) for r in a['classification']}
studies={x['nct_id']:x for x in load('clinical_trials')['trials']}
for k,v in e['studies'].items():studies.setdefault(k,{}).update(v)
fields='title sponsor company phase status reason enrollment endpoints results source actual_start primary_completion last_update'.split()
trials={}
for r in rows:
    r['paths']=groups.get(r['id'],[])
    r['ids']=sorted(set(re.findall(r'NCT\d{8}',str([r.get('studyLinks'),r.get('trials')]))))
    for n in r['ids']:
        trials[n]={k:studies.get(n,{}).get(k) for k in fields}
reviews=read(source/'reviews.json')
axes=['Human genetics','Human pathology','Preclinical replication','Brain exposure','Target engagement','Biomarkers','Clinical efficacy','Safety','Selection','Timing','Commercial decision','Lineage','Prediction']
for x in reviews:
    if (x['id'] not in by or x['axis'] not in axes or x['stance'] not in ['Supports','Challenges','Unresolved']
        or not all(str(x[k]).strip() for k in ('author','conflict','claim','reviewer','reference'))
        or not x['reference'].startswith('https://') or x.get('peer') and x['peer'] not in by
        or date.fromisoformat(x['date'])>date.fromisoformat(day)):raise ValueError('Invalid editorial record')
    if x['axis']=='Lineage' and (not x.get('peer') or x['peer']==x['id']):raise ValueError('Lineage needs a predecessor')
# Archive only changes, so previous records do not acquire future interpretations.
archive=Path('data/research-history.json')
history=read(archive) if archive.exists() else {}
if history and max(history)>m['updated']:raise ValueError('Archive newer than input')
last={}
for stamp in sorted(history):last.update(history[stamp])
snap={k:{**{j:r.get(j) for j in ['asset','company','stage','status','assessment','source','context','evidence','target','moa']},
         'studies':{n:trials[n]['status'] for n in r['ids']},
         'reviews':[x for x in reviews if x['id']==k],
         'guidance':[x for x in m['windows'] if x['company']==r['company']]} for k,r in by.items()}
delta={k:snap.get(k) for k in set(snap)|set(last) if snap.get(k)!=last.get(k)}
if delta or not history:history.setdefault(m['updated'],{}).update(delta)
write(archive,history)
write(site/'data/research-history.json',history)
write(out/'history.json',history)
write(out/'model.json',dict(updated=m['updated'],rows=rows,trials=trials,events=a['events'],reviews=reviews,axes=axes,
    pairs=m['pairs'],fite=e['fite'],gaps=e['gaps'],finance=m['finance'],deals=m['deals'],windows=m['windows'],
    cases=cases,feed=[x for x in f['records'] if recent(x)]))
for name in ['index.html','app.js','style.css','entry.js']:shutil.copy(source/name,out/name)
rev=hashlib.sha256((out/'app.js').read_bytes()+(out/'style.css').read_bytes()).hexdigest()[:12]
page=out/'index.html'
page.write_text(page.read_text().replace('?v=build','?v='+rev))
for p in [site/'index.html',*(site/'drugs').glob('AD-*/index.html')]:
    html=p.read_text()
    if '/lab/entry.js' not in html:
        if '</body>' not in html:raise ValueError(str(p))
        p.write_text(html.replace('</body>',f'<script defer src="/lab/entry.js?v={rev}"></script></body>',1))
print('Research lab',len(rows),'programs',len(trials),'linked IDs',len(delta),'changes',len(reviews),'editorial records')

import runpy
runpy.run_path('lab/validate.py',run_name='__main__')
runpy.run_path('lab/generate.py',run_name='__main__')
