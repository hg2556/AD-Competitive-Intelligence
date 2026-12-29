"""Join evidence at its original scope. Never change the curated dataset."""
from ad_common import ROOT, DATA, NOW, read, write, drugs, norm, config, sheet
import json,re,math,calendar,os
from pathlib import Path
from datetime import date,timedelta
from urllib.parse import urlsplit
from collections import Counter,defaultdict

def valid_date(v):
    try:return date.fromisoformat(v)
    except (TypeError,ValueError):return None

def exposure(end,groups):
    """Cash-only scenario at statement date using reported operating outflow."""
    bal=groups.get('balance_sheet',{}).get('facts',{})
    cash=bal.get('CashAndCashEquivalentsAtCarryingValue',{})
    if not valid_date(end) or cash.get('end')!=end or cash.get('val',-1)<0:return None
    for group in ('year_to_date','annual','quarter'):
        cf=groups.get(group,{}).get('facts',{}).get('NetCashProvidedByUsedInOperatingActivities',{})
        start=valid_date(cf.get('start'))
        if not start or cf.get('end')!=end or cf.get('accn')!=cash.get('accn') or not cf.get('accn'):continue
        duration=(valid_date(end)-start).days+1
        if not 75<=duration<=380 or cf.get('val',0)>=0:return None
        burn=-cf['val']*365.25/(12*duration)
        months=cash['val']/burn
        return dict(burn=round(burn),months=round(months,1),band='Under 12' if months<12 else '12–24' if months<=24 else 'Over 24',start=str(start),end=end,period=group)
    return None

def catalysts(trials,manual,today):
    rows=[]
    for t in trials:
        pc=t.get('primary_completion') or {}
        if not isinstance(pc,dict) or pc.get('type')!='ESTIMATED' or t.get('status') not in ('RECRUITING','NOT_YET_RECRUITING','ACTIVE_NOT_RECRUITING','ENROLLING_BY_INVITATION'):continue
        d=pc.get('date') or ''
        dt=valid_date(d+'-01' if len(d)==7 else d)
        if not dt:continue
        last=dt.replace(day=calendar.monthrange(dt.year,dt.month)[1]) if len(d)==7 else dt
        if last<today:continue
        rows.append(dict(date=d,kind='Estimated primary completion',name=t.get('title'),company=t.get('company'),source=t.get('source'),id=t['nct_id'],phase=t.get('phase'),status=t.get('status')))
    for r in manual:
        if not all(r.get(k) for k in ('name','kind','company','date','source','as_of')) or not valid_date(r['date']) or not valid_date(r['as_of']) or valid_date(r['as_of'])>today or not r['source'].startswith('https://'):raise ValueError('Invalid reviewed event')
        if valid_date(r['date'])>=today:rows.append(r)
    return sorted(rows,key=lambda x:x['date'])

def fingerprint(r):
    title=norm(r.get('title'))
    dt=str(r.get('published') or r.get('date') or '')[:10]
    link=str(r.get('source') or '').split('#')[0].rstrip('/')
    return (norm(r.get('company')),title,dt if valid_date(dt) else link or r.get('id'))

def main():
    today=date.fromisoformat(NOW[:10])
    from search_order import patch,program_groups
    h=program_groups(patch((ROOT/'index.html').read_text()))
    src=Path(__file__).with_name('platform.js').read_text()
    src+='\n'+Path(__file__).with_name('evidence_center.js').read_text()
    h=h.replace('>Active / reported ongoing</span>','>Active · curated label</span>').replace("'Loaded registry trials','Trial monitor'","'Loaded trials incl. local','Trial monitor'")
    marker='// Restore deep links before loading the live databases.'
    if marker not in h:raise ValueError('Check current index navigation before upgrading')
    h=re.sub(r'/\* AD-UPGRADE-START \*/.*?/\* AD-UPGRADE-END \*/\n?', '',h,flags=re.S)
    h=h.replace(marker,'/* AD-UPGRADE-START */\n'+src+'\n/* AD-UPGRADE-END */\n'+marker,1)
    trials=read('clinical_trials.json','trials',True)
    records=drugs()
    jobs={r['id']:r for r in read('pipeline_update_queue.json',required=True)}
    if len(jobs)!=len(records) or len({r['Program ID'] for r in records})!=len(records):raise ValueError('Program and review IDs disagree')
    audit=json.loads((DATA/'company_audit.json').read_text())
    hints=defaultdict(set)
    for reason,company,text in audit['issues']:
        if reason=='Potential missing trial link':
            candidate,nct=text.rsplit(' ',1);hints[(norm(company),candidate)].add(nct)
    plus=json.loads((DATA/'evidence_center.json').read_text())
    by_program={x['program']:x for x in plus['science']}
    coverage=read('source_coverage.json',required=True)
    profiles={norm(r['company']):r for r in coverage if r.get('collector_entry')}
    queue=[]
    for p in records:
        r=jobs[p['Program ID']]
        if r['candidate']!=p['Candidate / asset'] or r.get('curated_status')!=p['Program status']:raise ValueError('Rebuild stale evidence queue')
        names=[norm(x) for x in re.split(r'\s+/\s+|;\s*',p['Developer / company'] or '')]
        links=sorted(set().union(*(hints[(x,r['candidate'])] for x in names)))
        led=r.get('company_evidence_leads',[])
        old='baseline' in str(p['Program status']).lower()
        pending=r.get('reconciliation_flags',[])
        state='Conflict' if pending else 'Trial link' if links else 'Baseline' if old else 'Evidence lead' if led else 'Recorded'
        queue.append(dict(id=r['id'],name=r['candidate'],company=p['Developer / company'],state=state,baseline=old,stage=p['Latest documented stage'],status=p['Program status'],asof=p['Stage/status source date'],url=p['Stage evidence URL'],flags=pending,links=links,leads=led,trials=r['registry_evidence'],monitor=[profiles[x]['news_status'] for x in names if x in profiles]))
    for item in queue:
        x=by_program[item['id']]
        item['links']=[r['trial'] for r in plus['links'] if r['program']==item['id']]
        item['trials']=[dict(plus['studies'][n],last_update=plus['studies'][n]['posted']) for n in re.findall(r'NCT[0-9]{8}',x['trials'])]
        if item['links'] and item['state']!='Conflict':item['state']='Trial link'
    queue.sort(key=lambda r:(['Conflict','Trial link','Baseline','Evidence lead','Recorded'].index(r['state']),r['name']))
    issuers=[]
    for r in read('company_financials.json'):
        end=(r.get('latest_report') or {}).get('end')
        current=bool(valid_date(end) and 0<=(today-valid_date(end)).days<=180 and r.get('reported_facts') and r.get('source_status') not in ('fetch_failed','not_revalidated'))
        issuers.append(dict(company=r['company'],ticker=r.get('ticker'),end=end,current=current,history=r.get('history',[]),
              cash=exposure(end,r.get('period_groups',{})) if current else None,filings=r.get('filings',[]),source=r.get('source'),status=r.get('review_status')))
    events=catalysts(trials,config('reviewed_events.json',[]),today)
    articles={}
    for r in read('company_news.json','articles',True):
        key=fingerprint(r)
        a=articles.setdefault(key,dict(company=r.get('company'),title=r.get('title'),date=r.get('published'),sources=[]))
        if r.get('source') and r['source'] not in a['sources']:a['sources'].append(r['source'])
    health=json.loads((DATA/'validation_report.json').read_text())
    if not health.get('passed'):raise ValueError('Validation failed')
    monitored=list(profiles.values())
    status=dict(monitored=len(monitored),retrieved=sum(r['news_status']=='retrieved' for r in monitored),configured=sum(r['news_status']!='unconfigured' for r in monitored),warnings=health.get('warnings',[]),issues=audit['issues'],timestamps=audit['source_dates'],jobs=json.loads(os.getenv('AD_STEP_HEALTH','{}')))
    d=dict(updated=NOW,queue=queue,events=events,issuers=issuers,health=status,articles=sorted(articles.values(),key=lambda r:r['date'] or '',reverse=True))
    target=DATA/'platform.json'
    tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,allow_nan=False));tmp.replace(target)
    (ROOT/'index.html').write_text(h)
    print('Programs',len(queue),'Events',len(events),'Issuers',len(issuers),'News groups',len(articles))
if __name__=='__main__':main()
