from ad_common import ROOT,DATA,read,write,config,NOW,drugs,ncts,norm,sheet
from evidence_review import found,day,export
import json,re
from collections import Counter
from datetime import date

def history(previous,entry):
    earlier=[r for r in previous if r['time']<entry['time']]
    prev=earlier[-1] if earlier else None
    dropped=sorted(set(prev['companies'])-set(entry['companies'])) if prev else []
    gained=sorted(set(entry['companies'])-set(prev['companies'])) if prev else []
    diff=entry['retrieved']-prev['retrieved'] if prev else 0
    entry=dict(entry,lost=dropped,gained=gained,delta=diff,regression=diff<=-3 or bool(prev and entry['configured']<prev['configured']))
    return (earlier+[entry])[-180:]

def build():
    coverage=json.loads((DATA/'source_coverage.json').read_text())
    news=json.loads((DATA/'company_news.json').read_text())
    finance=read('company_financials.json')
    screened=json.loads((DATA/'scientific_assessments.json').read_text())
    trials=read('clinical_trials.json','trials',True)
    reg={x['nct_id']:x for x in read('registry_checks.json')}
    events=read('filing_evidence.json')
    statuses={x['company']:x for x in news['source_status']}
    received=sorted(n for n,s in statuses.items() if s['items_retrieved'])
    if len(received)!=coverage['metrics']['news_retrieved']:raise ValueError('Mismatched source snapshots')
    monitor=coverage['metrics']['collector_entries']
    configured=sum(x['collector_entry'] and x['news_status']!='unconfigured' for x in coverage['records'])
    relevant=sum(bool(x.get('relevant_items')) for x in statuses.values())
    point=dict(time=coverage['last_updated'],companies=received,retrieved=len(received),configured=configured,total=monitor,relevant=relevant,pipelines=coverage['metrics']['pipeline_checked'])
    old=read('retrieval_history.json') or config('coverage_seed.json',[])
    hist=history(old,point);write('retrieval_history.json',hist)
    if hist[-1]['regression']:print('::warning::News source regression. Review data/news_gaps.csv')
    previous={n:r['time'] for r in hist for n in r['companies']}
    errors=[]
    for n,s in statuses.items():
        if n in received:continue
        err=Counter(t['error'].split(':')[0] for t in s['attempts'] if t.get('error'))
        errors.append(dict(company=n,status=s['status'],last_success=previous.get(n) or s.get('last_success_at'),errors=str(dict(err)),source=s.get('source'),recently_lost=n in hist[-1]['lost']))
    export('news_gaps.csv',errors)
    annual=[dict(company=r['company'],ticker=r['ticker'],**f) for r in finance for f in r.get('international',[])]
    reports=[dict(company=r['company'],ticker=r['ticker'],**f) for r in finance for f in r.get('current_reports',[])]
    export('international_financials.csv',[dict(company=r['company'],ticker=r['ticker'],period=r['end'],form=r['form'],taxonomy=r['taxonomy'],currency=r['currency'],concept=metric,value=f['value'],start=f['start'],source=r['url']) for r in annual for metric,f in r['metrics'].items()])
    h=(ROOT/'index.html').read_text()
    deals=json.JSONDecoder().raw_decode(h.split('const dealRows = ')[1])[0]
    owner=config('ownership_evidence.json',[])
    aliases={'VG-3927':['SAR448851'],'ALIA-1758':['ABBV-1758'],'ACU193':['Sabirnetug'],'ALZ-801':['Valiltramiprosate'],'ITI-1284':['ITI-1284-ODT-SL']}
    track=[]
    for r in deals:
        buyer,seller=r[1:3]
        evidence=next((o for o in owner if o['seller']==seller and o['buyer']==buyer and r[3]=='Company acquisition'),None)
        ref=evidence['date'] if evidence else r[0]
        codes=[x.strip() for x in r[5].split(' / ') if x and 'undisclosed' not in x.lower()]
        codes+=sum([aliases.get(k,[]) for k in codes],[])
        matches=[]
        for t in trials:
            if (t.get('last_update') or '')<=ref:continue
            if any(found(k,t['title']+' '+' '.join(t.get('interventions',[]))) for k in codes):matches.append(dict(id=t['nct_id'],date=t['last_update'],sponsor=t.get('company'),status=t['status'],source=t['source']))
        track.append(dict(date=r[0],buyer=buyer,seller=seller,kind=r[3],asset=r[5],stage=r[6],upfront=r[9],contingent=r[10],total=r[11],source=r[13],completion=evidence,updates=sorted(matches,key=lambda x:x['date'],reverse=True)))
    curated=sheet('MOA Failure Comparisons')
    fite=read('fite_intelligence.json')
    candidates=config('fite_candidates.json',[])
    notes=config('scientific_context.json',{})
    for x in candidates:
        if x['decision'] not in ('pending','approved','rejected'):raise ValueError('FITE decision')
        if x['decision']=='approved' and not (x.get('reviewer') and day(x.get('reviewed_on')) and day(x['reviewed_on'])<=date.today()):raise ValueError('FITE approval needs reviewer and date')
        x['evidence']=notes[x['from']][1];x['comparison']=reg.get(x['trial'],{})
    if len(set(r['id'] for r in candidates))!=len(candidates):raise ValueError('Repeated FITE candidate')
    p=drugs();active={'RECRUITING','ACTIVE_NOT_RECRUITING','ENROLLING_BY_INVITATION'}
    ongoing=[r['Program ID'] for r in p if any(reg.get(n,{}).get('status') in active and not reg[n].get('error') for n in ncts(r['NCT IDs']))]
    metrics=dict(confirmed_registry_links=ongoing,baseline=screened['summary']['baseline'],curated=len(curated),fite_rows=len(fite),current_leads=sum(bool(x.get('current_input')) for x in fite),with_peer=sum(bool(x.get('possible_successor')) for x in fite),approved=sum(x['decision']=='approved' for x in candidates),pending=sum(x['decision']=='pending' for x in candidates),trials=len(trials))
    payload=dict(metrics=metrics,fite=candidates,history=hist[-30:],gaps=errors,annual=annual,reports=sorted(reports,key=lambda x:x['date'],reverse=True),filings=events,deals=track,science=screened['records'],links=screened['links'],studies=reg)
    write('evidence_center.json',[],**payload)
    print(metrics,'Trial matches',sum(len(r['updates']) for r in track),'annual',len(annual),'SEC forms',len(reports))
if __name__=='__main__':build()
