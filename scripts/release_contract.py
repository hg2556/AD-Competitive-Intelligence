"""Release data contract. Canonical IDs reference authoritative inputs; evidence is never approved here."""
import hashlib, html, json, os, re, time, urllib.parse as url, urllib.request
from collections import defaultdict, Counter
from pathlib import Path
from datetime import date, timedelta

def read(path):return json.loads(Path(path).read_text())
def write(path,obj):
    p=Path(path);tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')));tmp.replace(p)
def norm(s):return ' '.join(re.findall(r'[a-z0-9]+',str(s or '').casefold()))
def digest(s):return hashlib.sha256(str(s).encode()).hexdigest()[:24]
def valid(s):
    try:
        p=url.urlsplit(s or '')
        return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password
    except ValueError:return False
def unique(rows,key):
    out={}
    for row in rows:
        k=row[key]
        if not k or k in out:raise ValueError('Duplicate or missing '+key+': '+str(k))
        out[k]=row
    return out
def canonical_url(s):
    if not valid(s):return s
    p=url.urlsplit(s)
    return url.urlunsplit((p.scheme,p.netloc.lower(),p.path.rstrip('/') or '/',url.urlencode(sorted((k,v) for k,v in url.parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid'))),p.fragment))
def feed(rows,alerts):
    """Conservative exact-event reconciliation; never merge different dated updates."""
    groups={}
    for row in rows:
        if not row.get('title'):continue
        kind=row.get('kind') or 'Company news'
        # Keep registry, FITE, deals and publication semantics distinct for saved-search filters.
        lane='news' if kind in ('Company news','Syndicated headline','Screening alert') else kind
        k=(str(row.get('date') or ''),norm(row['title']),lane)
        # A common short heading can refer to distinct sources.
        if len(k[1])<30:k+=(canonical_url(row.get('source')),)
        if row.get('canonical_event_id'):k=('canonical',row['canonical_event_id'])
        if k in groups and groups[k].get('company') and row.get('company') and norm(groups[k]['company'])!=norm(row['company']):
            k+=(norm(row['company']),)
        if k not in groups:
            groups[k]=dict(row,event_id=row.get('canonical_event_id') or digest(k),variants=[],sources=[],alert=False)
        g=groups[k]
        v={k:row[k] for k in ('source','kind','channel','company','extra','title','date') if k in row}
        if v not in g['variants']:g['variants'].append(v)
        g['sources']=list(dict.fromkeys(g['sources']+[s for s in [row.get('source'),*row.get('links',[])] if valid(s)]))
        g['alert']=g['alert'] or row.get('source') in alerts or row.get('alert',False)
        for f in ('types','families','stages','states','listings'):
            g[f]=list(dict.fromkeys(x for x in [*g.get(f,[]),*row.get(f,[])] if x is not None))
        for f in ('company','extra','channel'):
            if not g.get(f) and row.get(f):g[f]=row[f]
        if not valid(g.get('source')) and valid(row.get('source')):g['source']=row['source']
    return sorted(groups.values(),key=lambda x:(x.get('date') or '',x['event_id']),reverse=True)

def evidence_day(value,asof):
    try:
        d=date.fromisoformat(str(value)[:10]);return str(d) if str(d)<=asof else None
    except (ValueError,TypeError):return None

def recovery(site,out,m):
    """A release read model, not an approval queue or another collector."""
    day=m['updated'][:10]
    lab=read(site/'lab/daily.json')
    cards=lab['cards']
    if set(cards)!=set(out['programs']):raise ValueError('Lab and canonical program IDs disagree')
    queue=unique(read(site/'data/pipeline_revalidation.json')['records'],'program_id')
    baselines={x['id']:x for x in out['baseline']}
    assessments=unique(read(site/'data/scientific_assessments.json')['records'],'program')
    sources=unique(read(site/'data/pipeline_update_queue.json')['records'],'id')
    rows={}
    states=Counter()
    for r in m['science']:
        pid=r['id'];card=cards[pid];p=out['programs'][pid]
        records=[];seen=set();unresolved_dates=0;rejected=0
        # Existing lab merges new retrieval and source-linked archive; preserve all distinct citations.
        for raw in card.get('papers',[]):
            url=raw.get('source')
            if not valid(url):rejected+=1;continue
            key=canonical_url(url)
            if key in seen:continue
            when=evidence_day(raw.get('date'),day)
            if raw.get('date') and not when:
                rejected+=1;continue
            unresolved_dates+=not bool(when);seen.add(key)
            records.append(dict(source=url,title=raw.get('title','Untitled publication'),date=when,mode=raw.get('mode','Unknown'),provider=raw.get('provider'),correction='Correction notice' in raw.get('tags',[]),repair=raw.get('repair_status')))
        for row in sources[pid].get('company_evidence_leads',[]):
            url=row.get('source')
            if not valid(url) or canonical_url(url) in seen:continue
            when=evidence_day(row.get('published'),day)
            if row.get('published') and not when:rejected+=1;continue
            seen.add(canonical_url(url))
            records.append(dict(source=url,title=row.get('title') or 'Company evidence lead',date=when,mode='Company/registry lead',provider=None,correction=False,repair=None))
        links=p['registry']
        exact=sum(bool(x['matched_aliases']) and not x['conflict'] for x in links)
        errors=[x for x in links if x['conflict']]
        issues=str(assessments.get(pid,{}).get('flags',''))
        if any(x['correction'] for x in records):state='Correction / retraction review'
        elif errors or 'Missing direct confirmation' in issues:state='Registry source conflict or unavailable'
        elif not exact:state='Identity or combination unresolved'
        elif not any(x['date'] for x in records):state='Dated program-level evidence missing'
        else:state='Evidence packet available; requires scientific review'
        if r['baseline']:states[state]+=1
        rows[pid]=dict(asset=r['asset'],baseline=r['baseline'],company=r['company'],stage=r['stage'],status=r['status'],approval='No automated approval',triage=state,curated_source=r.get('source') if valid(r.get('source')) else None,exact_trial_links=exact,registry=links,publications=records,linked_protocols=len(links),open_text=sum(x['mode']=='Open text' for x in records),undated_publications=unresolved_dates,excluded_invalid_or_future=rejected,issues=issues)
    summary=dict(programs=len(rows),baseline=len(baselines),baseline_with_open_text=sum(rows[k]['open_text']>0 for k in baselines),baseline_with_dated_lead=sum(any(v['date'] for v in rows[k]['publications']) for k in baselines),baseline_triage=dict(states),programs_with_open_text=sum(r['open_text']>0 for r in rows.values()),open_text_links=sum(r['open_text'] for r in rows.values()),failed_full_text_links=sum(v.get('provider')=='Unavailable' for r in rows.values() for v in r['publications']),abstract_supplement_links=sum(str(v.get('title','')).lower().startswith('abstract supplement') and v.get('mode')!='Open text' for r in rows.values() for v in r['publications']),failed_supplement_links=sum(v.get('provider')=='Unavailable' and str(v.get('title','')).lower().startswith('abstract supplement') for r in rows.values() for v in r['publications']),undated_publication_links=sum(r['undated_publications'] for r in rows.values()),excluded_invalid_or_future=sum(r['excluded_invalid_or_future'] for r in rows.values()),new_approvals=0)
    # Separate unknown from observed zero; a single source domain may represent numerous directory labels.
    orgs=out['organizations'];coverage=unique(read(site/'data/source_coverage.json')['records'],'company')
    for o in orgs.values():
        c=coverage.get(o['name'],{})
        o['coverage']=dict(news=c.get('news_status','Unknown'),pipeline=c.get('pipeline_status','Unknown'),last_news_success=c.get('last_news_success'),financial='Source linked' if o.get('financial_ref') else 'Unknown',market_cap='Dated estimate or quote' if o.get('cap') else 'Unknown')
    summary.update(orgs_with_financial_ref=sum(bool(o.get('financial_ref')) for o in orgs.values()),orgs_with_equity_ref=sum(bool(o.get('equity_ref')) for o in orgs.values()),orgs_with_annual_revenue=sum(o.get('sales') is not None and valid(o.get('sales_source')) for o in orgs.values()),orgs_with_pipeline_checked=sum(o['coverage']['pipeline']=='checked' for o in orgs.values()),orgs_with_news_retrieved=sum(o['coverage']['news']=='retrieved' for o in orgs.values()))
    return dict(snapshot=day,scope='Candidate evidence only; no automatic changes to curated stages, classifications or approval',summary=summary,programs=rows)

def verify_recovery(report):
    rec=report['recovery']
    if set(rec['programs'])!=set(report['programs']):raise ValueError('Recovery ID scope mismatch')
    if rec['summary']['new_approvals']!=0:raise ValueError('Automated recovery may not approve')
    baseline={x['id'] for x in report['baseline']}
    if {k for k,x in rec['programs'].items() if x['baseline']}!=baseline:raise ValueError('Baseline coverage mismatch')
    for r in rec['programs'].values():
        if r['approval']!='No automated approval':raise ValueError('Recovery cannot approve')
        seen=set()
        for v in r['publications']:
            key=canonical_url(v['source'])
            if not valid(v['source']) or key in seen or (v['date'] and not evidence_day(v['date'],rec['snapshot'])):raise ValueError('Invalid/duplicate/future evidence reference')
            seen.add(key)

def price_history_rows(payload,ticker,start,end):
    """Accept exact-symbol daily split-adjusted closes only; no interpolation or mixed series."""
    if not isinstance(payload,list):raise ValueError('History response is not a list')
    values={}
    for row in payload:
        if not isinstance(row,dict) or row.get('symbol')!=ticker:raise ValueError('History symbol mismatch')
        day=row.get('date')
        try:parsed=date.fromisoformat(day)
        except (ValueError,TypeError):raise ValueError('Invalid history date')
        if day!=str(parsed) or not start<=parsed<=end:continue
        close=row.get('close')
        if isinstance(close,bool) or not isinstance(close,(int,float)) or not 0<close<1e9:raise ValueError('Invalid close')
        if day in values and values[day]!=close:raise ValueError('Conflicting daily closes')
        values[day]=close
    return [[day,values[day]] for day in sorted(values)]

def price_history_selection(raw):
    """Explicit ticker:CIK allowlist, owner confirms listed USD share identity and rights."""
    result={}
    for item in raw.split(','):
        item=item.strip()
        if not item:continue
        m=re.fullmatch(r'([A-Z]{1,5}):(\d{1,10})',item)
        if not m or m[1] in result:raise ValueError('Invalid or duplicate historical price issuer')
        result[m[1]]=str(int(m[2]))
    if len(result)>40:raise ValueError('Maximum 40 authorized historical price issuers per build')
    return result

def publish_price_history(equity,ep):
    """Existing publication service, explicitly opted in. Never write API responses to Git data/."""
    enabled=os.getenv('ATLAS_PUBLISH_FMP_HISTORY','').lower() in ('1','true','yes') and os.getenv('FMP_API_KEY') and os.getenv('ATLAS_OFFLINE')!='1'
    # Never publish a key or a raw provider response. The configured allowlist remains mandatory.
    if not enabled:return
    try:allowed=price_history_selection(os.getenv('ATLAS_FMP_HISTORY_ISSUERS',''))
    except ValueError:print('Historical price collection skipped: invalid issuer allowlist');return
    if not allowed:return
    # No today's intraday prices. Re-fetch the bounded window so split corrections replace the old series.
    end=date.today()-timedelta(days=1);start=end-timedelta(days=730)
    deadline=time.monotonic()+150
    eligible=defaultdict(list)
    for name,slug in ep.items():
        x=read(equity/(slug+'.json'))
        symbol=x.get('ticker');firm=x.get('firm') or {};m=firm.get('finance') or {}
        cik=str(m.get('cik') or '').lstrip('0')
        if symbol in allowed and allowed[symbol]==cik and firm.get('ticker')==symbol and m.get('issuer'):
            eligible[symbol].append((slug,x,cik))
    for ticker,items in sorted(eligible.items()):
        if len(items)!=1:
            print('History identity ambiguous',ticker)
            for slug,x,cik in items:
                x['price_history_status']='Issuer identity ambiguous';write(equity/(slug+'.json'),x)
            continue
        if time.monotonic()>=deadline:print('History budget reached');break
        slug,x,cik=items[0]
        try:
            query=dict(symbol=ticker,**{'from':str(start),'to':str(end)})
            public_source='https://financialmodelingprep.com/stable/historical-price-eod/full?'+url.urlencode(query)
            request=public_source+'&'+url.urlencode({'apikey':os.environ['FMP_API_KEY']})
            with urllib.request.urlopen(request,timeout=5) as response:raw=json.loads(response.read(3_000_001))
            rows=price_history_rows(raw,ticker,start,end)
            if len(rows)<2:raise ValueError('Insufficient history')
            x['price_history_status']='Authorized provider series retrieved'
            x['price_history']=dict(symbol=ticker,cik=cik,currency='USD',basis='Split-adjusted daily close; not dividend adjusted',provider='Financial Modeling Prep',source=public_source,retrieved=str(date.today()),points=rows)
            write(equity/(slug+'.json'),x)
            print('Historical closes',ticker,len(rows))
        except Exception:
            # Never include exception URLs (which may include the API key).
            x['price_history_status']='Authorized provider retrieval failed; no series published'
            write(equity/(slug+'.json'),x)
            print('Historical price unavailable',ticker)
        time.sleep(.35)


def build(site=Path('site')):
    data=site/'data';D=lambda n:read(data/(n+'.json'))
    m=D('master');u=unique(D('company_universe')['records'],'company');p=unique(m['science'],'id');t=unique(D('clinical_trials')['trials'],'nct_id');n=unique(D('normalized_entities')['records'],'id')
    v=unique(D('pipeline_revalidation')['records'],'program_id')
    coverage=D('source_coverage');sc=unique(coverage['records'],'company')
    if set(p)!=set(n) or set(p)!=set(v):raise ValueError('Program identity/revalidation scope diverged')
    if len(u)!=m['metrics']['organizations'] or len(t)!=m['metrics']['trials']:raise ValueError('Canonical scope diverged')
    registry=unique(D('registry_checks')['records'],'nct_id')
    refs={}
    for name,field,key in [('master','science','id'),('company_universe','records','company'),('clinical_trials','trials','nct_id'),('normalized_entities','records','id'),('pipeline_revalidation','records','program_id'),('company_financials','records','company'),('source_coverage','records','company'),('registry_checks','records','nct_id')]:
        f=data/(name+'.json')
        refs[name]=dict(file='data/'+f.name,key=key,collection=field,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),rows=len(read(f)[field]))
    # Directory aliases are candidates until explicitly reviewed; punctuation-only exact unique links are safe for navigation.
    orgkeys=defaultdict(list)
    for name in u:orgkeys[norm(name)].append(name)
    orgids={name:'org-'+digest(name) for name in u}
    finance=unique(D('company_financials')['records'],'company')
    orgs={}
    for name,x in u.items():
        row=sc.get(name,{})
        orgs[orgids[name]]=dict(name=name,source=x.get('official_source'),classification=x.get('classification'),classification_status=x.get('classification_status'),parent=x.get('parent_company'),financial_ref=name if name in finance else None,source_ref=name if name in sc else None,alias_candidates=[other for other in orgkeys[norm(name)] if other!=name])
    # Market data attaches to the company's own directory entry, under its unified name.
    equity=site/'equity';caps=read('config/marketcap_reference.json')
    ep=read(equity/'directory.json')['companies'];members={c['name']:[m['name'] for m in c['members']] for c in D('atlas_db')['companies']};cache=Path('data/marketcap-cache.json')
    quotes=read(cache) if cache.exists() else {}
    enabled=os.getenv('ATLAS_PUBLISH_FMP','').lower() in ('1','true','yes') and os.getenv('FMP_API_KEY') and os.getenv('ATLAS_OFFLINE')!='1'
    deadline=time.monotonic()+45;attempted=set()
    for name,slug in ep.items():
        label=next((n for n in [name,*members.get(name,[])] if n in orgids),None)
        if not label:continue
        x=read(equity/(slug+'.json'));o=orgs[orgids[label]]
        docs=list(x.get('docs',{}).values())
        cik=next((match[1] for d in docs if (match:=re.search(r'/data/(\d+)/',d['url']))),None)
        ticker=x.get('ticker') or ''
        if enabled and cik and re.fullmatch('[A-Z]{1,5}',ticker) and cik not in attempted and time.monotonic()<deadline:
            attempted.add(cik)
            try:
                address='https://financialmodelingprep.com/stable/market-capitalization?'+url.urlencode(dict(symbol=ticker,apikey=os.environ['FMP_API_KEY']))
                with urllib.request.urlopen(address,timeout=4) as response:r=json.load(response)[0]
                if r['symbol']==ticker and 0<r['marketCap']<1e15 and 0<=(date.today()-date.fromisoformat(r['date'])).days<=7:
                    quotes[cik]=dict(cap=r['marketCap']/1e6,date=r['date'],symbol=ticker,source='https://financialmodelingprep.com/stable/market-capitalization?symbol='+ticker)
            except Exception:print('Quote unavailable',ticker)
            time.sleep(.35)
        quote=quotes.get(cik,{}) if enabled else {}
        if quote and not 0<=(date.today()-date.fromisoformat(quote['date'])).days<=7:quote={}
        if quote.get('symbol')!=ticker:quote={}
        o.update(name=name,ticker=ticker,cik=cik,equity_ref=slug,cap=quote or caps.get(cik),trials=len(x['rows']),conditions=len({c for r in x['rows'].values() for c in (r[3] or [])}),programs=len(x['programs']),families=sorted({p[r['id']]['family'] for r in x['programs'] if p[r['id']].get('family')}),stages=sorted({r['stage'] for r in x['programs'] if r.get('stage')}))
        if o['cap']:write(equity/(slug+'.json'),dict(x,cap=o['cap']))
        annual=x.get('docs',{}).get('10-K',{})
        revs=[r for r in annual.get('rows',[]) if not r[2] and r[3]=='USD' and r[1] in ['Revenues','Revenue','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet']]
        o['sales']=revs[0][6]/1e6 if revs else None
        o['sales_date']=annual.get('end')
        o['sales_source']=annual.get('url')
    if enabled:write(cache,quotes)
    publish_price_history(equity,ep)
    ownership=[x for x in read('config/ownership_evidence.json') if valid(x.get('source'))]
    programs={};baseline=[]
    for pid,x in p.items():
        aliases=n[pid]['aliases'];links=[]
        for tid in n[pid]['nct_ids']:
            a=t.get(tid);b=registry.get(tid);seen=b or a or {}
            inter=seen.get('interventions') or []
            exact=[s for s in aliases if len(norm(s))>=4 and norm(s) in {norm(i) for i in inter}]
            links.append(dict(id=tid,registry=tid in t,checked=tid in registry,matched_aliases=exact,status=seen.get('status'),date=seen.get('last_update') or seen.get('posted'),source='https://clinicaltrials.gov/study/'+tid,conflict=bool(a and b and a.get('status')!=b.get('status'))))
        developers=[]
        for label in x['company'].split(' / '):
            candidates=orgkeys[norm(label)]
            if len(candidates)==1:developers.append(orgids[candidates[0]])
        programs[pid]=dict(asset=x['asset'],organization_ids=list(dict.fromkeys(developers)),unresolved_company_label=x['company'] if not developers else None,aliases=aliases,mechanism=x['family'],registry=links,curated_source=x['source'])
        if x['baseline']:
            exacts=[r for r in links if r['matched_aliases'] and not r['conflict']]
            baseline.append(dict(id=pid,asset=x['asset'],company=x['company'],stage=x['stage'],status=x['status'],source=x['source'],links=links,evidence_state='Exact intervention link found; drug-level review required' if exacts else 'Linked trial needs identity/status review' if links else 'No linked NCT in identity index',approved=False))
    # Source coverage queue includes every organization, with existing verified links and discovery leads kept separate.
    directory=D('source_directory');candidates=directory.get('website_candidates',{})
    for name,o in orgids.items():
        root=directory.get('sites',{}).get(directory.get('names',{}).get(name,name))
        if valid(root):orgs[o]['configured_homepage']=root

    source_queue=[]
    eligible=[name for name,x in u.items() if not sc.get(name,{}).get('collector_entry')]
    for name in u:
        row=sc.get(name,{})
        if row.get('news_status')=='retrieved':continue
        x=u[name];w=candidates.get(name,{})
        source_queue.append(dict(name=name,official=x.get('official_source'),pipeline=x.get('pipeline_url'),classification=x.get('classification'),configured=bool(row.get('collector_entry')),news_status=row.get('news_status'),last_attempt=w.get('attempted_at'),suggestions=w.get('suggestions',[])[:4],review='Candidate source only; verify identity and retrieval'))
    # Reuse the published briefing contract consumed by account Worker. Preserve date and topic tags.
    b=D('briefing');alerts={x.get('source') for x in D('alerts')['records']}
    rows=list(b['records']);original_count=len(rows);original_unique=len(feed(rows,alerts))
    # Add news and alerts missing from briefing; preserve research and delivery semantics.
    for x in m['news']:
        day=x.get('date')
        if day and re.fullmatch(r'\d{4}-\d{2}-\d{2}',day) and day<=m['updated'][:10] and valid(x.get('source')):
            rows.append(dict(x,kind='Filing' if 'SEC' in str(x.get('channel')) else 'Publication' if 'Publication' in str(x.get('channel')) else 'Company news',extra=x.get('company') or '',types=['Company'],families=[],stages=[],states=[],listings=[]))
    for x in D('alerts')['records']:
        day=x.get('date')
        if day and re.fullmatch(r'\d{4}-\d{2}-\d{2}',day) and day<=m['updated'][:10] and valid(x.get('source')):
            rows.append(dict(date=day,title=x['title'],source=x['source'],kind='Screening alert',channel=x.get('review_status') or 'Pending review',company=x.get('company'),extra=x.get('company') or '',alert=True,types=['Intelligence'],families=[],stages=[],states=[],listings=[]))
    from unified_db import clean_url
    canonical_feed=D('feed')
    event_urls={clean_url(src['url']):ev for ev in canonical_feed['records'] if ev['kind'] in ('Company','Regulatory','Financial','Deal') for src in ev['sources']}
    for x in rows:
        event=event_urls.get(clean_url(x.get('source')))
        if event and x.get('kind') in ('Company news','Syndicated headline','Screening alert','Filing','Corporate filing','SEC filing'):
            x.update(title=event['title'],company=event['company'],extra=event['company'],date=event['date'],canonical_event_id=event['id'],summary=event.get('summary',''),implication=event.get('implication',''),links=[src['url'] for src in event['sources']])
        elif 'news.google.com' in str(x.get('source')) and 'syndicated' in str(x.get('channel','')).lower():
            x.update(company='',extra='Attribution unresolved')
    for event in canonical_feed['records']:
        if event.get('filings'):
            rows.append(dict(title=event['title'],date=event['date'],source=event['sources'][0]['url'],links=[s['url'] for s in event['sources']],kind='Filing',company=event['company'],extra=event['company'],canonical_event_id=event['id'],summary=event.get('summary',''),implication=event.get('implication',''),types=['Company','Intelligence'],families=[],stages=[],states=[],listings=[]))
    merged=feed(rows,alerts)
    if not merged:raise ValueError('Briefing empty')
    # No older date inferred from detection timestamp, no critical-alert ledger modifications.
    write(data/'briefing.json',dict(b,records=merged))
    # Ten-category map from existing therapeutic atlas.
    paths=read('scripts/therapy_paths.json')
    f=D('fite_intelligence')
    def groups(text):return [z['key'] for z in paths if re.search(z['pattern'],text,re.I)]
    categories=[]
    for z in paths:
        key=z['key']
        members=[pid for pid,x in p.items() if key in groups(' '.join(str(x.get(k) or '') for k in ['target','moa','family']))]
        canonical=site/'data'/'mechanism-members.json'
        if canonical.exists():
            members=read(canonical)[key]
            if set(members)-set(p):raise ValueError('Unknown mechanism member')
        curated=[x['comparison_id'] for x in f['curated_profiles'] if key in groups(x['curated_comparison']['Pathway'])]
        pairs=[dict(index=i,earlier=x['asset'],later=x['alternative'],difference=x['mechanisms'],reason=x['reason'],source=x['source'],links=x['studyLinks'],uncertainty='Check stop reason, exact intervention, comparator, population, dose and endpoint. Shared mechanism does not establish causal lineage.') for i,x in enumerate(m['pairs']) if key in groups(' '.join([x['family'],*map(str,x['targets']),*map(str,x['mechanisms'])])) and valid(x.get('source')) and any(valid(s) for s in x['studyLinks'])]
        categories.append(dict(key=key,name=z['name'],programs=members,curated=curated,screened=pairs))
    db=D('atlas_db')
    bykey={z['key']:z for z in db['mechanisms']}
    cby={c['id']:c for c in db['comparisons']}
    for c in categories:
        z=bykey[c['key']]
        if canonical.exists() and set(c['programs'])!=set(z['drugs']):raise ValueError('Atlas/database membership mismatch: '+c['key'])
        c['programs']=z['drugs']
        c['curated']=[i for i in z['comparisons'] if cby[i]['review']=='curated']
        c['proposed']=[i for i in z['comparisons'] if cby[i]['review']!='curated']
    metrics=dict(programs=len(p),directory_names=len(u),registry_trials=len(t),baseline=len(baseline),baseline_exact=sum(x['evidence_state'].startswith('Exact') for x in baseline),baseline_linked=sum(bool(x['links']) for x in baseline),new_approvals=0,collector_entries=coverage['metrics']['collector_entries'],configured_news=coverage['metrics']['configured_news'],confirmed_news=coverage['metrics']['news_retrieved'],official_source=sum(valid(x.get('official_source')) for x in u.values()),finance=len(finance),original_briefing_records=original_count,original_briefing_unique=original_unique,feed_inputs=len(rows),feed_events=len(merged),feed_duplicates=len(rows)-len(merged),curated_fite=sum(c['review']=='curated' for c in db['comparisons']),proposed_fite=sum(c['review']!='curated' for c in db['comparisons']),marketcap_profiles=sum(bool(o.get('cap')) for o in orgs.values()),category_count=len(categories),categories_with_comparisons=sum(bool(x['curated'] or x['screened']) for x in categories),categories_with_any_comparison=sum(bool(x['curated'] or x['proposed']) for x in categories),validation_warnings=len(D('validation_report')['issues']),target_collector_95=(95*coverage['metrics']['collector_entries']+99)//100,target_all_names_95=(95*len(u)+99)//100)
    metrics.update(filing_documents=len(canonical_feed.get('filings',[])),filings_with_related_accessions=sum(bool(f.get('related_accessions')) for f in canonical_feed.get('filings',[])),categories_with_curated_fite=sum(bool(x['curated']) for x in categories),categories_with_proposed_fite=sum(bool(x['proposed']) for x in categories))
    out=dict(schema=1,updated=m['updated'],authoritative_inputs=refs,programs=programs,organizations=orgs,ownership=ownership,baseline=baseline,source_queue=source_queue,therapeutic_categories=categories,metrics=metrics,validation_issues=D('validation_report')['issues'])
    for name in ['scientific_assessments','pipeline_update_queue']:
        f=data/(name+'.json');refs[name]=dict(file='data/'+f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    f=site/'lab/daily.json';refs['lab_daily']=dict(file='lab/daily.json',sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    out['recovery']=recovery(site,out,m);verify_recovery(out)
    import scientific_review
    adjudication=scientific_review.calculate(site,out)
    scientific_review.validate(adjudication,out)
    f=data/'scientific-adjudication.json';write(f,adjudication)
    refs['scientific_adjudication']=dict(file='data/'+f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    if (data/'fite_evidence.json').exists():
        evidence=data/'fite_evidence.json';refs['fite_evidence']=dict(file='data/'+evidence.name,sha256=hashlib.sha256(evidence.read_bytes()).hexdigest())
    out['scientific_review']=adjudication['summary']
    from program_integrity import approved_info
    from collections import Counter
    home=D('home');home['scientific_review']=adjudication['summary']
    home['approved_treatment_types']=dict(Counter(r['category'] for p in D('master')['science'] if (r:=approved_info(p))))
    write(data/'home.json',home)
    print('Autonomous scientific review',json.dumps(adjudication['summary'],sort_keys=True))
    write(data/'release-quality.json',out)
    health(site,out)
    scientific_review.render(site,adjudication)
    company_screen(site)
    therapeutic_review(site,out)
    print('Release contract',json.dumps(metrics,sort_keys=True))
def therapeutic_review(site,out):
    h=lambda v:html.escape(str(v or 'Unknown'))
    def link(s):return f'<a href="{h(s)}" target="_blank" rel="noopener">Evidence ↗</a>' if valid(s) else ''
    parts=[]
    for c in out['therapeutic_categories']:
        rows=[]
        for x in c['screened']:
            rows.append(f'<li><b>{h(x["earlier"])} and {h(x["later"])}</b><p>{h(x["reason"])} · Design: {h(" / ".join(x["difference"]))}</p><p>{link(x["source"])} {" ".join(link(v) for v in x["links"])} · {h(x["uncertainty"])}</p></li>')
        if rows:parts.append(f'<details><summary>{h(c["name"])} · {len(rows)}</summary><ul>'+''.join(rows)+'</ul></details>')
    dest=site/'therapies/index.html'
    if dest.exists():
        text=dest.read_text()
        block='<section id="evidence-review" style="max-width:1260px;margin:0 auto;padding:10px 32px 48px"><h2>Screened leads</h2><p>Pairs found by automated screening, by category. They are not reviewed, and a different design is not evidence of benefit. Source-checked pairs are under <a href="/evolution/">Comparisons</a>.</p>'+''.join(parts)+'</section>'
        dest.write_text(text.replace('</body>',block+'</body>',1))
def company_screen(site):
    f=site/'equity/index.html'
    s=f.read_text()
    if 'id="integrated-screen"' in s:return
    block=(Path('equity/screen.html').read_text())
    s=s.replace('<main>','<main>'+block,1)
    f.write_text(s)

def health(site,out):
    h=lambda v:html.escape(str(v if v is not None else 'Unknown'))
    a=lambda s,t:f'<a href="{h(s)}">{h(t)}</a>' if valid(s) or str(s).startswith('/') else h(t)
    table=lambda heads,rows:'<div class="scroll"><table><thead><tr>'+''.join('<th>'+h(v)+'</th>' for v in heads)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+v+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
    m=out['metrics'];summary=table(['Measure','Value'],[[h(k.replace('_',' ').capitalize()),h(v)] for k,v in m.items()])
    base=table(['Program','Registry evidence','Review state'],[[a('/drugs/'+r['id']+'/',r['asset'])+' · '+h(r['company']), ' · '.join(a(z['source'],z['id']+' '+str(z['status'] or 'Unknown')) for z in r['links']) or 'No linked ID',h(r['evidence_state'])] for r in out['baseline']])
    cats=table(['Category','Programs','Curated comparisons','Screened hypotheses'],[[a('/therapies/#'+r['key'],r['name']),h(len(r['programs'])),h(len(r['curated'])),h(len(r['screened']))] for r in out['therapeutic_categories']])
    gap=table(['Organization','Sources','Collector status'],[[h(x['name']),a(x['official'],'Company source') if valid(x['official']) else 'Unknown',h(x['news_status'])] for x in out['source_queue']])
    recover=out['recovery']
    rs=table(['Measure','Value'],[[h(k.replace('_',' ').capitalize()),h(v)] for k,v in recover['summary'].items()])
    rr=table(['Program','Review priority','Dated or undated source links'],[[a('/drugs/'+pid+'/',r['asset'])+' · '+h(r['company']),h(r['triage']),'<details><summary>'+str(len(r['publications']))+' evidence leads</summary>'+''.join('<p>'+a(v['source'],v['title'])+' · '+h(v['date'])+' · '+h(v['mode'])+'</p>' for v in r['publications'])+'</details>'] for pid,r in recover['programs'].items() if r['baseline']])
    orgtable=table(['Organization','News','Pipeline','Financial','Market cap'],[[h(o['name']),h(o['coverage']['news']),h(o['coverage']['pipeline']),h(o['coverage']['financial']),h(o['coverage']['market_cap'])] for o in out['organizations'].values()])
    warnings=''.join('<li>'+h(x['message'])+'</li>' for x in out['validation_issues'])
    path=site/'quality';path.mkdir(exist_ok=True)
    path.joinpath('index.html').write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Evidence coverage · NeuroDrug Atlas</title><meta name="robots" content="noindex"><style>body{{font:15px/1.5 system-ui;color:#123c36;background:#faf9f4;margin:0}}header{{background:#103f39;color:white;padding:24px 5%}}header a{{color:#bde8da}}main{{width:min(94%,1100px);margin:24px auto}}details,section{{background:white;border:1px solid #d8e1dc;padding:18px;margin:12px 0;border-radius:10px}}summary{{cursor:pointer;font-weight:600}}.scroll{{overflow:auto;max-height:500px}}table{{border-collapse:collapse;width:100%}}th,td{{padding:9px;text-align:left;border-bottom:1px solid #eee}}th{{position:sticky;top:0;background:#f0f5ef}}a{{color:#07675c}}h1,h2{{font-family:Georgia,serif;font-weight:normal}}small{{color:#52665d}}</style><header><a href="/">NeuroDrug Atlas</a><h1>Evidence and release coverage</h1><p>{h(out['updated'])} UTC</p></header><main><section><h2>Research integrity</h2><p>Exact registry matches are identity evidence only. They do not establish drug-level status, efficacy, or approval. Directory names include aliases, collaborators and institutions. Source coverage distinguishes configuration from retrieval.</p>{summary}</section><section><h2>Scientific evidence recovery</h2><p>Screened evidence leads; no automated approval. Undated sources are not current events. Missing fields are unknown.</p>{rs}</section><details><summary>Drug-level review packets ({m['baseline']})</summary>{rr}</details><details><summary>Company completeness by field</summary>{orgtable}</details><details><summary>Historical baseline cohort ({m['baseline']})</summary>{base}</details><details><summary>Source discovery queue</summary>{gap}</details><details open><summary>Therapeutic coverage</summary>{cats}<p>Screened hypotheses need scientific review. Empty categories remain explicitly unknown.</p></details><details><summary>Validation warnings</summary><ul>{warnings}</ul></details><p>{a('/data/release-quality.json','Machine-readable audit and source manifest')}</p></main></html>''')

if __name__=='__main__':build()
