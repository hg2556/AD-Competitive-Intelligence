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

def usable(raw,txt):
    if re.search(r'prove that you are human|verify you are human|<title>[^<]*(?:access denied|just a moment)',raw,re.I):raise ValueError('human verification required')
    if re.search(r'<title>[^<]*(?:GitLab|domain for sale|not found)',raw,re.I):raise ValueError('Unrelated destination')
    if len(txt)<200:raise ValueError('Insufficient page text; JavaScript or access restriction possible')
def qualified(raw,txt):
    return bool(re.search('pipeline|파이프라인|管线|開発品',txt,re.I) and re.search(r'phase\s*[1-3I]|pre.?clinical|임상|전임상|临床|第[一二三]',txt,re.I))
def check(c,old,read_page):
    name=c['company']; url,label=target(c); key=uid(name,url); prev=old.get(key,{}) or next((r for r in old.values() if r.get('company')==name),{})
    if not url: return dict(id=key,company=name,source=None,status='No official page known'),None
    attempts=[]
    alternatives=[u for u in c.get('pipeline_alternates',[]) if u and u.startswith('https://') and u!=url]
    for candidate in [url,*alternatives[:2]]:
        try:
            raw=read_page(candidate).decode('utf-8',errors='replace'); parser=Text(); parser.feed(raw); txt='\n'.join(parser.parts)
            usable(raw,txt)
            if candidate in c.get('discovered',[]) and not qualified(raw,txt):raise ValueError('No development-stage evidence')
            checked_label='Page checked' if candidate in c.get('discovered',[]) else ('Official site checked' if candidate==c.get('original_home') else label)
            digest=uid(txt); terms=c.get('keywords',[]) or ['Alzheimer']; hits=[line[:400] for line in parser.parts if any(mentions(line,k) for k in terms)][:30]
            attempts.append(dict(source=candidate,status='checked'))
            return dict(id=uid(name,candidate),company=name,source=candidate,status=checked_label+'; manual interpretation required',checked_at=NOW,content_hash=digest,changed_since_previous=bool(old.get(uid(name,candidate),{}).get('content_hash') and old[uid(name,candidate)]['content_hash']!=digest),keyword_excerpts=hits,portfolio_rows=pipeline_rows(raw) if checked_label=='Page checked' else [],attempts=attempts,configured_source=url),None
        except Exception as exc:attempts.append(dict(source=candidate,status='unavailable',error=str(exc)[:160]))
    try:
        raise ValueError(attempts[-1]['error'])
    except Exception as e:
        # A configured alternate official page is a coverage recovery, not a substitute for a pipeline.
        result=dict(prev,id=key,company=name,source=url,status='Fetch failed; prior data retained',attempted_at=NOW,attempts=attempts)
        fallback=next((str(c.get(k) or '').strip() for k in ('source_page','homepage') if str(c.get(k) or '').startswith('https://') and str(c.get(k))!=url),None)
        if fallback and label=='Page checked':
            result['fallback_source']=fallback
            try:
                p=Text();p.feed(read_page(fallback).decode('utf-8',errors='replace'))
                usable('', ' '.join(p.parts))
                result.update(fallback_status='Official alternate checked; pipeline still unavailable',fallback_checked_at=NOW)
            except Exception:result['fallback_status']='Official alternate also unavailable'
        return result,dict(company=name,error=str(e))

def main(read_page=fetch):
    old={r['id']:r for r in read('company_pipeline_monitor.json')}
    companies=read('source_directory.json',required=True) if (DATA/'source_directory.json').exists() else config('company_sources.json',[])
    import source_routes,json
    companies=[source_routes.apply(c) for c in companies]
    from urllib.parse import urljoin
    collected={x['company']:x for x in json.loads((DATA/'company_news.json').read_text())['source_status']}
    for c in companies:
        base=target(c)[0]
        if not base:continue
        v=collected.get(c['company'],{})
        # Reuse a successful robots-checked index. Avoid trusting unvisited links.
        visited={a['url'] for a in v.get('attempts',[]) if a.get('method')=='HTML index' and a.get('status')=='Success'}
        discovered=[u for u,k in v.get('source_candidates',{}).items() if k=='pipeline' and u in visited and source_routes.safe(u) and urlsplit(u).netloc==urlsplit(base).netloc and u.rstrip('/')!=base.rstrip('/') and urlsplit(u).path not in ('','/')]
        if discovered:
            c['discovered']=discovered
            if not c.get('pipeline_url'):
                c['pipeline_url']=discovered[0]
                c['pipeline_alternates']=[base]+discovered[1:2]
                c['original_home']=base
            else:c['pipeline_alternates']=list(dict.fromkeys(c.get('pipeline_alternates',[])+discovered))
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
