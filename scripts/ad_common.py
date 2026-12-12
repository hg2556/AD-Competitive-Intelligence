"""Shared helpers for V5.1. No third-party dependencies."""
import json, re, os, hashlib, time, urllib.request, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
ROOT=Path(os.getenv('AD_ROOT',Path(__file__).resolve().parents[1])); DATA=ROOT/'data'; DATA.mkdir(parents=True,exist_ok=True)
NOW=datetime.now(timezone.utc).isoformat(); HEALTH={}
def read(name,key='records',required=False):
    try:
        obj=json.loads((DATA/name).read_text()); rows=obj[key]; assert isinstance(rows,list) and all(isinstance(r,dict) for r in rows)
        HEALTH[name]={'status':'available','count':len(rows),'source_date':obj.get('last_updated') or obj.get('last_checked')}; return rows
    except Exception as e:
        HEALTH[name]={'status':'unavailable','error':str(e)}
        if required: raise
        return []
def write(name,rows,**extra):
    p=DATA/name; tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(dict(last_updated=NOW,records=rows,**extra),ensure_ascii=False,indent=2,allow_nan=False)+'\n'); tmp.replace(p)
def sheet(name):
    h=(ROOT/'index.html').read_text(); m=re.search(r'<script\b[^>]*\bid=["\']dataset["\'][^>]*>(.*?)</script>',h,re.S); s=json.loads(m[1])[name]
    if any(len(r)!=len(s['headers']) for r in s['rows']): raise ValueError('Invalid row widths '+name)
    return [dict(zip(s['headers'],r)) for r in s['rows']]
def drugs(): return sheet('AD Pipeline')
def norm(x): return ' '.join(re.findall(r'[a-z0-9]+',str(x or '').lower()))
def uid(*x): return hashlib.sha256('|'.join(map(str,x)).encode()).hexdigest()[:24]
def ncts(x): return sorted(set(re.findall(r'NCT\d{8}',str(x or ''))))
def aliases(x):
    s=str(x or ''); return sorted({a.strip() for a in [re.sub(r'\([^)]*\)','',s),*re.findall(r'\(([^)]*)\)',s)] if len(norm(a))>=4 and norm(a) not in ('unknown','placebo','not verified')})
def mentions(text,alias): return bool(re.search(r'(?<!\w)'+re.escape(alias)+r'(?!\w)',str(text or ''),re.I))
def fetch(url,headers=None,limit=4000000):
    if not url.startswith('https://'): raise ValueError('HTTPS required')
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers or {'User-Agent':'ADIntelligenceResearch/1.0'}),timeout=25) as r:
                b=r.read(limit+1)
                if len(b)>limit: raise ValueError('Response exceeds size limit')
                return b
        except Exception:
            if attempt==2: raise
            time.sleep(2**attempt)
def config(name,default):
    p=ROOT/'config'/name
    return json.loads(p.read_text()) if p.exists() else default
