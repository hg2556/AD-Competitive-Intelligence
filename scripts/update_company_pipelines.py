"""Check each company's own site for changes. A page check never changes a program's stage."""
from ad_common import *
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"equity"))
from portfolio import pipeline_rows

class Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self,t,a):
        if t in ('script','style'): self.skip+=1
    def handle_endtag(self,t):
        if t in ('script','style') and self.skip: self.skip-=1
    def handle_data(self,d):
        if not self.skip and d.strip(): self.parts.append(' '.join(d.split()))

def target(c):
    """The configured pipeline page, or the configured official site when no pipeline page is known."""
    for field,label in (('pipeline_url','Page checked'),('source_page','Official site checked'),('homepage','Official site checked')):
        u=str(c.get(field) or '').strip()
        if u.startswith('https://') and not re.search(r'\.(?:pptx?|docx?|xlsx?|zip)$',u,re.I): return quote(u,safe=":/?&=%#+,;@~!$'()*[]"),label
    return None,None

def check(c,old,read_page):
    name=c['company']; url,label=target(c); key=uid(name,url); prev=old.get(key,{})
    if not url: return dict(id=key,company=name,source=None,status='No official page known'),None
    try:
        raw=read_page(url).decode('utf-8',errors='replace'); parser=Text(); parser.feed(raw); txt='\n'.join(parser.parts)
        if len(txt)<200: raise ValueError('Insufficient page text; JavaScript or access restriction possible')
        digest=uid(txt); terms=c.get('keywords',[]) or ['Alzheimer']; hits=[line[:400] for line in parser.parts if any(mentions(line,k) for k in terms)][:30]
        return dict(id=key,company=name,source=url,status=label+'; manual interpretation required',checked_at=NOW,content_hash=digest,changed_since_previous=bool(prev.get('content_hash') and prev['content_hash']!=digest),keyword_excerpts=hits,portfolio_rows=pipeline_rows(raw) if c.get('pipeline_url') and label=='Page checked' else []),None
    except Exception as e:
        # A configured alternate official page is a coverage recovery, not a substitute for a pipeline.
        result=dict(prev,id=key,company=name,source=url,status='Fetch failed; prior data retained',attempted_at=NOW)
        fallback=next((str(c.get(k) or '').strip() for k in ('source_page','homepage') if str(c.get(k) or '').startswith('https://') and str(c.get(k))!=url),None)
        if fallback and label=='Page checked':
            result['fallback_source']=fallback
            try:
                p=Text();p.feed(read_page(fallback).decode('utf-8',errors='replace'))
                if len(' '.join(p.parts))<200:raise ValueError('Insufficient fallback text')
                result.update(fallback_status='Official alternate checked; pipeline still unavailable',fallback_checked_at=NOW)
            except Exception:result['fallback_status']='Official alternate also unavailable'
        return result,dict(company=name,error=str(e))

def main(read_page=fetch):
    old={r['id']:r for r in read('company_pipeline_monitor.json')}
    companies=read('source_directory.json',required=True) if (DATA/'source_directory.json').exists() else config('company_sources.json',[])
    # One request at a time per host. Different hosts run side by side.
    hosts=defaultdict(list)
    for i,c in enumerate(companies): hosts[urlsplit(target(c)[0] or '').netloc].append(i)
    out={}
    def work(group):
        for i in group:
            out[i]=check(companies[i],old,read_page)
            if len(group)>1 and out[i][0]['source']: time.sleep(.5)
    with ThreadPoolExecutor(8) as pool: list(pool.map(work,hosts.values()))
    rows=[out[i][0] for i in range(len(companies))]; errors=[out[i][1] for i in range(len(companies)) if out[i][1]]
    write('company_pipeline_monitor.json',rows,errors=errors,note='Configured official pages only. A page change may be unrelated to Alzheimer’s disease.')
    print('Official pages',sum('checked;' in r['status'] for r in rows),'of',len(rows),'errors',len(errors))
if __name__=='__main__': main()
