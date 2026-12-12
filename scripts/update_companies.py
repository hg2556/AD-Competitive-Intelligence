"""Official company news screening. Run from repository root. Standard library only."""
import urllib.error
import json, hashlib, re, html, urllib.request, urllib.robotparser, xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
NOW=datetime.now(timezone.utc).isoformat()
UA='ADIntelligencePlatform/1.0'
PATH=Path('data/company_news.json')
LIMIT=2_000_000

def clean(s): return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',s or '')).split())
def norm(u):
    p=urlsplit(u); return urlunsplit((p.scheme,p.netloc,p.path,p.query,''))
def allowed(u,base):
    a,b=urlsplit(u),urlsplit(base)
    return a.scheme in ('http','https') and a.hostname and b.hostname and a.hostname.removeprefix('www.')==b.hostname.removeprefix('www.') and not a.username and not a.password

def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA}),timeout=15) as r:
        data=r.read(LIMIT+1)
        if len(data)>LIMIT: raise ValueError('Response exceeds size limit')
        return data,r.geturl()

def date(s):
    if not s:return ''
    try:return datetime.fromisoformat(s.replace('Z','+00:00')).date().isoformat()
    except ValueError:pass
    try:return parsedate_to_datetime(s).date().isoformat()
    except (ValueError,TypeError,OverflowError):pass
    for fmt in ('%B %d, %Y','%b %d, %Y','%Y-%m-%d'):
        try:return datetime.strptime(s.strip(),fmt).date().isoformat()
        except ValueError:pass
    return ''

class Page(HTMLParser):
    def __init__(self,raw):
        super().__init__(convert_charrefs=True); self.links=[]; self.feeds=[]; self.meta={}; self.text=[]; self.anchor=None; self.hidden=0; self.heading=False; self.head=[]; self.times=[]; self.feed(raw.decode('utf-8','replace'))
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t in ('script','style','noscript','nav','footer','header'):self.hidden+=1
        if t=='a':self.anchor=[a.get('href',''),[]]
        if t=='link' and a.get('type','') in ('application/rss+xml','application/atom+xml'):self.feeds.append(a.get('href',''))
        if t=='meta':self.meta[a.get('property',a.get('name',a.get('itemprop','')))]=a.get('content','')
        if t=='time' and a.get('datetime'):self.times.append(a['datetime'])
        if t=='h1':self.heading=True
    def handle_endtag(self,t):
        if t in ('script','style','noscript','nav','footer','header'):self.hidden=max(0,self.hidden-1)
        if t=='a' and self.anchor:self.links.append((self.anchor[0],clean(' '.join(self.anchor[1]))));self.anchor=None
        if t=='h1':self.heading=False
    def handle_data(self,s):
        if not self.hidden:self.text.append(s)
        if self.anchor:self.anchor[1].append(s)
        if self.heading:self.head.append(s)

def feed_items(raw):
    root=ET.fromstring(raw)
    for el in root.iter():el.tag=el.tag.split('}')[-1]
    if root.tag not in ('rss','feed','RDF'):raise ValueError('Not an RSS/Atom feed')
    for i in root.findall('.//item')+root.findall('.//entry'):
        links=i.findall('link'); link=next((x.get('href') or x.text for x in links if x.get('rel','alternate')=='alternate'), '')
        yield clean(i.findtext('title')),clean(i.findtext('description') or i.findtext('summary') or i.findtext('content')),link or '',i.findtext('pubDate') or i.findtext('published') or ''

def collect(c):
    name=c['company']; canonical=c.get('canonical_company') or name
    status={'company':name,'source':c.get('source_page') or c.get('rss') or c.get('pipeline_url'),'attempts':[]}; records=[]; seen=set(); robots={}
    keywords=c.get('keywords',[])
    def get(u):
        p=urlsplit(u); origin=f'{p.scheme}://{p.netloc}'
        if origin not in robots:
            rp=urllib.robotparser.RobotFileParser(); rp.set_url(origin+'/robots.txt')
            try:
                raw,_=fetch(origin+'/robots.txt'); rp.parse(raw.decode('utf-8','replace').splitlines())
            except urllib.error.HTTPError as e:
                if e.code==404:rp.allow_all=True
                else:raise
            except Exception:raise ValueError('robots.txt unavailable')
            robots[origin]=rp
        if not robots[origin].can_fetch(UA,u):raise ValueError('robots.txt disallows retrieval')
        return fetch(u)
    def add(title,desc,link,dt,method):
        if not title or not link or urlsplit(link).scheme not in ('http','https'):return
        link=norm(link)
        if link in seen:return
        text=title+' '+desc
        keys=[k for k in keywords if isinstance(k,str) and k and re.search(r'(?<!\w)'+re.escape(k)+r'(?!\w)',text,re.I)]
        if not keys:return
        seen.add(link); records.append(dict(id=hashlib.sha256((canonical+link).encode()).hexdigest()[:20],company=canonical,title=title,published=date(dt),published_raw=dt,first_detected=NOW,matched_keywords=keys,source=link,review_status='Pending review',collection_method=method,date_status='reported publication date' if date(dt) else 'unknown',summary=desc[:1000]))
    def attempt(u,method,fn):
        try:
            raw,final=get(u); n=fn(raw,final);status['attempts'].append(dict(url=u,method=method,status='Success',items_retrieved=n));return True
        except Exception as e:status['attempts'].append(dict(url=u,method=method,status='Collection failed',error=str(e)[:300]));return False
    def parsefeed(raw,base):
        items=list(feed_items(raw))
        for t,d,l,dt in items:
            if l:add(t,d,urljoin(base,l),dt,'RSS/Atom')
        return len(items)
    if c.get('rss'):attempt(c['rss'],'configured feed',parsefeed)
    source=c.get('source_page')
    if source:
        def index(raw,base):
            page=Page(raw); candidates={}
            for f in page.feeds[:3]:
                u=urljoin(base,f)
                if f and allowed(u,base):attempt(u,'discovered feed',parsefeed)
            for href,title in page.links:
                u=norm(urljoin(base,href))
                if not href or not allowed(u,base) or u==norm(base):continue
                if re.search(r'news.release|press.release|/news/|/media/|/announcement|/20\d\d[-/]',urlsplit(u).path,re.I) and len(title)>25 and not re.search(r'^(view all|read more|all news)',title,re.I):candidates[u]=title
            # Only inspect article-like links; do not publish index or navigation text.
            for u,title in sorted(candidates.items(),key=lambda x:not any(k.casefold() in x[1].casefold() for k in keywords))[:12]:
                def article(raw,final):
                    if not allowed(final,base):raise ValueError('Article redirected outside source host')
                    p=Page(raw); t=p.meta.get('og:title') or clean(' '.join(p.head)) or title
                    d=p.meta.get('article:published_time') or p.meta.get('datePublished') or p.meta.get('date') or (p.times[0] if p.times else '')
                    desc=p.meta.get('og:description') or p.meta.get('description') or ''
                    # Headline/description only: avoids unrelated page boilerplate.
                    add(t,desc,final,d,'official HTML');return 1
                attempt(u,'article',article)
            return len(candidates)
        attempt(source,'HTML index',index)
    # Pipeline monitoring remains in update_company_pipelines.py; not news events.
    status['items_retrieved']=sum(a.get('items_retrieved',0) for a in status['attempts'] if a['method'] in ('configured feed','discovered feed','article'))
    status['relevant_items']=len(records)
    status['status']='Success' if any(a['status']=='Success' and a['method']!='HTML index' for a in status['attempts']) else ('Manual review required' if not status['attempts'] else 'No article/feed retrieval confirmed')
    return status,records

def main():
    sources=json.loads(Path('config/company_sources.json').read_text()); old=json.loads(PATH.read_text()) if PATH.exists() else {}; prev={r['id']:r for r in old.get('articles',[])}; existing={(r.get('company'),norm(r.get('source',''))) for r in prev.values()}; aliases={c['company']:c.get('canonical_company') or c['company'] for c in sources}; existing={(aliases.get(n,n),u) for n,u in existing}; statuses=[]; count=0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for st,rows in pool.map(collect,sources):
            statuses.append(st)
            for r in rows:
                key=(r['company'],r['source'])
                if key in existing or r['id'] in prev:continue
                prev[r['id']]=r;existing.add(key);count+=1
    PATH.parent.mkdir(exist_ok=True); tmp=PATH.with_suffix('.tmp');tmp.write_text(json.dumps(dict(last_checked=NOW,total_articles=len(prev),new_articles=count,source_status=statuses,articles=list(prev.values())),indent=2,ensure_ascii=False));tmp.replace(PATH); print(f'New company announcements: {count}; sources checked: {len(statuses)}')
if __name__=='__main__':main()
