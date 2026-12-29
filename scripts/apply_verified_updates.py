#!/usr/bin/env python3
"""Apply explicitly approved AD pipeline changes to the embedded curated dataset.
Default is dry run. No network calls, no inferred approvals. Run before derived builders.
"""
import argparse, hashlib, json, os, re, tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(os.environ.get('AD_ROOT',Path(__file__).resolve().parents[1]))
FIELDS={'Latest documented stage','Program status','Developer / company','Primary target / pathway','Mode of action (summary)','Modality (indicative)','Mechanism family','Update / clinical context','Next catalyst / notes','Developer listing status','Ticker / listing identifier','Stage/status source date','Stage evidence URL','Source classification','Review priority'}
STAGE_FIELDS={'Latest documented stage','Program status'}
PAT=re.compile(r'(<script\b[^>]*\bid=["\']dataset["\'][^>]*>)(.*?)(</script\s*>)',re.S|re.I)

def load(p):
    return json.loads(p.read_text(encoding='utf-8'))
def atomic(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.'+p.name+'.')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: f.write(s)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def iso(v):
    if not isinstance(v,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',v): raise ValueError('date must be YYYY-MM-DD')
    d=date.fromisoformat(v)
    if d>datetime.now(timezone.utc).date(): raise ValueError('future date: '+v)
    return d
def url(v):
    p=urlsplit(v) if isinstance(v,str) else None
    if not p or p.scheme!='https' or not p.hostname or p.username or p.password or any(c.isspace() for c in v): raise ValueError('HTTPS evidence URL required')
    return v
def text(v,label):
    if not isinstance(v,str) or not v.strip(): raise ValueError(label+' required')
    return v
def digest(r):
    return hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def dump(x): return json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n'

def run(root,apply=False):
    index=root/'index.html'; review=root/'config/pipeline_reviews.json'; ledger=root/'data/verified_update_history.json'
    h=index.read_text(encoding='utf-8'); matches=list(PAT.finditer(h))
    if len(matches)!=1: raise ValueError('Expected exactly one embedded dataset')
    m=matches[0]; dataset=json.loads(m[2]); sheet=dataset['AD Pipeline']; headers=sheet['headers']; rows=sheet['rows']
    if len(headers)!=len(set(headers)) or any(len(r)!=len(headers) for r in rows): raise ValueError('Invalid pipeline schema')
    col={k:i for i,k in enumerate(headers)}; byid={r[col['Program ID']]:r for r in rows}
    if len(byid)!=len(rows): raise ValueError('Duplicate program IDs')
    cfg=load(review)
    if cfg.get('schema_version')!=1 or not isinstance(cfg.get('reviews'),list): raise ValueError('Invalid review configuration')
    previous=load(ledger) if ledger.exists() else {'schema_version':1,'records':[]}
    if previous.get('schema_version')!=1 or not isinstance(previous.get('records'),list): raise ValueError('Invalid ledger')
    history=previous['records']; applied={r['review_id']:r for r in history}
    if len(applied)!=len(history): raise ValueError('Duplicate ledger review IDs')
    # Detect replacement by an older HTML file or undocumented edits of previously approved fields.
    latest={}
    for r in history:
        for field,value in r['after'].items(): latest[(r['program_id'],field)]=value
    for (pid,field),value in latest.items():
        if pid not in byid or field not in col or byid[pid][col[field]]!=value:
            raise ValueError(f'Approved-value drift: {pid} / {field}. Restore latest curated values before running.')
    seen=set(); plan=[]; skipped=0
    now=datetime.now(timezone.utc).isoformat()
    for r in cfg['reviews']:
        rid=text(r.get('review_id'),'review_id'); decision=r.get('decision')
        if rid in seen: raise ValueError('Duplicate review ID: '+rid)
        seen.add(rid)
        if decision not in ('pending','rejected','approved'): raise ValueError('Invalid decision: '+rid)
        if rid in applied:
            if digest(r)!=applied[rid]['review_hash']: raise ValueError('Applied review altered: '+rid+'; submit a new review ID')
            skipped+=1; continue
        if decision!='approved': skipped+=1; continue
        pid=text(r.get('program_id'),'program_id'); row=byid.get(pid)
        if row is None: raise ValueError('Unknown program: '+pid)
        if r.get('candidate')!=row[col['Candidate / asset']]: raise ValueError('Candidate mismatch: '+rid)
        reviewer=text(r.get('reviewer'),'reviewer'); reviewed=iso(r.get('reviewed_on')); rationale=text(r.get('rationale'),'rationale')
        evidence=r.get('evidence')
        if not isinstance(evidence,list) or not evidence: raise ValueError('Evidence required: '+rid)
        for e in evidence:
            url(e.get('url')); text(e.get('summary'),'evidence summary'); ed=iso(e.get('date'))
            if ed>reviewed: raise ValueError('Evidence postdates review: '+rid)
        changes=r.get('changes')
        if not isinstance(changes,dict) or not changes or not set(changes)<=FIELDS or not set(changes)<=set(col): raise ValueError('Invalid or forbidden fields: '+rid)
        before={}; after={}
        for field,change in changes.items():
            if not isinstance(change,dict) or set(change)!={'expected','new'}: raise ValueError('Expected/new required: '+rid)
            if row[col[field]]!=change['expected']: raise ValueError('Expected value conflict: '+rid+' / '+field)
            value=text(change['new'],field)
            if value==change['expected'] and field not in {'Stage/status source date','Stage evidence URL'}: raise ValueError('No-op change: '+rid+' / '+field)
            before[field]=change['expected']; after[field]=value
        if STAGE_FIELDS & after.keys():
            required={'Stage/status source date','Stage evidence URL'}
            if not required<=after.keys(): raise ValueError('Stage/status changes require dated source fields: '+rid)
            source_date=iso(after['Stage/status source date']); source_url=url(after['Stage evidence URL'])
            if not any(e['url']==source_url and iso(e['date'])==source_date for e in evidence): raise ValueError('Stage evidence not in cited evidence list: '+rid)
            old=before['Stage/status source date']
            if old:
                try: old_date=date.fromisoformat(str(old))
                except ValueError: old_date=None
                if old_date and source_date<old_date: raise ValueError('Older stage evidence: '+rid)
        if 'Stage evidence URL' in after: url(after['Stage evidence URL'])
        if 'Stage/status source date' in after: iso(after['Stage/status source date'])
        for field,value in after.items(): row[col[field]]=value
        plan.append(dict(review_id=rid,review_hash=digest(r),program_id=pid,candidate=r['candidate'],reviewer=reviewer,reviewed_on=r['reviewed_on'],rationale=rationale,evidence=evidence,before=before,after=after,applied_at=now))
    print(f'Approved changes to apply: {len(plan)}; skipped: {skipped}; previously applied: {len(history)}')
    for r in plan: print(r['review_id'],r['program_id'],', '.join(r['after']))
    if apply and plan:
        # Escape HTML script delimiters; leave all surrounding HTML byte-for-byte unchanged.
        payload=json.dumps(dataset,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
        new_html=h[:m.start(2)]+payload+h[m.end(2):]
        atomic(index,new_html)
        try: atomic(ledger,dump({'schema_version':1,'last_updated':now,'records':history+plan}))
        except Exception:
            atomic(index,h); raise
    elif apply and not ledger.exists(): atomic(ledger,dump({'schema_version':1,'last_updated':now,'records':[]}))
    print('Applied successfully.' if apply else 'Dry run: no files modified.')
    return plan

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--apply',action='store_true'); p.add_argument('--root',type=Path,default=ROOT); a=p.parse_args()
    try:
        # Sourced corrections first, so an approved review always has the last word.
        import curate_programs
        curate_programs.run(a.root,a.apply)
        run(a.root,a.apply)
    except Exception as e: p.exit(1,f'Approval validation failed: {e}\n')
