"""Source correction journal. Explicit rollback is compare-and-swap, not an approval."""
from datetime import datetime, timezone
import json
from pathlib import Path

FILENAME='data/program_correction_history.json'

def changes(before,after,headers):
    b={r[0]:r for r in before}
    out=[]
    for row in after:
        if row[0] not in b:
            out.append({'id':row[0],'added':dict(zip(headers,row))})
        else:
            for key,old,new in zip(headers,b[row[0]],row):
                if old!=new:out.append({'id':row[0],'field':key,'before':old,'after':new})
    return out

def load(root):
    p=root/FILENAME
    return json.loads(p.read_text()) if p.exists() else {'schema':1,'batches':[]}

def rollback(rows,headers,batch,approved):
    by={r[0]:r for r in rows}; cols={v:i for i,v in enumerate(headers)}
    applied=[]; skipped=[]
    for c in reversed(batch['changes']):
        pid=c['id']; row=by.get(pid)
        if row is None:continue
        if 'added' in c:
            # Retain additions rather than lose references or saved user selections.
            skipped.append(pid+': addition retained; archive only after dependency review')
            continue
        field=c['field']; i=cols[field]
        if (pid,field) in approved or row[i]!=c['after']:
            skipped.append(pid+' / '+field+': newer value or approved field retained')
            continue
        row[i]=c['before'];applied.append(c)
    return {'corrected':len(applied),'added':0,'status_fields':0,'skipped':skipped}

def batch(delta):
    return dict(at=datetime.now(timezone.utc).isoformat(),changes=delta)
