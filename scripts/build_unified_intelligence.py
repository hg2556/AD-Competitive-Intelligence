#!/usr/bin/env python3
"""Cross-source screening and reconciliation. No changes to curated or approved records."""
import argparse, hashlib, json, os, re, tempfile, time, urllib.error, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, urljoin
from html.parser import HTMLParser
from collections import defaultdict, Counter
import xml.etree.ElementTree as ET

ROOT = Path(os.getenv('AD_ROOT', Path(__file__).resolve().parents[1]))
AD = re.compile(r"\balzheimer\w*\b|\bamyloid[- ]?beta\b|\bAD dementia\b", re.I)
SIGNALS = {
    'discontinuation': r'\b(?:discontinu(?:e|es|ed|ing|ation)|stop(?:ped|ping)?\s+(?:further\s+)?development|deprioriti[sz](?:e|ed|ation)|halt(?:ed|ing)?\s+development)\b',
    'endpoint_failure': r'\b(?:did not|failed to)\s+(?:meet|achieve|reach|slow|reduce|show)\b|\b(?:miss(?:ed|es)|not met)\b.{0,60}\bendpoint\b|\bendpoint\b.{0,50}\b(?:not met|missed)\b|\b(?:drug|trial|study)\s+fails?\b|\bfutility\b',
    'safety': r'\b(?:clinical hold|dose[- ]limiting toxicity|unacceptable safety|safety concerns)\b',
    'clinical_progress': r'\b(?:first patient dosed|first participant dosed|initiated (?:a |the )?phase|positive topline|met (?:its |the )?primary endpoint|phase [123] results)\b',
    'regulatory': r'\b(?:FDA approval|approved by the FDA|EMA approval|complete response letter|IND clearance|fast track designation)\b',
    'corporate': r'\b(?:acquisition|acquir(?:e|es|ed)|merger|licensing|license agreement|partnership|collaboration)\b',
    'mechanistic': r'\b(?:target engagement|biomarker|tau PET|mechanism of action)\b',
}
FAIL = {'discontinuation','endpoint_failure','safety','registry_stop'}
def uid(*p): return hashlib.sha256(json.dumps(p,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:24]
def norm(s): return ' '.join(re.findall(r'[a-z0-9]+',str(s or '').casefold()))
def txt(s): return s if isinstance(s,str) else ''
def canonical(s):
    try:
        p=urlsplit(s)
        if p.scheme not in ('https','http') or not p.hostname or p.username or p.password:return ''
        return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip('/') or '/',urlencode(sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k not in ('fbclid','gclid'))),''))
    except (ValueError,TypeError):return ''
def iso(s):
    try:
        d=datetime.fromisoformat(s.replace('Z','+00:00'))
    except (ValueError,AttributeError):
        try:d=parsedate_to_datetime(s)
        except (ValueError,TypeError,OverflowError):return None
    return d.date().isoformat()
def save(p,o):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,t=tempfile.mkstemp(dir=p.parent,prefix='.'+p.name)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(o,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
        os.replace(t,p)
    finally:
        if os.path.exists(t):os.unlink(t)
def load(p):
    return json.loads(p.read_text())
def programs(root):
    h=(root/'index.html').read_text()
    m=re.search(r'<script\b[^>]*\bid=["\']dataset["\'][^>]*>(.*?)</script>',h,re.S)
    s=json.loads(m[1])['AD Pipeline']
    if any(len(r)!=len(s['headers']) for r in s['rows']):raise ValueError('Invalid curated row')
    p={r['Program ID']:r for r in (dict(zip(s['headers'],r)) for r in s['rows'])}
    if not p or len(p)!=len(s['rows']):raise ValueError('Duplicate/missing curated programs')
    return p
def alias_patterns(asset):
    s=txt(asset); a=[re.sub(r'\([^)]*\)','',s),*re.findall(r'\(([^)]*)\)',s)]
    for x in a:
        x=x.strip()
        if len(norm(x))<4 or re.search(r'unknown|undisclosed|not disclosed|placebo|platform|\bprogram\b',x,re.I):continue
        if re.fullmatch(r'[A-Za-z]{2,8}[- ]?\d{2,8}[A-Za-z]?',x):
            p=re.sub(r'[- ]','',x); p=re.sub(r'(?<=[A-Za-z])(?=\d)',r'[- ]?',p,count=1)
        else:p=re.escape(x)
        yield re.compile(r'(?<!\w)'+p+r'(?!\w)',re.I)

def fetch_feed(u):
    # One bounded retry for transient HTTP errors only; never bypass a publisher restriction.
    for attempt in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'ADIntelligenceResearch/1.0'}),timeout=15) as resp:
                return resp.read(2_000_001)
        except urllib.error.HTTPError as e:
            if attempt or e.code not in (408,429,500,502,503,504):raise
            delay=(e.headers.get('Retry-After','2') if e.headers else '2')
            if not delay.isdigit() or int(delay)>10:raise
            time.sleep(max(2,int(delay)))

def publisher_candidates(directory, original):
    """Use published same-origin RSS links; no invented URLs or access bypass."""
    if not directory or urlsplit(directory).scheme!='https' or urlsplit(directory).hostname!=urlsplit(original).hostname:return []
    class Links(HTMLParser):
        def __init__(self):super().__init__();self.urls=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs);u=urljoin(directory,a.get('href',''))
            p=urlsplit(u)
            if tag in ('a','link') and p.scheme=='https' and p.hostname==urlsplit(directory).hostname and re.search(r'/rss(?:/|$)|\.xml$',p.path,re.I) and 'biotech' in p.path.lower():self.urls.append(u)
    raw=fetch_feed(directory)
    if len(raw)>2_000_000:raise ValueError('Oversized directory')
    parser=Links();parser.feed(raw.decode('utf-8','replace'))
    return list(dict.fromkeys(parser.urls))[:3]

def collect_feeds(config, match, now):
    articles=[]; health=[]
    for f in config.get('secondary_feeds',[]):
        if not f.get('enabled'):continue
        item={'publisher':f['publisher'],'source':f['url'],'attempted_at':now,'attempts':[]}
        candidates=list(dict.fromkeys([f['url'],*f.get('alternates',[])]))[:3]
        # Discover only after configured publisher endpoints fail.
        for u in candidates+[None]:
            if u is None:
                try:
                    discovered=publisher_candidates(f.get('directory'),f['url'])
                    candidates2=[v for v in discovered if v not in candidates]
                except Exception as exc:
                    item['attempts'].append(dict(url=f.get('directory'),status='unavailable',error=str(exc)[:200]))
                    candidates2=[]
                # The normal parser below is used for any recovered endpoint.
                for v in candidates2:
                    recovered,recovery_health=collect_feeds({'secondary_feeds':[dict(publisher=f['publisher'],url=v,enabled=True)]},match,now)
                    result=recovery_health[0];item['attempts'].extend(result['attempts'])
                    if result['status']=='available':
                        articles.extend(recovered);item.update(status='available',source=v,items=result['items'],relevant=result['relevant'],fallback_used=True)
                        break
                break
            try:
                if not u.startswith('https://'):raise ValueError('HTTPS feed required')
                raw=fetch_feed(u)
                if len(raw)>2_000_000 or b'<!DOCTYPE' in raw.upper():raise ValueError('Unsafe or oversized feed')
                tree=ET.fromstring(raw)
                for el in tree.iter():el.tag=el.tag.split('}')[-1]
                if tree.tag not in ('rss','feed','RDF'):raise ValueError('Not RSS/Atom')
                entries=tree.findall('.//item')+tree.findall('.//entry')
                if not entries:raise ValueError('Empty publisher feed; no articles confirmed')
                hits=0
                for x in entries[:250]:
                    t=' '.join((x.findtext('title') or '').split())
                    if not t or not (AD.search(t) or match(t)):continue
                    link=next((e.get('href') or e.text for e in x.findall('link') if e.get('rel','alternate')=='alternate'),'')
                    if not canonical(link):continue
                    d=iso(x.findtext('pubDate') or x.findtext('published'))
                    articles.append(dict(title=t,source=link,published=d,publisher=f['publisher'],source_type='Secondary news',summary='',provenance='Public RSS headline; not verified'))
                    hits+=1
                item['attempts'].append(dict(url=u,status='available'))
                item.update(status='available',source=u,items=len(entries),relevant=hits,fallback_used=u!=f['url'])
                break
            except Exception as e:
                item['attempts'].append(dict(url=u,status='unavailable',error=str(e)[:200]))
                item.update(status='unavailable',error=str(e)[:200])
        if item.get('status')=='available':item.pop('error',None)
        health.append(item)
    return articles,health

def run(root, offline=False):
    root=Path(root); data=root/'data'; config=load(root/'config/unified_sources.json')
    now=datetime.now(timezone.utc).isoformat(); p=programs(root); health={}; inputs={}
    patterns={k:list(alias_patterns(v['Candidate / asset'])) for k,v in p.items()}
    def match(t):return sorted(k for k,rs in patterns.items() if any(r.search(t) for r in rs))
    ncts=defaultdict(set)
    for k,v in p.items():
        for n in re.findall(r'NCT\d{8}',txt(v.get('NCT IDs')),re.I):ncts[n.upper()].add(k)
    def read(name,key):
        try:
            o=load(data/name); r=o[key]
            if not isinstance(r,list) or not all(isinstance(x,dict) for x in r):raise ValueError('Invalid rows')
            inputs[name]=o; health[name]={'status':'available','count':len(r),'source_timestamp':o.get('last_updated') or o.get('last_checked')}
            return r
        except Exception as e:health[name]={'status':'unavailable','error':str(e)};return []
    previous=read('unified_intelligence.json','records')
    # Never replace a corrupted ledger; missing prior file is OK on first installation.
    if (data/'unified_intelligence.json').exists() and health['unified_intelligence.json']['status']!='available':raise ValueError('Invalid prior unified ledger')
    old={r['id']:r for r in previous}; events={}
    news=read('company_news.json','articles')
    # Persist source discovery into existing news view, without pretending editorial RSS is company PR.
    if health['company_news.json']['status']!='available':raise ValueError('Company news unavailable; existing outputs retained')
    recovery=load(root/'config/source_recovery.json') if (root/'config/source_recovery.json').exists() else {}
    from update_companies import restore_reviewed_dates
    corrections=restore_reviewed_dates(news,recovery,now[:10])
    if corrections:print('Original publication dates restored:',corrections)
    for f in config.get('secondary_feeds',[]):
        f['alternates']=recovery.get('secondary_feed_alternates',{}).get(f['publisher'],[])
        if f['publisher']=='Fierce Biotech':f['directory']=recovery.get('secondary_feed_directory')
    feed,feed_health=([],[]) if offline else collect_feeds(config,match,now)
    seen={canonical(x.get('source')):x for x in news if canonical(x.get('source'))}
    added=0
    for x in config.get('backfill',[])+feed:
        u=canonical(x.get('source'))
        if not u:continue
        if u in seen:
            if x.get('related_primary_source'):seen[u]['related_primary_source']=x['related_primary_source']
            # Preserve verified supplemental synopsis if the crawler only retrieved an incomplete headline.
            if x.get('provenance','').startswith('Manually source-checked'):
                seen[u].setdefault('unified_backfill_summary',x.get('summary',''))
                if not seen[u].get('published'):seen[u]['published']=x.get('published')
            continue
        ids=match(txt(x.get('title')))
        company=x.get('company') or (p[ids[0]]['Developer / company'] if len(ids)==1 else x.get('publisher'))
        row=dict(x,id=uid('news',u),company=company,first_detected=now,review_status='Pending review — secondary news' if x.get('source_type')=='Secondary news' else 'Pending review',matched_keywords=[],collection_method='Unified source backfill' if x in config.get('backfill',[]) else 'Public RSS',date_status='reported publication date' if x.get('published') else 'unknown')
        news.append(row);seen[u]=row;added+=1
    def add(kind,source,title,body='',company=None,date=None,scope='source',explicit=None,stale=False,identity=None,first=None,force=None,related_primary_source=None):
        u=canonical(source)
        if not u:return
        content=(txt(title)+' '+txt(body))[:16000]; allids=match(content)
        cats=set(force or [k for k,r in SIGNALS.items() if re.search(r,content,re.I)])
        if not cats:return
        if not (allids or explicit or AD.search(content) or kind in ('Company pipeline page','SEC filing','FDA record','Deal lead','Registry trial')):return
        # Same clause, a unique alias, and no competing alias in the full source are required for automated routing.
        # Explicit IDs are authoritative registry links only, not inferred from company names.
        for c in sorted(cats):
            rx=SIGNALS.get(c)
            local=set()
            if rx:
                for clause in re.split(r'(?<=[.!?;])\s+|\n+',content):
                    if re.search(rx,clause,re.I):local.update(match(clause))
            ids=sorted(explicit or []) if explicit is not None else (sorted(local) if len(local)==1 and len(allids)==1 else [])
            if len(ids)!=1:ids=[]
            # Generic page excerpts without a named asset are retained at company scope, never attributed by proximity.
            eid=uid(kind,u,identity or '',c)
            rec=dict(id=eid,title=title,source=source,source_type=kind,company=company,
                event_type=c,scope=scope,date=iso(date) if date else None,date_basis='Source publication/update date; not necessarily event date' if date else 'Undated evidence',
                first_detected=old.get(eid,{}).get('first_detected') or first or now,last_seen=now,
                possible_program_ids=ids,screened_program_ids=sorted(set(allids)|set(explicit or [])),
                excerpt=txt(body)[:1000],review_status='Pending scientific review',
                current_input=not stale,attribution='Unique same-clause candidate or linked registry ID; review' if ids else 'Unresolved asset; do not infer',
                priority='High' if c in FAIL else 'Review',related_primary_source=related_primary_source)
            events[eid]=rec
    for x in news:
        add(x.get('source_type') or 'Company announcement',x.get('source'),x.get('title'), ' '.join(txt(x.get(k)) for k in ('summary','unified_backfill_summary')),x.get('company'),x.get('published'),'announcement',first=x.get('first_detected'),related_primary_source=x.get('related_primary_source'))
    for x in read('company_pipeline_monitor.json','records'):
        for excerpt in x.get('keyword_excerpts',[]):
            if not isinstance(excerpt,str):continue
            # Source page timestamp is observation, not event/publication date.
            add('Company pipeline page',x.get('source'),str(x.get('company'))+' — pipeline-page signal',excerpt,x.get('company'),scope='pipeline observation',identity=uid(excerpt),stale='failed' in txt(x.get('status')).lower())
    for x in read('clinical_trials.json','trials'):
        n=x.get('nct_id'); ids=sorted(ncts.get(n,set())); status=x.get('status')
        if status in ('TERMINATED','WITHDRAWN','SUSPENDED') and (ids or AD.search(txt(x.get('title')))):
            add('Registry trial',x.get('source'),f'{n}: {status}',txt(x.get('why_stopped') or x.get('stop_reason')),x.get('company'),x.get('last_update'),'trial only',explicit=ids,force=['registry_stop'],identity=n)
    for x in read('pubmed.json','articles'):
        add('PubMed',x.get('source'),x.get('title'),txt(x.get('abstract')),date=x.get('date'),scope='publication')
    for x in read('fda.json','records'):
        for sub in x.get('submissions',[]):
            if sub.get('submission_status')!='AP':continue
            docs=sub.get('application_docs') or []
            u=next((d.get('url') for d in docs if canonical(d.get('url'))),None)
            add('FDA record',u,str(x.get('drug'))+' — FDA application submission approved',company=x.get('sponsor'),date=sub.get('submission_status_date'),scope='submission only',force=['regulatory'],identity=str(x.get('application_number'))+':'+str(sub.get('submission_number')),explicit=match(txt(x.get('drug'))))
    cutoff=(datetime.now(timezone.utc)-timedelta(days=90)).date().isoformat()
    for x in read('sec_filings.json','filings'):
        # Recent material filing forms are evidence inventory; no acquisition inferred from form alone.
        if x.get('form') in ('8-K','6-K') and (iso(x.get('date')) or '')>=cutoff:
            add('SEC filing',x.get('source'),str(x.get('company'))+' — '+str(x.get('form')),'',x.get('company'),x.get('date'),'filing only',force=['filing_review'])
    for x in read('deal_intelligence.json','records'):
        add('Deal lead',x.get('source'),x.get('title'),x.get('evidence_excerpt'),x.get('company'),x.get('date'),'transaction lead',force=['corporate'])
    for k,r in old.items():
        if k not in events:events[k]=dict(r,current_input=False,possible_program_ids=[pid for pid in r.get('possible_program_ids',[]) if pid in p],review_status='Historical lead; source currently absent or changed')
    # Link related asset/family records, NOT equivalence of underlying events or independent confirmation.
    groups=defaultdict(list)
    for r in events.values():
        if r['current_input'] and len(r['possible_program_ids'])==1:groups[(r['possible_program_ids'][0],r['event_type'])].append(r)
    cases=[]
    trials=inputs.get('clinical_trials.json',{}).get('trials',[])
    for (pid,kind),rr in sorted(groups.items()):
        asset=p[pid]; linked=[t for t in trials if pid in ncts.get(t.get('nct_id'),set())]
        active=[t['nct_id'] for t in linked if t.get('status') in ('RECRUITING','ACTIVE_NOT_RECRUITING','NOT_YET_RECRUITING','ENROLLING_BY_INVITATION')]
        notes=[]
        if kind=='discontinuation' and active:notes.append('Program discontinuation lead alongside active registry trial(s). Different scopes; verify both, do not overwrite trial status.')
        if kind=='discontinuation' and not re.search(r'discontinu|terminat|withdraw|inactive|halt',txt(asset.get('Program status')),re.I):notes.append('Curated program status may be outdated; human review required.')
        cases.append(dict(id=uid('case',pid,kind),program_id=pid,candidate=asset['Candidate / asset'],event_type=kind,curated_status=asset.get('Program status'),curated_stage=asset.get('Latest documented stage'),evidence_ids=[r['id'] for r in rr],distinct_source_urls=len({r['source'] for r in rr}),source_types=sorted({r['source_type'] for r in rr}),active_trial_ids=active,flags=notes,review_status='Pending scientific review; related leads, not confirmed same event'))
    # Company-level gaps are distinct from no activity.
    coverage=inputs['company_news.json'].get('coverage',{})
    out=dict(schema_version=1,last_updated=now,records=list(events.values()),cases=cases,source_health=health,feed_health=feed_health,company_news_coverage=coverage,metrics=dict(total_leads=len(events),current_leads=sum(r['current_input'] for r in events.values()),cases=len(cases),flagged_cases=sum(bool(c['flags']) for c in cases),backfilled_news=added,signal_counts=dict(Counter(r['event_type'] for r in events.values() if r['current_input']))),limitations='Screening only. Source clusters are related leads, not independent confirmations or verified failures. No change to curated stages or approved reviews; missing retrieval is unknown activity.')
    save(data/'unified_intelligence.json',out)
    no=inputs['company_news.json'];no.update(articles=news,total_articles=len(news),unified_added=added,unified_feed_health=feed_health)
    save(data/'company_news.json',no)
    print(f"Unified intelligence: {len(events)} leads; {len(cases)} asset cases; {added} news items added")
    return out

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--root',type=Path,default=ROOT);a.add_argument('--offline',action='store_true');args=a.parse_args();run(args.root,args.offline)
