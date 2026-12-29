"""Official company news screening. Run from repository root. Standard library only."""
import urllib.error, time, os, gzip, io, unicodedata
from datetime import timedelta
from urllib.parse import parse_qsl, urlencode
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
    p=urlsplit(u); return urlunsplit((p.scheme,p.netloc,p.path.rstrip('/') or '/',urlencode([(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]),''))
def allowed(u,base):
    a,b=urlsplit(u),urlsplit(base)
    return a.scheme in ('http','https') and a.hostname and b.hostname and a.hostname.removeprefix('www.')==b.hostname.removeprefix('www.') and not a.username and not a.password

def once(u):
    limit=12000000 if urlsplit(u).path.lower().endswith('.pdf') else LIMIT
    with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA}),timeout=15) as r:
        data=r.read(limit+1)
        if len(data)>limit: raise ValueError('Response exceeds size limit')
        return data,r.geturl()

def fetch(u):
    for attempt in range(2):
        try:return once(u)
        except urllib.error.HTTPError as exc:
            if attempt or exc.code not in (408,429,500,502,503,504):raise
            delay=exc.headers.get('Retry-After','2') if exc.headers else '2'
            if not delay.isdigit() or int(delay)>8:raise
            time.sleep(max(2,int(delay)))
        except (TimeoutError,urllib.error.URLError):
            if attempt:raise
            time.sleep(2)

def date(s):
    if not isinstance(s,str):return ""
    if not s:return ''
    try:return datetime.fromisoformat(s.replace('Z','+00:00')).date().isoformat()
    except ValueError:pass
    try:return parsedate_to_datetime(s).date().isoformat()
    except (ValueError,TypeError,OverflowError):pass
    for fmt in ('%B %d, %Y','%b %d, %Y','%Y-%m-%d','%d %B %Y','%d %b %Y','%Y.%m.%d','%Y/%m/%d'):
        try:return datetime.strptime(s.strip(),fmt).date().isoformat()
        except ValueError:pass
    # Normalize common press-release abbreviations, whitespace and Japanese/Chinese dates.
    t=re.sub(r'\bSept\.?\b','Sep',s.strip(),flags=re.I)
    t=re.sub(r'(?<=[A-Za-z])\.(?=\s+\d)','',t)
    for fmt in ('%b %d, %Y','%B %d, %Y','%Y年%m月%d日','%d %B %Y'):
        try:return datetime.strptime(t,fmt).date().isoformat()
        except ValueError:pass
    return ''

def restore_reviewed_dates(articles,recovery,asof):
    # Exact original URL match; never invent dates or overwrite a conflicting date.
    fixes={norm(u):d for u,d in recovery.get('publication_dates',{}).items()}
    changed=0
    for row in articles:
        d=fixes.get(norm(row.get('source','')))
        if d and date(d)==d and d<=asof and not date(row.get('published')):
            row.update(published=d,published_raw=d,date_status='Original company release dateline checked',date_evidence=row['source'])
            changed+=1
    return changed

class Page(HTMLParser):
    def __init__(self,raw):
        super().__init__(convert_charrefs=True); self.published=[];self.links=[]; self.feeds=[]; self.meta={}; self.text=[]; self.anchor=None; self.hidden=0; self.heading=False; self.head=[]; self.times=[]; self.structured=[]; self.in_json=False; self.json_parts=[]; self.feed(raw.decode('utf-8','replace'))
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t in ('script','style','noscript','nav','footer','header'):self.hidden+=1
        if t=='script' and a.get('type')=='application/ld+json':self.in_json=True;self.json_parts=[]
        if t=='a':self.anchor=[a.get('href',''),[]]
        if t=='link' and a.get('type','') in ('application/rss+xml','application/atom+xml'):self.feeds.append(a.get('href',''))
        if t=='meta':self.meta[a.get('property',a.get('name',a.get('itemprop','')))]=a.get('content','')
        if t=='time' and a.get('datetime'):
            self.times.append(a['datetime'])
            flags=(str(a.get('class',''))+' '+str(a.get('itemprop',''))).lower()
            if re.search('published|datepublished|pubdate',flags) and not re.search('updated|modified',flags):
                self.published.append(a['datetime'])
        if t=='h1':self.heading=True
    def handle_endtag(self,t):
        if t in ('script','style','noscript','nav','footer','header'):self.hidden=max(0,self.hidden-1)
        if t=='a' and self.anchor:self.links.append((self.anchor[0],clean(' '.join(self.anchor[1]))));self.anchor=None
        if t=='h1':self.heading=False
        if t=='script' and self.in_json:
            try:self.structured.append(json.loads(''.join(self.json_parts)))
            except ValueError:pass
            self.in_json=False
    def handle_data(self,s):
        if self.in_json:self.json_parts.append(s)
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

NEWS=re.compile(r'news[-_ /]?release|press[-_ /]?release|/news/|/media/|/announcement|/20\d\d[-/]|/newsroom/|/news_details/|/newsdtail/|/nyheter/|/news\.php\?.*(?:idx|no|id)=',re.I)
INDEX=re.compile(r'/(?:news|newsroom|media|press[-_ ]?releases|news[-_ ]?releases|news-events|investors|ir)(?:/|$)',re.I)
GENERIC={'alzheimer','alzheimer’s','alzheimer\'s','amyloid','tau','neurodegeneration','ad','mci'}
def folded(x):return unicodedata.normalize('NFKC',str(x)).replace('’',"'").casefold()
def matches(text,keys):
    return [k for k in keys if k and re.search(r'(?<!\w)'+re.escape(folded(k))+r'(?!\w)',folded(text))]
def json_articles(obj):
    if isinstance(obj,list):
        for x in obj:yield from json_articles(x)
    elif isinstance(obj,dict):
        types=obj.get('@type',[]);types=[types] if isinstance(types,str) else types
        if any(x in ('NewsArticle','Article','PressRelease','BlogPosting') for x in types):yield obj
        for k in ('@graph','mainEntity','mainEntityOfPage'):
            if k in obj:yield from json_articles(obj[k])
def published(page,body,url):
    meta={str(k).lower():v for k,v in page.meta.items()}
    for key in ('article:published_time','datepublished','og:published_time','publishdate','publication_date','citation_publication_date','dc.date.issued','parsely-pub-date'):
        if date(meta.get(key)):return date(meta[key])
    if len(set(page.published))==1 and date(page.published[0]):return date(page.published[0])
    if not NEWS.search(urlsplit(url).path):return ''
    # Prefer a dateline, not a generic year, modified date, or a scheduled event.
    # Location-prefixed company datelines, never infer from an URL or modified time.
    for part in page.text[:75]:
        dateline=re.match(r"^[A-ZÀ-Ý][\wÀ-ÿ .,()/&'’–-]{1,55}?,\s+((?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.? \d{1,2}, \d{4})\s*(?:[-–—]|\()",clean(part))
        if dateline and not re.search('scheduled|conference|updated|meeting|will be',part[:55],re.I):
            d=date(dateline[1].replace('.',''))
            if d:return d
    for part in page.text[:55]:
        t=clean(part)
        if not t or re.search(r'modified|updated|webcast|scheduled|copyright',t,re.I):continue
        if date(t) and len(t)<29:return date(t)
        m=re.match(r'^(?:Published[ :]+)?(20[0-9]{2})[年./-]([01]?[0-9])[月./-]([0-3]?[0-9])日?(?:$| [|–—])',t)
        if m:return date('%04d-%02d-%02d'%tuple(map(int,m.groups())))
    return ''

def collect(c):
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import source_routes as routes
    c=routes.apply(c)
    found={}
    documents=[]
    rendered=False
    name=c['company']; canonical=c.get('canonical_company') or name
    status={'company':name,'source':c.get('source_page') or c.get('rss') or c.get('pipeline_url') or next(iter(c.get('news_sources',[])),None),'attempts':[]}; records=[]; seen=set(); robots={}; cache={}; candidates={}; indexes=[]; done_indexes=set(); budget=48 if c.get('recovery_priority') else 36; start=time.monotonic()
    keywords=list(dict.fromkeys(c.get('keywords',[])+['Alzheimer','Alzheimer’s','Alzheimer disease','amyloid','tau']+c.get('candidate_keywords',[])))
    roots=[u for u in [c.get('source_page'),c.get('rss'),c.get('pipeline_url'),*c.get('news_sources',[])] if isinstance(u,str) and u.startswith('https://')]
    # Only configured organization hosts and their sibling subdomains discovered by explicit links.
    # No third-party news search or arbitrary external links.
    def host_ok(u):return any(allowed(u,r) for r in roots)
    blocked=set()
    def get(u):
        nonlocal budget
        if u in cache:return cache[u]
        if budget<=0 or time.monotonic()-start>110:raise ValueError('Company retrieval budget reached')
        if not host_ok(u) or not u.startswith('https://'):raise ValueError('Outside configured source hosts')
        p=urlsplit(u); origin=f'{p.scheme}://{p.netloc}'
        if origin in blocked:raise ValueError('Origin paused after robots access failure')
        if origin not in robots:
            rp=urllib.robotparser.RobotFileParser(); rp.set_url(origin+'/robots.txt')
            try:
                raw,final=fetch(origin+'/robots.txt'); rp.parse(raw.decode('utf-8','replace').splitlines())
            except urllib.error.HTTPError as e:
                if e.code==404:rp.allow_all=True
                else:blocked.add(origin);raise
            except Exception:blocked.add(origin);raise ValueError('robots.txt unavailable')
            robots[origin]=rp
        if not robots[origin].can_fetch(UA,u):raise ValueError('robots.txt disallows retrieval')
        budget-=1; raw,final=fetch(u)
        if not host_ok(final):raise ValueError('Redirect outside configured hosts')
        cache[u]=(raw,final);return raw,final
    def add(title,desc,link,dt,method,body='',date_basis='reported publication date'):
        if not title or not link or not host_ok(link):return
        link=norm(link)
        if link in seen:return
        keys=matches(title+' '+desc,keywords); bodykeys=matches(body,keywords)
        if not keys and not bodykeys:return
        seen.add(link); pub=date(dt)
        if pub and pub>NOW[:10]:pub='';date_basis='future date rejected'
        records.append(dict(id=hashlib.sha256((canonical+link).encode()).hexdigest()[:20],company=canonical,title=clean(title),published=pub,published_raw=dt,first_detected=NOW,matched_keywords=list(dict.fromkeys(keys+bodykeys)),source=link,review_status='Pending review',collection_method=method,date_status=date_basis if pub else 'unknown',summary=clean(desc)[:1000],relevance_basis='headline or description' if keys else 'article body only; review relevance',candidate_matches=matches(title+' '+desc+' '+body,c.get('candidate_keywords',[]))))
    def attempt(u,method,fn):
        try:
            raw,final=get(u); n=fn(raw,final);status['attempts'].append(dict(url=u,method=method,status='Success',items_retrieved=n));return True
        except Exception as e:status['attempts'].append(dict(url=u,method=method,status='Collection failed',error=str(e)[:300]));return False
    def parsefeed(raw,base):
        items=list(feed_items(raw))
        for t,d,l,dt in items:
            if l:add(t,d,urljoin(base,l),dt,'RSS/Atom')
        return sum(bool(t and l and host_ok(urljoin(base,l))) for t,d,l,dt in items)
    def queue(u,title='',hint=''):
        if host_ok(u) and u.startswith('https://') and not re.search(r'\.(pdf|jpg|png|zip|docx|mp4)(?:$|\?)',u,re.I):candidates.setdefault(norm(u),(title,hint))
    def index(raw,base):
        nonlocal rendered
        page=Page(raw); n=0
        if re.search(br'please prove that you are human|verify you are human|<title>[^<]*(?:access denied|just a moment)',raw,re.I):raise ValueError('human verification required')
        if len(page.links)<2 and b'<script' in raw and len(' '.join(page.text))<200:
            status['render_candidate']=True
            if not rendered and urlsplit(base).hostname in os.getenv('ATLAS_RENDER_HOSTS','').split(',') and not re.search(b'captcha|paywall|access denied|subscribe to read',raw,re.I):
                rendered=True
                page=Page(routes.render(raw,base,get))
        for kind,u in routes.discover(page.links,base,host_ok,c.get('candidate_keywords',[])+routes.rules.get(name,{}).get('terms',[])):
            if len(found)<45:found[u]=kind
        for obj in page.structured:
            for article in json_articles(obj):
                link=article.get('url')
                if isinstance(link,str) and article.get('headline') and link!=base:
                    target=urljoin(base,link)
                    queue(target,article['headline'],article.get('datePublished',''))
                    when=date(article.get('datePublished',''))
                    if when and when<=NOW[:10] and host_ok(target) and target.startswith('https://') and norm(target)!=norm(base) and len(str(article['headline']))>25:
                        status.setdefault('index_metadata',{})[norm(target)]=dict(title=clean(str(article['headline']))[:240],date=when,index=base)
        for f in page.feeds[:2]:
            u=urljoin(base,f)
            if f and host_ok(u):attempt(u,'discovered feed',parsefeed)
        for href,title in page.links:
            u=norm(urljoin(base,href)); path=urlsplit(u).path
            if not href or not host_ok(u) or u==norm(base):continue
            if (INDEX.search(path) or re.fullmatch(r'(?:press releases?|newsroom|news|investors?)',title,re.I)) and (len(title)<26 or re.fullmatch(r'.*/(?:news|newsroom|press[-_]releases|news[-_]releases|news-events|media)/?',path,re.I)):
                if u not in indexes and u not in done_indexes:indexes.append(u)
            elif (NEWS.search(path) or (re.search(r"news|press|media|investor",base,re.I) and len(title)>32 and len(path)>22 and not INDEX.fullmatch(path))) and (len(title)>20 or len(path.split('/')[-1])>30):queue(u,title);n+=1
        return n
    def sitemap(raw,base,depth=0):
        if raw.startswith(b'\x1f\x8b'):
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:raw=z.read(LIMIT+1)
            if len(raw)>LIMIT:raise ValueError('Expanded sitemap too large')
        root=ET.fromstring(raw)
        for el in root.iter():el.tag=el.tag.split('}')[-1]
        if root.tag=='sitemapindex' and depth<1:
            urls=[x.findtext('loc') for x in root.findall('sitemap')];urls=[u for u in urls if u and host_ok(u)]
            for u in sorted(urls,key=lambda u:not bool(NEWS.search(u)))[:3]:attempt(u,'child sitemap',lambda r,b:sitemap(r,b,depth+1))
            return len(urls)
        if root.tag!='urlset':return 0
        n=0
        for item in root.findall('url'):
            u=item.findtext('loc') or ''; path=urlsplit(u).path
            if NEWS.search(path) and len(path.split('/')[-1])>25:
                # lastmod is a prioritization hint, never a publication date.
                queue(u,'',item.findtext('lastmod') or '');n+=1
        return n
    # Recover from explicit article metadata on an official listing. Count only separately.
    for u in c.get('undated_urls',[]):queue(u,'', '')
    if c.get('rss'):attempt(c['rss'],'configured feed',parsefeed)
    indexes.extend([u for u in [c.get('source_page'),*c.get('news_sources',[])] if u])
    # A verified pipeline page can reveal a linked official news index; it is not a news article.
    if c.get('pipeline_url') and len(indexes)<3:indexes.append(c['pipeline_url'])
    if c.get('recovery_priority'):
        indexes=list(dict.fromkeys([*c.get('news_sources',[]),*indexes]))
    while indexes and len(done_indexes)<(8 if c.get('recovery_priority') else 5):
        u=indexes.pop(0)
        if u in done_indexes:continue
        done_indexes.add(u);attempt(u,'HTML index',index)
    def save_document(raw,url):
        doc=routes.document(raw,url)
        documents.append(doc)
        return len(doc['rows'])
    for kind,method,fn,count in [('feed','discovered feed',parsefeed,2),('news','HTML index',index,1),('pipeline','HTML index',index,1),('document','PDF review',save_document,2)]:
        tried={a['url'] for a in status['attempts']}
        for u in [v for v,k in found.items() if k==kind and v not in tried][:count]:
            if budget>10:attempt(u,method,fn)
    status['source_candidates']=found
    status['document_review']=documents
    if roots:
        # Prefer sitemap URLs advertised in robots.txt. Fall back to conventional sitemap.xml on an approved host.
        origins=list(dict.fromkeys(f'{urlsplit(u).scheme}://{urlsplit(u).netloc}' for u in roots))
        for origin in origins[:2]:
            rp=robots.get(origin); maps=(rp.site_maps() or []) if rp else []
            for u in (maps or [origin+'/sitemap.xml'])[:2]:
                if host_ok(u):attempt(u,'sitemap',sitemap)
    def priority(item):
        u,(title,hint)=item
        return (u in {norm(v) for v in c.get('undated_urls',[])},bool(matches(title+' '+u.replace('-',' '),keywords)),date(hint) or '',bool(title))
    for u,(title,hint) in sorted(candidates.items(),key=priority,reverse=True)[:24 if c.get('recovery_priority') else 18]:
        if budget<=0 or time.monotonic()-start>110:break
        def article(raw,final):
            p=Page(raw); j=next((a for o in p.structured for a in json_articles(o)),{}); t=j.get('headline') or p.meta.get('og:title') or clean(' '.join(p.head)) or title
            d=j.get('datePublished') or p.meta.get('article:published_time') or p.meta.get('datePublished') or ''
            # Do not use modified dates or generic time tags from other page elements.
            desc=j.get('description') or p.meta.get('og:description') or p.meta.get('description') or ''
            body=clean(j.get('articleBody') or ' '.join(p.text))[:15000]
            if not date(d):d=published(p,body,final)
            if not d:
                m=re.search(r'\b((?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.? \d{1,2}, \d{4})\s*\((?:GLOBE NEWSWIRE|BUSINESS WIRE|PR NEWSWIRE)\)',body[:700],re.I)
                if m:d=m.group(1).replace('.','')
            if not t or not date(d) or date(d)>NOW[:10] or (not j and len(body)<180):raise ValueError('Article identity/date not established')
            if not NEWS.search(urlsplit(final).path) and not j and not p.meta.get('article:published_time') and not re.search(r'press release|news release|globe newswire|business wire|pr newswire|globenewswire',body[:2000],re.I):raise ValueError('No article evidence')
            add(t,desc,final,d,'official HTML',body,'article publication metadata or visible dateline');return 1
        attempt(u,'article',article)
    # Keep verified article fetches distinct from date-stamped index leads.
    status['index_metadata']={k:v for k,v in list(status.get('index_metadata',{}).items())[:20] if k not in seen}
    status['items_retrieved']=sum(a.get('items_retrieved',0) for a in status['attempts'] if a['method'] in ('configured feed','discovered feed','article'))
    status['relevant_items']=len(records);status['candidate_links']=len(candidates);status['budget_remaining']=budget
    status['status']='Success' if status['items_retrieved']>0 else ('Manual review required' if not status['attempts'] else ('Empty feed' if any(a['status']=='Success' and 'feed' in a['method'] for a in status['attempts']) else 'No article/feed retrieval confirmed'))
    status['monitoring_state']=('relevant announcements' if records else 'parsed, no matching announcements' if status['items_retrieved'] else 'empty feed, needs confirmation' if status['status']=='Empty feed' else 'unconfigured' if not roots else 'retrieval unresolved')
    status['error_counts']={}
    for a in status['attempts']:
        if not a.get('error'):continue
        error=a['error'].split(':')[0]
        status['error_counts'][error]=status['error_counts'].get(error,0)+1
    status['successful_indexes']=[a['url'] for a in status['attempts'] if a['method']=='HTML index' and a.get('items_retrieved',0)>0]
    status['access_detail']=routes.access(' '.join(str(a.get('error','')) for a in status['attempts']))
    return status,records

def enrich(sources):
    # Read existing embedded curated data; no dependency on normalization step (which runs later).
    try:
        h=Path('index.html').read_text(); m=re.search(r'<script\b[^>]*\bid=["\']dataset["\'][^>]*>(.*?)</script>',h,re.S); sheet=json.loads(m[1])['AD Pipeline']; rows=[dict(zip(sheet['headers'],r)) for r in sheet['rows']]
    except Exception as e:print('Candidate keyword enrichment unavailable:',e);rows=[]
    alias={folded(c['company']):folded(c.get('canonical_company') or c['company']) for c in sources}
    for c in sources:
        key=folded(c.get('canonical_company') or c['company']); keys=set(c.get('candidate_keywords',[]))
        for r in rows:
            dev=[alias.get(folded(x.strip()),folded(x.strip())) for x in str(r.get('Developer / company','')).split(' / ')]
            if key not in dev:continue
            asset=str(r.get('Candidate / asset',''))
            for a in [re.sub(r'\([^)]*\)','',asset).strip(),*re.findall(r'\(([^)]*)\)',asset)]:
                if 4<=len(a)<=65 and folded(a) not in GENERIC and not re.search(r'undisclosed|unknown|not disclosed|placebo|program|platform',a,re.I):keys.add(a)
        c['candidate_keywords']=sorted(keys)
    return sources

def main():
    directory=Path('data/source_directory.json')
    sources=json.loads(directory.read_text())['records'] if directory.exists() else json.loads(Path('config/company_sources.json').read_text()); override_path=Path('config/unified_sources.json')
    if not directory.exists() and override_path.exists():
        overrides=json.loads(override_path.read_text()).get('company_source_overrides',{})
        for c in sources:
            for k,v in overrides.get(c.get('canonical_company') or c['company'],{}).items():
                if k in ('source_page','rss','news_sources','source_page_verification','rss_verification'):c[k]=v
    sources=enrich(sources); old=json.loads(PATH.read_text()) if PATH.exists() else {}; prev={r['id']:r for r in old.get('articles',[])}; existing={(r.get('company'),norm(r.get('source',''))) for r in prev.values()}; aliases={c['company']:c.get('canonical_company') or c['company'] for c in sources}; existing={(aliases.get(n,n),u) for n,u in existing}; statuses=[]; count=0
    backups=json.loads(Path('config/news_backups.json').read_text())
    previous={x['company']:x for x in old.get('source_status',[])}
    recovery=json.loads(Path('config/source_recovery.json').read_text()) if Path('config/source_recovery.json').exists() else {}
    restore_reviewed_dates(prev.values(),recovery,NOW[:10])
    undated={}
    for r in prev.values():
        if not date(r.get('published')) and r.get('source'):undated.setdefault(aliases.get(r.get('company'),r.get('company')),[]).append(r['source'])
    for c in sources:
        extra=backups.get(c['company'],[])
        for origin,event in recovery.get('related_sources',{}).items():
            if event.get('parent')==c['company'] and event.get('news') in c.get('news_sources',[]):
                extra=[event['news']]+extra
        c['undated_urls']=undated.get(c['company'],[])[:8]
        c['recovery_priority']=bool(previous.get(c['company']) and not previous[c['company']].get('items_retrieved'))
        roots=[x for x in [c.get('source_page'),c.get('rss'),c.get('pipeline_url'),*extra,*c.get('news_sources',[])] if x]
        good=[u for u in previous.get(c['company'],{}).get('successful_indexes',[]) if any(allowed(u,r) for r in roots)]
        candidates=list(dict.fromkeys(extra+good+c.get('news_sources',[])))
        misses=previous.get(c['company'],{}).get('consecutive_misses',0)
        if misses and candidates:
            shift=misses%len(candidates)
            candidates=candidates[shift:]+candidates[:shift]
        c['news_sources']=candidates
    history=Path("data/us_listing_history.json")
    if history.exists():
        scope=json.loads(history.read_text())
        sources.sort(key=lambda c:not scope.get(c["company"],[{"state":""}])[-1]["state"].startswith(("NASDAQ /","NYSE /")))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for st,rows in pool.map(collect,sources):
            prior=previous.get(st['company'],{})
            st['last_success_at']=NOW if st['items_retrieved'] else prior.get('last_success_at') or (old.get('last_checked') if prior.get('items_retrieved') else None)
            st['consecutive_misses']=0 if st['items_retrieved'] else 1+prior.get('consecutive_misses',0)
            if not st['successful_indexes']:st['successful_indexes']=prior.get('successful_indexes',[])
            statuses.append(st)
            for r in rows:
                key=(r['company'],r['source'])
                if key in existing or r['id'] in prev:
                    # Preserve discovery date; fill in newly established publication dates.
                    for oldrow in prev.values():
                        if (aliases.get(oldrow.get('company'),oldrow.get('company')),norm(oldrow.get('source','')))==key and not date(oldrow.get('published')) and date(r.get('published')):
                            oldrow.update({k:r[k] for k in ('published','published_raw','date_status')})
                    continue
                prev[r['id']]=r;existing.add(key);count+=1
    PATH.parent.mkdir(exist_ok=True); tmp=PATH.with_suffix('.tmp');tmp.write_text(json.dumps(dict(last_checked=NOW,total_articles=len(prev),new_articles=count,source_status=statuses,articles=list(prev.values()),coverage={"configured_entries":len(sources),"successful_sources":sum(x["status"]=="Success" for x in statuses),"sources_without_configuration":sum(not x["attempts"] for x in statuses),"sources_without_confirmed_retrieval":sum(x["status"] in ("No article/feed retrieval confirmed","Empty feed") for x in statuses)}),indent=2,ensure_ascii=False));tmp.replace(PATH); print(f'New company announcements: {count}; sources checked: {len(statuses)}')
def repair_dates():
    if not PATH.exists():raise ValueError('Company news dataset missing')
    p=Path('config/source_recovery.json')
    if not p.exists():return
    obj=json.loads(PATH.read_text())
    count=restore_reviewed_dates(obj['articles'],json.loads(p.read_text()),NOW[:10])
    if count:
        tmp=PATH.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n');tmp.replace(PATH)
    print('Original company release publication dates restored:',count)
if __name__=='__main__':
    import sys
    repair_dates() if '--repair-dates' in sys.argv else main()

