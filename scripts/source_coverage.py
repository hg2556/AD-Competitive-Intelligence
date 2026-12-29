"""Prepare shared collection inputs, then reconcile actual retrieval outcomes."""
import argparse, json, os, re, time, urllib.request, urllib.robotparser, urllib.error
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote,urljoin,urlsplit,urlencode
from concurrent.futures import ThreadPoolExecutor
from update_companies import Page, UA
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'data'
def now():return datetime.now(timezone.utc).isoformat()
def read(file,default=None):
    path=ROOT/file
    if not path.exists() and default is not None:return default
    return json.loads(path.read_text(encoding='utf8'))
def save(name,obj):
    path=D/name
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    tmp.replace(path)
def host(url):
    try:
        p=urlsplit(url or '')
        if p.scheme=='https' and p.hostname and not p.username and not p.password and p.port in (443,None) and re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,}',p.hostname):
            return p.hostname.removeprefix('www.')
    except ValueError:pass
    return ''
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not host(newurl) or host(req.full_url)!=host(newurl):raise ValueError('Redirect requires source review')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def get(url):
    if not host(url):raise ValueError('Invalid HTTPS origin')
    with urllib.request.build_opener(Redirect).open(urllib.request.Request(url,headers={'User-Agent':UA+' (+https://github.com/hg2556/AD-Competitive-Intelligence)'}),timeout=8) as r:
        b=r.read(2000001)
        if len(b)>2000000:raise ValueError('Size limit')
        return b,r.geturl()
def links(raw,base):
    page=Page(raw);found=[]
    def add(kind,url):
        url=urljoin(base,url).split('#')[0]
        if host(url) and (kind,url) not in found:found.append((kind,url))
    for url in page.feeds:
        if url and 'comment' not in url.lower():add('rss',url)
    for url,label in page.links:
        if not url:continue
        for key,pattern in [('pipeline_url',r'(?:(?:our |product |clinical |research |development |r&d |drug |therapeutic |product development |research and development )?pipeline(?: overview| and research)?|research and pipeline|project portfolio|development portfolio|clinical development pipeline|research and development pipeline|研发管线|产品管线|研究管线|파이프라인)'),('source_page',r'(?:press releases?|news(?:room| and events| & events| releases)?|media center|新闻中心|新闻资讯|公司动态|新闻动态|뉴스|보도자료|공지사항|nyheter)'),('investor',r'investors?(?: relations)?')]:
            if re.fullmatch(pattern,label.strip(),re.I):add(key,url)
    return [dict(field=k,url=u,same_host=host(u)==host(base)) for k,u in found[:20]]
def inspect(site):
    try:
        robots=urllib.robotparser.RobotFileParser()
        try:robots.parse(get(urljoin(site,'/robots.txt'))[0].decode(errors='replace').splitlines())
        except urllib.error.HTTPError as e:
            if e.code!=404:raise
            robots.allow_all=True
        if not robots.can_fetch(UA,site):raise ValueError('Robots restriction')
        raw,base=get(site)
        found=links(raw,base)
        # A homepage may only link to Investor Relations. Follow at most one same-origin
        # investor page to find real newsroom/pipeline links rather than inventing a URL.
        if not any(x['field']=='pipeline_url' for x in found) or not any(x['field'] in ('rss','source_page') for x in found):
            candidate=next((x['url'] for x in found if x['field']=='investor' and host(x['url'])==host(base) and x['url']!=base),None)
            if candidate and robots.can_fetch(UA,candidate):
                try:
                    follow,origin=get(candidate)
                    if host(origin)==host(base):
                        combined={(x['field'],x['url']):x for x in [*found,*links(follow,origin)]}
                        found=list(combined.values())[:40]
                except Exception:pass
        return {'checked_at':now(),'links':found,'status':'checked'}
    except Exception as e:return {'status':'unavailable','error':str(e)[:140],'checked_at':now(),'links':[]}
def lookup(name):
    def api(**kw):
        url='https://www.wikidata.org/w/api.php?'+urlencode(dict(format='json',maxlag=5,**kw))
        for attempt in range(3):
            time.sleep(1 if not attempt else 5*2**(attempt-1))
            try:
                obj=json.loads(get(url)[0])
                if 'error' not in obj:return obj
                code=obj['error'].get('code','api error')
                if code!='maxlag' or attempt==2:raise ValueError(code)
            except urllib.error.HTTPError as e:
                if e.code not in (429,500,502,503,504) or attempt==2:raise
                delay=e.headers.get('Retry-After','')
                if delay.isdigit():
                    if int(delay)>60:raise
                    time.sleep(int(delay))
            except (urllib.error.URLError,TimeoutError):
                if attempt==2:raise
    result={'attempted_at':now(),'suggestions':[]}
    try:
        matches=api(action='wbsearchentities',search=name,language='en',limit=3)['search']
        ids=[x['id'] for x in matches if re.fullmatch('Q[0-9]+',x['id'])]
        if ids:
            entities=api(action='wbgetentities',ids='|'.join(ids),props='claims')['entities']
            for m in matches:
                for claim in entities.get(m['id'],{}).get('claims',{}).get('P856',[]):
                    url=claim['mainsnak'].get('datavalue',{}).get('value')
                    if isinstance(url,str) and host(url):result['suggestions'].append(dict(label=m.get('label'),url=url,evidence='https://www.wikidata.org/wiki/'+m['id']))
        result['status']='review' if result['suggestions'] else 'no match'
    except Exception as e:result.update(status='unavailable',error=str(e)[:120])
    if not result['suggestions']:
        # Independent reference search. Only queue article evidence for identity review.
        try:
            time.sleep(1)
            url='https://en.wikipedia.org/w/rest.php/v1/search/page?'+urlencode({'q':name+' pharmaceutical','limit':3})
            pages=json.loads(get(url)[0])['pages']
            from urllib.parse import quote
            result['reference_leads']=[dict(title=r['title'],evidence='https://en.wikipedia.org/wiki/'+quote(r['key'],safe='')) for r in pages if r.get('key') and r.get('title')]
            result['fallback_status']='review' if result['reference_leads'] else 'no match'
        except Exception as e:result.update(fallback_status='unavailable',fallback_error=str(e)[:100])
    return result
def prepare(offline):
    start=now();cfg=read('config/source_discovery.json');raw=read('config/company_sources.json')
    universe=read('data/company_universe.json')['records']
    if not raw or not universe:raise ValueError('Missing company inputs')
    aliases=dict(cfg['aliases']);reviews={}
    for r in cfg['reviews']:
        if r['decision'] not in ('approved','rejected') or not r.get('reviewer') or not host(r.get('evidence')):raise ValueError('Review requires reviewer, decision, HTTPS evidence')
        reviews[r['company']]=r
    companies={};names={}
    for x in raw:
        n=x['company'];k=aliases.get(n,x.get('canonical_company') or n);names[n]=k
        row=companies.setdefault(k,dict(x,company=k,canonical_company=k))
        for f in ('source_page','rss','pipeline_url'):
            if not row.get(f):row[f]=x.get(f)
        for f in ('keywords','candidate_keywords','news_sources'):row[f]=sorted(set(row.get(f,[])+x.get(f,[])))
    for x in universe:
        n=x['company'];names.setdefault(n,aliases.get(n,n))
    overrides=read('config/unified_sources.json',{}).get('company_source_overrides',{})
    sites={}
    for n in set(companies)|set(cfg['homepages'])|set(cfg['sources'])|set(reviews):
        rev=reviews.get(n,{})
        if rev.get('decision')=='rejected' and n not in companies:continue
        row=companies.setdefault(n,dict(company=n,canonical_company=n,keywords=['Alzheimer','amyloid','tau']))
        for obj in (overrides.get(n,{}),cfg['sources'].get(n,{}),rev.get('sources',{}) if rev.get('decision')=='approved' else {}):
            for f in ('rss','pipeline_url','source_page','news_sources'):
                if f in obj:
                    row[f]=list(dict.fromkeys(obj[f]+row.get(f,[]))) if f=='news_sources' else obj[f]
        site=(rev.get('homepage') if rev.get('decision')=='approved' else None) or cfg['homepages'].get(n)
        if not site:
            url=row.get('pipeline_url') or row.get('source_page') or row.get('rss')
            if url:site=urljoin(url,'/')
        if site:
            if not host(site):raise ValueError('Check homepage for '+n)
            sites[n]=site
        for url in [row.get('rss'),row.get('pipeline_url'),row.get('source_page'),*row.get('news_sources',[])]:
            if url and not host(url):raise ValueError('Check configured HTTPS source for '+n)
    recovery=read('config/source_recovery.json',{})
    for n,u in recovery.get('pipeline_sources',{}).items():
        if n in companies and reviews.get(n,{}).get('decision')!='rejected' and not companies[n].get('pipeline_url') and host(u):
            companies[n]['pipeline_url']=u
            companies[n]['pipeline_source_evidence']=u
            sites.setdefault(n,urljoin(u,'/'))
    for n,r in recovery.get('related_sources',{}).items():
        if n in companies and host(r.get('url')):companies[n]['related_source_evidence']=r
    for name,event in recovery.get('related_sources',{}).items():
        owner=companies.get(event.get('parent'))
        if not owner or reviews.get(name,{}).get('decision')=='rejected' or reviews.get(owner['company'],{}).get('decision')=='rejected':continue
        owner['candidate_keywords']=sorted(set(owner.get('candidate_keywords',[])+event.get('terms',[])))
        if event.get('news') and host(event['news']):
            owner['news_sources']=list(dict.fromkeys([event['news']]+owner.get('news_sources',[])))
    old=read('data/source_directory.json',{});cache=old.get('discovery',{});previous=old.get('website_candidates',{})
    if not offline:
        with ThreadPoolExecutor(max_workers=5) as pool:
            previous_coverage=read('data/source_coverage.json',{'records':[]})
            failed_homes={sites[r['company']] for r in previous_coverage['records'] if r['company'] in sites and (r.get('news_status') in ('failed','no items','unconfigured') or r.get('pipeline_status') in ('failed','unconfigured'))}
            now_ts=datetime.now(timezone.utc).timestamp()
            def due(site):
                try:return datetime.fromisoformat(cache[site]['checked_at']).timestamp()<now_ts-(2 if site in failed_homes or cache[site].get('status')!='checked' else 7)*86400
                except (ValueError,KeyError,TypeError):return True
            urls=sorted((site for site in set(sites.values()) if due(site)),key=lambda u:(u not in failed_homes,cache.get(u,{}).get('checked_at',''),u))[:60]
            print('Homepage rediscovery',len(urls),'of',len(set(sites.values())),'due')
            for site,res in zip(urls,pool.map(inspect,urls)):
                if res['status']=='unavailable':res['links']=cache.get(site,{}).get('links',[])
                cache[site]=res
    for n,site in sites.items():
        row=companies[n];more=row.get('news_sources',[]);row['homepage']=site
        for item in cache.get(site,{}).get('links',[]):
            f=item['field'];u=item['url']
            if host(u)!=host(site) and not (host(u).endswith('.'+host(site)) or host(site).endswith('.'+host(u))):continue
            if f=='pipeline_url' and row.get(f) and u!=row[f]:row['pipeline_alternates']=list(dict.fromkeys(row.get('pipeline_alternates',[])+[u]))
            if f in ('pipeline_url','rss','source_page') and not row.get(f):row[f]=u
            elif f in ('source_page','investor','rss') and u!=row.get('source_page') and u!=row.get('rss'):more.append(u)
        if site in cfg['homepages'].values() or n in reviews or row.get('pipeline_source_evidence'):more.append(site)
        if not row.get('source_page') and more:row['source_page']=more[0]
        more=[u for u in more if u!=row.get('source_page')]
        row['news_sources']=list(dict.fromkeys(more))
    active={names[x['company']] for x in universe if x.get('ongoing_trial_count')}
    unknown=(set(names.values())|set(companies))-set(sites)-set(reviews)
    # Reserve capacity for missing monitored companies without starving the broader discovery backlog.
    todo=sorted(unknown,key=lambda n:(previous.get(n,{}).get('attempted_at',''),n not in active,n))
    limit=min(30,max(0,int(cfg['website_lookups_per_run'])))
    priority=[n for n in todo if n in companies][:min(limit, max(1,limit//2))]
    todo=priority+[n for n in todo if n not in priority]
    if not offline:
        for n in todo[:limit]:
            res=lookup(n)
            if res['status']=='unavailable':res['suggestions']=previous.get(n,{}).get('suggestions',[])
            previous[n]=res
    save('source_directory.json',dict(started_at=start,last_updated=now(),records=[companies[n] for n in sorted(companies)],names=names,sites=sites,discovery=cache,website_candidates=previous,reviews=reviews,offline=offline))
    print('Directory:',len(companies),'canonical collector entries,',len(sites),'known roots,',len(unknown),'website gaps')
def report(offline):
    src=read('data/source_directory.json');news=read('data/company_news.json');pipe=read('data/company_pipeline_monitor.json')
    uni=read('data/company_universe.json');names=src['names']
    def key(n):return names.get(n,n)
    cfg={x['company']:x for x in src['records']}
    ns={key(x['company']):x for x in news['source_status']};ps={key(x['company']):x for x in pipe['records']}
    objs={key(x['company']):x for x in uni['records']}
    old=read('data/source_coverage.json',{'records':[]});prior={r['company']:r for r in old['records']}
    fresh=lambda d,k:bool(not offline and (d.get(k) or '')>=src['started_at'])
    nf=fresh(news,'last_checked');pf=fresh(pipe,'last_updated')
    if not offline and (not nf or not pf):raise ValueError('Collector snapshot stale. Prior published report retained.')
    rows=[];queue=[]
    for n in sorted(set(objs)|set(cfg)):
        c=cfg.get(n,{});x=objs.get(n,{});a=ns.get(n,{});b=ps.get(n,{})
        site=src['sites'].get(n);scan=src['discovery'].get(site,{})
        has=bool(c.get('source_page') or c.get('rss') or c.get('news_sources') or c.get('pipeline_url'))
        newsstate='unconfigured' if not has else 'unchecked' if not nf or not a else 'retrieved' if a.get('items_retrieved',0)>0 else 'no items' if a.get('status') in ('Success','Empty feed') else 'failed'
        pipestate='unconfigured' if not c.get('pipeline_url') else 'unchecked' if not pf or not b else 'checked' if b.get('status','').startswith('Page checked') else 'failed'
        before=prior.get(n,{});issues=[]
        if newsstate!='retrieved':issues.append('News '+newsstate)
        if pipestate!='checked':issues.append('Pipeline '+pipestate)
        if scan.get('status')=='unavailable':issues.append('Homepage unavailable')
        external=[l for l in scan.get('links',[]) if not l['same_host']]
        if external:issues.append('Review linked domains')
        if x.get('parent_company'):issues.append('Check parent coverage')
        if len([k for k,v in names.items() if v==n])>1:issues.append('Check aliases')
        r=dict(company=n,collector_entry=n in cfg,classification=x.get('classification'),listing=x.get('listing_status'),ticker=x.get('ticker'),parent=x.get('parent_company'),ongoing_trials=x.get('ongoing_trial_count'),aliases=[k for k,v in names.items() if v==n and k!=n],homepage=site,news_status=newsstate,pipeline_status=pipestate,relevant_news=a.get('relevant_items') if nf else None,issues=issues,review=src['reviews'].get(n,{}).get('decision'),news_failures=(before.get('news_failures',0)+1 if newsstate=='failed' else 0),last_news_success=news.get('last_checked') if newsstate=='retrieved' else before.get('last_news_success'),source_links={k:c.get(k) for k in ('source_page','rss','news_sources','pipeline_url')},related_source_evidence=c.get('related_source_evidence'))
        rows.append(r)
        if issues:queue.append(dict(r,external_links=external,website_lookup=src['website_candidates'].get(n),errors=[t.get('error') for t in a.get('attempts',[]) if t.get('error')][:3]))
    queue.sort(key=lambda r:(not r['collector_entry'],not r['ongoing_trials'],-r['news_failures'],r['company']))
    metrics=dict(organizations=len(rows),collector_entries=len(cfg),news_retrieved=sum(r['news_status']=='retrieved' for r in rows),pipeline_checked=sum(r['pipeline_status']=='checked' for r in rows),review_rows=len(queue))
    if len(rows)<len(cfg) or not rows:raise ValueError('Incomplete coverage report')
    save('source_review_queue.json',dict(last_updated=now(),records=queue))
    from collections import Counter
    metrics['configured_news']=sum(r['collector_entry'] and r['news_status']!='unconfigured' for r in rows)
    metrics['target_percent']=95
    metrics['configured_percent']=round(100*metrics['configured_news']/len(cfg),1)
    metrics['news_percent']=round(100*metrics['news_retrieved']/len(cfg),1)
    metrics['target_count']=(95*len(cfg)+99)//100
    metrics['additional_successes_needed']=max(0,metrics['target_count']-metrics['news_retrieved'])
    metrics['lookup_history']=dict(Counter(x['status'] for x in src['website_candidates'].values()))
    metrics['fallback_history']=dict(Counter(x.get('fallback_status','not run') for x in src['website_candidates'].values()))
    print(metrics)
    save('source_coverage.json',dict(last_updated=now(),metrics=metrics,records=rows,registry_snapshot=uni.get('last_updated'),offline=offline))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write('### Company source coverage\n'+'\n'.join(f'- {k.replace("_"," ")}: {v}' for k,v in metrics.items())+'\n')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['prepare','report']);parser.add_argument('--offline',action='store_true');args=parser.parse_args()
    (prepare if args.mode=='prepare' else report)(args.offline)

def ownership_review(site):
    from html import escape
    recovery=read('config/source_recovery.json')
    reports={x['company']:x for x in read('data/source_coverage.json')['records']}
    pages={x['company']:x for x in read('data/company_pipeline_monitor.json')['records']}
    news=read('data/company_news.json')['articles']
    rows=[]
    for name in sorted(set(recovery['ownership_cohort'])|{n for n,x in reports.items() if x['collector_entry'] and x['pipeline_status']=='unconfigured'}):
        event=recovery['related_sources'].get(name,{})
        parent=event.get('parent')
        report=reports.get(name,{})
        parent_report=reports.get(parent,{})
        pipeline=parent_report.get('source_links',{}).get('pipeline_url')
        page=pages.get(parent,{})
        terms=event.get('terms',[])
        def relevant(text):
            return any(re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text,re.I) for term in terms)
        matched=bool(parent and pipeline and page.get('source')==pipeline and page.get('status','').startswith('Page checked') and relevant(' '.join(page.get('keyword_excerpts',[]))))
        related=sorted({a['source'] for a in news if parent and a.get('company')==parent and a.get('source') and relevant(str(a.get('title'))+' '+str(a.get('summary')))})
        rows.append(dict(company=name,**{k:v for k,v in event.items() if k!='news'},pipeline=report.get('pipeline_status','unknown'),news=report.get('news_status','unknown'),parent_pipeline=pipeline,parent_text_match=matched,related_news=related,reported_parent=report.get('parent')))
    (site/'data'/'ownership-review.json').write_text(json.dumps(rows,ensure_ascii=False))
    body=''.join('<tr><td><a href="/equity/?company='+quote(x['company'],safe='')+'">'+escape(x['company'])+'</a></td><td>'+escape(x.get('parent','Unresolved'))+'</td><td>'+escape(x['pipeline'])+'</td><td>'+escape(x['news'])+'</td><td>'+('Term match' if x['parent_text_match'] else 'Unconfirmed')+'</td></tr>' for x in rows)
    path=site/'quality'/'index.html'
    block='<details><summary>Ownership and pipeline recovery · '+str(len(rows))+' organizations</summary><p>Acquisition evidence does not establish asset rights or development status. Parent matches are screening leads only.</p><div style="overflow:auto"><table><tr><th>Organization</th><th>Acquirer</th><th>Direct pipeline</th><th>News</th><th>Parent pipeline</th></tr>'+body+'</table></div></details>'
    path.write_text(path.read_text().replace('</h1>','</h1>'+block,1))
