"""Extensions for the existing news and page collectors."""
import os,re,json,hashlib,tempfile,subprocess,sys
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from source_notes import extract,delta
def read(f,default=None):
    p=Path(f)
    return json.loads(p.read_text()) if p.exists() else default
rules=read('config/source_corrections.json',{})
def safe(u):
    try:
        p=urlsplit(u)
        return p.scheme=='https' and p.hostname and not p.username and not p.password and p.port in (None,443) and not re.search(r'[\s\\]',u)
    except ValueError:return False
def apply(c):
    r=rules.get(c['company'],{})
    if not r:return c
    c=c.copy()
    if r.get("retry_news"):
        c["recovery_priority"]=True
        c["news_sources"]=list(dict.fromkeys([u for u in [c.get("source_page"),c.get("homepage"),*(c.get("news_sources") or [])] if u and safe(u)]))
    if r.get('home') and not c.get('pipeline_url'):c['source_page']=r['home']
    for key,new in [('news_sources',r.get('news',[])),('pipeline_alternates',r.get('alternates',[])),('keywords',r.get('terms',[]))]:
        c[key]=list(dict.fromkeys(new+(c.get(key) or [])))
    if r.get('pipeline'):c['pipeline_url']=r['pipeline']
    if r.get('rss'):c['rss']=r['rss']
    return c
def discover(links,base,ok,terms):
    for href,title in links:
        u=urljoin(base,href).split('#')[0]
        if not safe(u) or not ok(u) or u.rstrip('/')==base.split('#')[0].rstrip('/'):continue
        t=title+' '+urlsplit(u).path
        if re.search(r'\.pdf$',urlsplit(u).path,re.I):
            if re.search('pipeline|presentation|investor|annual.report|파이프라인|管线|開発',t,re.I):yield 'document',u
        elif re.search(r'\b(rss|atom|feed)\b|\.xml$',t,re.I) and 'sitemap' not in t:yield 'feed',u
        elif re.search(r'新闻|보도자료|뉴스|pressemitteilungen|actualités|noticias|comunicados|ニュース',t,re.I):yield 'news',u
        elif re.search('pipeline|파이프라인|管线|開発品|cartera de productos',t,re.I):yield 'pipeline',u
        elif any(len(k)>4 and re.search(r'\d',k) and re.search(r'(?<!\w)'+re.escape(k)+r'(?!\w)',t,re.I) for k in terms):yield 'drug candidate',u

def document(raw,url):
    if not raw.startswith(b'%PDF-'):raise ValueError('Unexpected document format')
    with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
        f.write(raw);f.flush()
        rows=extract(f.name)
    return dict(url=url,sha256=hashlib.sha256(raw).hexdigest(),rows=rows)
def access(errors):
    for pattern,label in [('^402$|HTTP Error 402|paywall|subscriber.only','Possible subscription'),('^403$|HTTP Error 403|HTTP Error 401|robots|captcha|human verification','Restricted'),('^429$|HTTP Error 429','Rate limited'),('HTTP Error 404|^404$','Missing page'),('certificate','TLS error'),('timed out|timeout','Timeout'),('JavaScript','Rendering needed')]:
        if re.search(pattern,errors,re.I):return label
    return 'Unresolved'
def render(raw,base,get):
    # Opt-in only. Chromium has no direct network access. Route all approved reads via collector.
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(chromium_sandbox=True,args=['--disable-webrtc'])
        try:
            p=b.new_page(service_workers='block')
            def route(r):
                u=r.request.url
                try:
                    if r.request.method!='GET' or urlsplit(u).netloc!=urlsplit(base).netloc or not safe(u):return r.abort()
                    if u==base:return r.fulfill(body=raw,content_type='text/html',headers={'Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; frame-src 'none'; object-src 'none'"})
                    if r.request.resource_type not in ('script','xhr','fetch'):return r.abort()
                    body,_=get(u)
                    return r.fulfill(body=body,content_type='application/javascript' if r.request.resource_type=='script' else 'application/json')
                except Exception:return r.abort()
            p.route('**/*',route)
            p.goto(base,wait_until='domcontentloaded',timeout=9000)
            p.wait_for_timeout(1200)
            return p.content().encode()
        finally:b.close()
