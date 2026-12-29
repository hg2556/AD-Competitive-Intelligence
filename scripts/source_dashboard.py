"""Publish a read-only data quality section inside Platform status."""
from source_routes import read,rules,safe,apply,access
from source_notes import age,delta
from datetime import date
from html import escape
from pathlib import Path
import json,re,sys
def save(path,x):
    p=Path(path);tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(x,ensure_ascii=False));tmp.replace(p)
def mapping(xs):
    return {x['company']:x for x in xs}
def check_rules():
    for name,r in rules.items():
        if r.get('exclude_commercial') or r.get('parent'):
            if not r.get('reason',r.get('relationship')) or not r.get('evidence'):raise ValueError(name)
        for u in [*r.get('links',{}).values(),*r.get('news',[]),*r.get('alternates',[])]+[r[k] for k in ('pipeline','rss','home','evidence') if k in r]:
            if not safe(u):raise ValueError(name)
def dedup(links):
    from urllib.parse import urlsplit,parse_qsl
    unique={}
    for label,url in links.items():
        if not url or not safe(url):continue
        p=urlsplit(url)
        key=(p.netloc.lower(),p.path.rstrip('/'),tuple(sorted((k,v) for k,v in parse_qsl(p.query) if not k.lower().startswith('utm_'))),p.fragment)
        if key not in unique:unique[key]=(label,url)
    return dict(unique.values())
def split_status(rows):
    buckets={'active':[],'stopped':[],'historical':[],'preclinical':[],'approved':[],'uncertain':[]}
    for x in rows:
        s=str(x.get('status','')).lower()
        key='stopped' if re.search(r'discontinued|terminated|withdrawn|stopped',s) else 'historical' if re.search('completed|historical',s) else 'active' if s.strip() in ('active','recruiting','in development','ongoing','active, not recruiting','recruiting / screening') else 'uncertain'
        if key=='uncertain' and s.startswith('preclinical'):key='preclinical'
        if key=='uncertain' and s.startswith('approved'):key='approved'
        if x.get('name') and x['name'] not in buckets[key]:buckets[key].append(x['name'])
    return buckets
def build(site):
    check_rules()
    review=read(site/'data/scientific-adjudication.json')
    save('data/registry_leads.json',dict(records=[dict(program=k,ids=v['trial_leads']) for k,v in review['programs'].items() if v.get('trial_leads')]))
    from source_notes import credible
    rights=read('data/deal_intelligence.json',{}).get('records',[])
    raw=read('data/company_news.json')
    stamp=raw['last_checked'][:10]
    today=date.fromisoformat(stamp)
    news=mapping(raw['source_status'])
    pages=mapping(read('data/company_pipeline_monitor.json')['records'])
    directory=mapping(read('data/source_directory.json')['records'])
    scope=read(site/'equity/scope.json')['companies']
    notes=read('config/document_notes.json')
    history=read('data/source_trends.json',{})
    archive=read('data/source_documents.json',{})
    owners={a['seller']:(a['buyer'],a['source']) for a in read('config/ownership_evidence.json')}
    filings={}
    for f in read('data/sec_filings.json')['filings']:
        if f.get('source','').startswith('https://www.sec.gov/Archives/') and (f.get('date') or '')<=stamp and f.get('date') and f['date']>filings.get(f['company'],{}).get('date',''):
            filings[f['company']]=f
    profiles=read(site/'equity/directory.json')['companies']
    bycik={}
    for f in read('data/sec_filings.json')['filings']:
        match=re.match(r'https://www.sec.gov/Archives/edgar/data/(\d+)/',f.get('source') or '')
        if match and f.get('date') and f['date']<=stamp:
            cik=str(int(match[1]))
            if f['date']>bycik.get(cik,{}).get('date',''):bycik[cik]=f
    releases={}
    for y in read('data/filing_evidence.json',{}).get('records',[]):
        m=re.match(r'https://www.sec.gov/Archives/edgar/data/(\d+)/',y.get('link') or '')
        if m and y.get('headline') and y.get('date') and y['date']<=stamp and y.get('form') in ('8-K','6-K'):
            releases.setdefault(str(int(m[1])),[]).append(y)
    rows=[]
    for name,x in sorted(news.items()):
        r=rules.get(name,{})
        c=apply(directory.get(name,{'company':name}))
        p=pages.get(name,{})
        owner,evidence=owners.get(name,('',''))
        owner=r.get('parent',owner)
        links=dict(r.get('links',{}))
        for label,u in [('Evidence',r.get('evidence',evidence)),('Official page',c.get('source_page')),('Pipeline',c.get('pipeline_url')),('Last attempt',p.get('source')),('Parent pipeline',directory.get(owner,{}).get('pipeline_url'))]:
            if u and u not in links.values():links[label]=u
        for i,(u,k) in enumerate(list(x.get('source_candidates',{}).items())[:12]):
            if k.startswith('drug') and not any(re.search(r'\d',t) and t.casefold() in u.casefold() for t in r.get('terms',[])):continue
            links[f"{k.removesuffix(' candidate').capitalize()} lead {i+1}"]=u
        for u,meta in list(x.get('index_metadata',{}).items())[:3]:
            links['Index only · '+meta['date']+' · '+meta['title']]=u
        for item in rights:
            if item.get('company')==name and re.search(r'licens|collaborat|partner',item.get('title',''),re.I):
                links['Rights review · '+item['title']]=item.get('source')
        terms=r.get('terms',[])+[name]
        if owner:
            for item in raw['articles']:
                if item.get('company')==owner and any(t.casefold() in (item.get('title','')+' '+(item.get('summary') or '')).casefold() for t in terms):
                    links['Parent mention · review']=item['source'];break
        profile=read(site/'equity'/(profiles[name]+'.json'),{}) if name in profiles else {}
        for deal in profile.get('deals',[]):
            if deal.get('asset') and deal.get('source'):
                label=' · '.join(str(deal.get(k) or '—') for k in ['kind','asset','date','seller','buyer'])
                links[label]=deal['source']
        listing=profile.get('market_listing') or {}
        cik=str(listing.get('cik') or '').lstrip('0')
        f=bycik.get(cik) if cik and listing.get('status')=='matched' else filings.get(name)
        if cik and listing.get('status')=='matched':
            for item in sorted(releases.get(cik,[]),key=lambda a:a['date'],reverse=True)[:3]:
                links['Filed exhibit · '+item['date']+' · '+item['headline'][:125]]=item['link']
            links['EDGAR · live issuer filings']='https://www.sec.gov/edgar/browse/?CIK='+cik
        if f:links[f"SEC {f['form']} · {f['date']}"]=f['source']
        ok=x['status']=='Success'
        reason=access(' '.join(a.get('error','') for a in x.get('attempts',[])))
        state=('Relevant items' if x.get('relevant_items') else 'Parsed · no match') if ok else ('Empty feed' if x['status']=='Empty feed' else 'Unconfigured' if not x.get('attempts') else 'Index only' if x.get('successful_indexes') else 'Rendering needed' if x.get('render_candidate') else reason)
        checked='checked;' in p.get('status','')
        pipeline=('Pipeline page read' if p['status'].startswith('Page checked') else 'Official site only') if checked else (access(' '.join(a.get('error','') for a in p.get('attempts',[]))) if p.get('source') else 'No page')
        doc=notes.get(name,{})
        detail=[r.get('reason',''),doc.get('summary','')]
        if doc:detail.append(doc['document'])
        if owner:
            assets=sorted({a['name'] for a in profile.get('programs',[]) if a.get('name')}|set(r.get('terms',[])[:1]))
            detail.append(('Associated programs for review only · '+', '.join(assets)+'. ' if assets else '')+'No economic attribution.')
        if doc.get('asof'):detail.append(doc['asof']+' · '+age(doc['asof'],today))
        for d in x.get('document_review',[]):
            if not d['rows']:continue
            versions=archive.setdefault(name,{}).setdefault(d['url'],[])
            if not versions or versions[-1]['sha256']!=d['sha256']:
                versions.append(dict(seen=stamp,sha256=d['sha256'],rows=d['rows']))
        for u,v in archive.get(name,{}).items():
            v=[dict(ver,rows=[row for row in ver['rows'] if credible(row)]) for ver in v]
            links['Document '+str(len(links)+1)]=u
            last=v[-1]
            detail.append('PDF · first observed '+last['seen']+' · publication date unverified · '+str(len(last['rows']))+' candidate rows')
            if len(v)>1:
                changes=delta(v[-2]['rows'],last['rows'])
                detail.extend(k+' '+', '.join(a[:10]) for k,a in changes.items() if a)
        rows.append(dict(company=name,tier=scope.get(name,{}).get('tier','Unresolved'),owner=owner,relationship=r.get('relationship','Acquisition' if owner else ''),eligible=not r.get('exclude_commercial'),direct=bool(c.get('pipeline_url')),news_ok=ok,news=state,access=reason if not ok else '',pipeline=pipeline,notes=' '.join(filter(None,detail)),links=dedup(links),exposure=split_status(profile.get('programs',[])),filing_available=bool(f)))
    if not rows or len(rows)!=len(directory) or set(news)!=set(directory):raise ValueError('Source directory mismatch')
    eligible=[r for r in rows if r['eligible']]
    metrics=dict(total=len(rows),news=sum(r['news_ok'] for r in rows),configured=sum(r['direct'] for r in rows),eligible=len(eligible),eligible_news=sum(r['news_ok'] for r in eligible),eligible_pipeline=sum(r['direct'] for r in eligible),pipeline_read=sum(r['pipeline']=='Pipeline page read' for r in rows))
    us=[r for r in rows if r['tier']=='US listed']
    metrics.update(us_total=len(us),us_news=sum(r['news_ok'] for r in us),us_pages=sum(r['pipeline']=='Pipeline page read' for r in us),us_filings=sum(r['filing_available'] for r in us))
    history[stamp]=metrics
    save('data/source_trends.json',history)
    save('data/source_documents.json',archive)
    save(site/'data/source-monitor.json',dict(asof=stamp,metrics=metrics,rows=rows,history=history))
    def ratio(a,b):return f'{a}/{b} ({100*a/b:.1f}%)' if b else '—'
    def cell(s):return '<td>'+escape(str(s))+'</td>'
    def row(r):
        links=' · '.join(f'<a href="{escape(u)}" rel="noreferrer">{escape(k)}</a>' for k,u in r['links'].items())
        return '<tr>'+''.join(cell(v) for v in [r['company'],r['tier']+' '+r['relationship']+' '+r['owner'],r['news']+' '+r['access'],r['pipeline'],('Excluded from commercial denominator. ' if not r['eligible'] else '')+r['notes']])+'<td>'+links+'</td></tr>'
    table=''.join(row(r) for r in rows)
    trend=''.join('<li>'+d+' · News '+ratio(m['news'],m['total'])+' · Pipeline URLs '+ratio(m['configured'],m['total'])+'</li>' for d,m in sorted(history.items(),reverse=True)[:30])
    section=f"""<section id="source-monitor" style="padding:1rem;min-width:0;max-width:100%;overflow:auto">
<h2>Company source coverage · {stamp}</h2>
<p>News retrieval {ratio(metrics['news'],len(rows))} · Pipeline URLs {ratio(metrics['configured'],len(rows))} · Pipeline pages read {metrics['pipeline_read']}</p>
<p>US listed · Confirmed news {ratio(metrics['us_news'],len(us))} · Pipeline read {ratio(metrics['us_pages'],len(us))} · SEC filing available {metrics['us_filings']} (separate from news)</p>
<p>Commercial denominator after documented exclusions · News {ratio(metrics['eligible_news'],len(eligible))} · Pipeline URLs {ratio(metrics['eligible_pipeline'],len(eligible))}</p>
<details><summary>Collection history</summary><ul>{trend}</ul></details>
<details><summary>Inspect companies, ownership and source gaps</summary>
<p>Search within the open table using Ctrl or Cmd + F. Dates follow the news collection cycle. An accessible page does not establish current development. Parent mentions and filings are separate leads. Document changes are extraction hints only. Absence does not imply discontinuation. No automatic clinical approval or economic ownership assignment.</p>
<div style="overflow:auto;max-height:65vh"><table style="min-width:970px"><thead><tr><th>Organization</th><th>Scope / parent</th><th>News</th><th>Pipeline</th><th>Evidence notes</th><th>Sources</th></tr></thead><tbody>{table}</tbody></table></div></details></section><!--end-monitor-->"""
    h=site/'health/index.html'
    s=re.sub('<section id="source-monitor".*?<!--end-monitor-->','',h.read_text(),flags=re.S)
    if '</main>' not in s:raise ValueError('Missing health page anchor')
    h.write_text(s.replace('</main>',section+'</main>',1))
if __name__=='__main__':
    result=read('site/data/source-monitor.json')
    if result['metrics']['total']!=len(result['rows']) or Path('site/health/index.html').read_text().count('id="source-monitor"')!=1:raise SystemExit('Coverage section mismatch')
    print(result['metrics'])
