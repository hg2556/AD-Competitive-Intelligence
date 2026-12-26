"""Period-aligned SEC financial intelligence; compatible with existing website."""
from ad_common import *
from issuer_evidence import current_reports,international
from datetime import date
import math
from market_listing import INDEX as EXCHANGE_INDEX, exchange_index, match

FORMS={'10-K','10-Q','10-K/A','10-Q/A'}
BAL={
 'CashAndCashEquivalentsAtCarryingValue':['CashAndCashEquivalentsAtCarryingValue'],
 'ShortTermInvestments':['ShortTermInvestments','ShortTermInvestmentsAvailableForSale','MarketableSecuritiesCurrent'],
 'ShortTermBorrowings':['ShortTermBorrowings','ShortTermDebtCurrent'],
 'LongTermDebtCurrent':['LongTermDebtCurrent'],
 'LongTermDebtNoncurrent':['LongTermDebtNoncurrent']}
FLOW={k:[k] for k in ('NetCashProvidedByUsedInOperatingActivities','ResearchAndDevelopmentExpense','OperatingExpenses')}
for k in ('Assets','AssetsCurrent','Liabilities','LiabilitiesCurrent','StockholdersEquity','AccountsPayableCurrent','AccumulatedDeficit','MarketableSecuritiesNoncurrent'):
    BAL[k]=[k]
for k in ('Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','NetIncomeLoss','GeneralAndAdministrativeExpense','SellingGeneralAndAdministrativeExpense','OperatingIncomeLoss','NetCashProvidedByUsedInInvestingActivities','NetCashProvidedByUsedInFinancingActivities','PaymentsToAcquirePropertyPlantAndEquipment','ShareBasedCompensation'):
    FLOW[k]=[k]
TODAY=date.today()

def day(s):
    try:return date.fromisoformat(s)
    except (ValueError,TypeError):return None

def reports(sub):
    r=sub.get('filings',{}).get('recent',{}); out=[]
    for f,e,d,a in zip(*(r.get(k,[]) for k in ('form','reportDate','filingDate','accessionNumber'))):
        if f in FORMS and day(e) and day(d) and day(e)<=day(d)<=TODAY:
            out.append(dict(form=f,end=e,filed=d,accn=a))
    return sorted(out,key=lambda x:(x['end'],x['filed']),reverse=True)

def candidates(facts,tags,end,accessions,unit='USD'):
    for tag in tags:
        for r in facts.get(tag,{}).get('units',{}).get(unit,[]):
            v=r.get('val'); filed=day(r.get('filed'))
            if r.get('end')==end and r.get('accn') in accessions and r.get('form') in FORMS and filed and filed<=TODAY and isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v):
                yield dict(r,concept=tag,unit=unit)

def choose(rows,kind):
    valid=[]
    for r in rows:
        s,e=day(r.get('start')),day(r.get('end'))
        n=(e-s).days+1 if s and e else None
        if kind=='instant': ok=not r.get('start')
        elif kind=='quarter': ok=n is not None and 75<=n<=105
        elif kind=='annual': ok=n is not None and 350<=n<=380
        else: ok=n is not None and 75<=n<=300
        if ok:valid.append(dict(r,period_type=kind,duration_days=n))
    if not valid:return None
    if kind=='ytd':
        longest=max(x['duration_days'] for x in valid); valid=[x for x in valid if x['duration_days']==longest]
    latest=max(x['filed'] for x in valid); valid=[x for x in valid if x['filed']==latest]
    # Conflicting values within the selected filing/period are not resolved by guessing.
    if len({(x['val'],x.get('start'),x['end']) for x in valid})>1:return None
    return valid[0]

def cover(facts):
    """Dated cover-page values from the issuer's own filing. Not a live market quote."""
    out={}
    for key,tag,unit in [('public_float','EntityPublicFloat','USD'),('shares_outstanding','EntityCommonStockSharesOutstanding','shares')]:
        rows=[r for r in facts.get(tag,{}).get('units',{}).get(unit,[]) if day(r.get('end')) and day(r.get('filed')) and day(r['filed'])<=TODAY and isinstance(r.get('val'),(int,float)) and not isinstance(r['val'],bool) and r['val']>0]
        if not rows:continue
        latest=max((r['end'],r['filed']) for r in rows)
        rows=[r for r in rows if (r['end'],r['filed'])==latest]
        # Share classes are reported separately. Do not guess a total.
        if len({r['val'] for r in rows})==1:
            out[key]={k:rows[0].get(k) for k in ('val','end','filed','form','accn')}
    return out

def aligned(facts,filings):
    if not filings:return {},{},None,['No supported periodic filing']
    anchor=filings[0]; end=anchor['end']; warnings=[]; flat={}; groups={}
    if (TODAY-day(end)).days>180:return {},{},anchor,['Latest periodic report older than 180 days; current figures withheld']
    def group(name,metrics,report,kind):
        if not report:return
        e=report['end']; acc={x['accn'] for x in filings if x['end']==e and x['form'].split('/')[0]==report['form'].split('/')[0]}
        values={}
        for metric,tags in metrics.items():
            # Prefer canonical tag; alternatives are individually disclosed, not summed.
            for tag in tags:
                rows=list(candidates(facts,[tag],e,acc))
                v=choose(rows,kind)
                if v is not None:
                    values[metric]=v;break
                if rows:break # ambiguous canonical fact: do not substitute another concept
        groups[name]={'end':e,'facts':values,'missing_metrics':sorted(set(metrics)-set(values))}
        return values
    base=group('balance_sheet',BAL,anchor,'instant') or {};flat.update(base)
    annual=next((x for x in filings if x['form'].startswith('10-K')),None)
    if annual and (TODAY-day(annual['end'])).days<=550:group('annual',FLOW,annual,'annual')
    if anchor['form'].startswith('10-Q'):
        q=group('quarter',FLOW,anchor,'quarter') or {}; y=group('year_to_date',FLOW,anchor,'ytd') or {}
        # Legacy view shows one fact per metric; start/end retained for explicit duration.
        for k in FLOW:
            if k in q:flat[k]=q[k]
            elif k in y:flat[k]=y[k]
    else:flat.update(groups.get('annual',{}).get('facts',{}))
    for k in sorted(set(BAL)|set(FLOW)):
        if k not in flat:warnings.append(k+' unavailable for current reporting period; not zero')
    return flat,groups,anchor,warnings

import csv
from collections import Counter
from urllib.parse import quote

INDEX='https://www.sec.gov/files/company_tickers.json'
# Short or particularly ambiguous names need a known SEC identity.
PINS={'Merck':310158,'GSK':1131399,'Prothena':1559053,'Novo Nordisk':353278,
      'uniQure':1590560,'Voyager Therapeutics':1640266}
PRIMARY={'BioVie':('BIVI',1580149),'Bristol Myers Squibb':('BMY',14272),
         'Grifols':('GRFS',1438569),'NeuroSense Therapeutics':('NRSN',1875091),
         'NewAmsterdam Pharma':('NAMS',1936258),'Eli Lilly':('LLY',59478)}
def legal(s):
    s=norm(s.replace('&',' and '))
    suffix=r' (?:incorporated|inc|corporation|corp|plc|public ltd co|limited|ltd|company|co|ag|s a|sa|n v|nv|a s|llc)$'
    while re.search(suffix,s):s=re.sub(suffix,'',s)
    return s

def inputs():
    manual=config('companies.json',[])
    directory=read('source_directory.json')
    if not directory:directory=config('company_sources.json',[])
    universe=read('company_universe.json')
    if not directory and not universe:raise ValueError('Missing company discovery inputs')
    people={}
    for origin,items in [('manual',manual),('monitored',directory),('registry',universe)]:
        for r in items:
            n=(r.get('canonical_company') if origin=='monitored' else None) or r.get('company')
            if not n or not n.strip():continue
            n=n.strip()
            p=people.setdefault(norm(n),dict(company=n,origins=[],tickers=[],classification='',listing='',parent=''))
            if origin not in p['origins']:p['origins'].append(origin)
            t=str(r.get('ticker') or '').strip().upper()
            if t and t not in ('—','-','UNKNOWN','N/A') and t not in p['tickers']:p['tickers'].append(t)
            for field,key in [('classification','classification'),('listing','listing_status'),('parent','parent_company')]:
                if r.get(key):p[field]=r[key]
    # Other named parties and registry investigators are identity leads only.
    extra=set()
    if (ROOT/'index.html').exists():
        for tab,col in [('Company Index',0),('AD Pipeline',2),('Preclinical Watch',1),('Change Log',2),('MOA Failure Comparisons',2),('MOA Failure Comparisons',7)]:
            for r in sheet(tab):
                extra.update(re.split(r'\s+/\s+|\s*;\s*',list(r.values())[col] or ''))
        html=(ROOT/'index.html').read_text()
        if 'const dealRows = ' in html:
            for row in json.JSONDecoder().raw_decode(html.split('const dealRows = ')[1])[0]:
                extra.update(row[1:3])
    for filename,key in [('company_news','articles'),('unified_intelligence','records'),('clinical_trials','trials'),('deal_intelligence','records'),('sec_filings','filings')]:
        extra.update(r.get('company') for r in read(filename+'.json',key))
    for n in sorted(str(x).strip() for x in extra if x):
        if norm(n) in ('bms','ionis','j j','public market investors','unknown','n a','not disclosed','not specified','none',''):continue
        people.setdefault(norm(n),dict(company=n,origins=['website lead'],tickers=[],classification='',listing='',parent=''))
    return list(people.values())

def resolve(people,index,prior=None,overrides=None):
    names=defaultdict(set); byid=defaultdict(dict); symbols=defaultdict(set)
    for x in index.values():
        i=int(x['cik_str']);t=x['ticker'].upper()
        names[legal(x['title'])].add(i);byid[i][t]=x['title'];symbols[t].add(i)
    if not byid:raise ValueError('Empty SEC ticker index')
    out=[]
    for p in people:
        n=p['company'];key=legal(n); ids=names.get(key,set())
        ticks=set(p['tickers']); hinted=set().union(*(symbols[t] for t in ticks))
        pin=(overrides or {}).get(n,PINS.get(n))
        if n in PRIMARY and n not in (overrides or {}):
            ticker,pin=PRIMARY[n]
            if pin not in symbols[ticker]:pin=-1
            else:ticks.add(ticker)
        reason='exact legal name'
        issue=''
        if pin is not None:
            if pin==0:issue='excluded by review'
            elif pin not in byid:issue='approved CIK absent from SEC index'
            else:ids={pin};reason='approved CIK'
        elif p['parent'] or re.search('acquired|private',str(p['classification'])+' '+str(p['listing']),re.I):
            issue='review ownership or listing'
        elif not ids:issue='ticker and name disagree' if hinted else 'no exact SEC identity'
        elif len(ids)!=1:issue='ambiguous legal name'
        elif len(key.replace(' ',''))<6 and hinted!=ids:issue='short name requires confirmation'
        if not issue and hinted and hinted!=ids:issue='ticker conflict'
        if not issue and (prior or {}).get(norm(n)) not in (None,str(next(iter(ids)))):issue='CIK changed'
        if not issue and p['origins'] in (['registry'],['website lead']) and n not in (overrides or {}) and not (p['origins']==['registry'] and hinted==ids and len(ticks)==1 and re.search(r'\bdeveloper\b',p['classification'],re.I) and not re.search(r'unverified|pending|needs|review|unconfirmed',p['classification']+' '+p['listing'],re.I)):
            issue='confirm relevance and identity'
        r=dict(p,status='review',reason=issue or reason,candidates=[
            dict(cik=str(i),title=next(iter(byid[i].values())),tickers=sorted(byid[i])) for i in sorted(ids|hinted)])
        if not issue:
            i=next(iter(ids));options=sorted(byid[i]);matching=sorted(ticks.intersection(options))
            if len(options)>1 and len(matching)!=1:r['reason']='multiple securities'
            else:
                t=(matching or sorted(options,key=lambda v:(len(v),v)))[0]
                r.update(status='matched',cik=str(i),ticker=t,issuer=byid[i][t],
                         sec_url=f'https://www.sec.gov/edgar/browse/?CIK={i}')
        out.append(r)
    return out

def links(sub,cik):
    recent=sub['filings']['recent'];result=[]
    for j,form in enumerate(recent['form']):
        if form.split('/')[0] not in ('10-Q','10-K','20-F','40-F'):continue
        acc=recent['accessionNumber'][j];filed=recent['filingDate'][j]
        if not day(filed) or day(filed)>TODAY or not re.fullmatch(r'\d{10}-\d{2}-\d{6}',acc):continue
        doc=recent['primaryDocument'][j]
        if not doc:continue
        result.append(dict(form=form,filed=filed,end=recent['reportDate'][j],accn=acc,
            url=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace("-","")}/{quote(doc)}'))
    return sorted(result,key=lambda x:x['filed'],reverse=True)[:12]

def collect(p,get,old):
    i=p['cik'];base=f'CIK{int(i):010d}.json'
    url='https://data.sec.gov/api/xbrl/companyfacts/'+base
    suburl='https://data.sec.gov/submissions/'+base
    row=dict(id=i,company=p['company'],ticker=p['ticker'],checked_at=NOW,reported_facts={},
             source=url,submissions_source=suburl,issuer=p['issuer'],filings=[])
    try:
        sub=get(suburl)
        if int(sub['cik'])!=int(i) or p['ticker'] not in sub.get('tickers',[]):
            raise ValueError('SEC submissions identity mismatch')
        row['filings']=links(sub,i)
        row['current_reports']=current_reports(sub,TODAY)
        periodic=reports(sub)
        row['source_status']='retrieved'
        if not periodic or (row['filings'] and row['filings'][0]['form'].startswith(('20-F','40-F')) and row['filings'][0]['end']>=periodic[0]['end']):
            row['review_status']='Filing links only' if row['filings'] else 'No supported periodic reports'
            if any(x['form'].startswith(('20-F','40-F')) for x in row['filings']):
                try:
                    foreign=get(url)
                    if int(foreign['cik'])!=int(i):raise ValueError('SEC facts identity mismatch')
                    row['international']=international(foreign,row['filings'])
                    if row['international']:row['review_status']='International annual figures, separate from current 10-Q/10-K'
                except Exception as error:
                    row['ifrs_error']=str(error)[:150]
                    print('::warning::International facts unavailable for '+p['ticker'])
        else:
            data=get(url)
            if int(data['cik'])!=int(i):raise ValueError('SEC facts identity mismatch')
            row['market']=cover(data['facts'].get('dei',{}))
            flat,groups,anchor,warnings=aligned(data['facts'].get('us-gaap',{}),periodic)
            row.update(reported_facts=flat,period_groups=groups,latest_report=anchor,warnings=warnings,
                       review_status='Period aligned' if flat else 'No current supported financial facts')
            row['history']=[]
            for end in sorted({x['end'] for x in periodic},reverse=True)[:8]:
                selected=[x for x in periodic if x['end']==end]
                accessions={x['accn'] for x in selected}
                kinds=['annual'] if selected[0]['form'].startswith('10-K') else ['quarter','ytd']
                history={}
                for metric,tags in {**BAL,**FLOW}.items():
                    for tag in tags:
                        choices=list(candidates(data['facts'].get('us-gaap',{}),[tag],end,accessions))
                        if not choices:continue
                        for kind in (['instant'] if metric in BAL else kinds):
                            v=choose(choices,kind)
                            if v:history.setdefault(kind,{})[metric]=v
                        break
                shares=choose(candidates(data['facts'].get('us-gaap',{}),['CommonStockSharesOutstanding'],end,accessions,'shares'),'instant')
                if shares:history.setdefault('instant',{})['CommonStockSharesOutstanding']=shares
                if history:row['history'].append(dict(end=end,periods=history))
            for v in flat.values():
                v['filing_url']=next((f['url'] for f in row['filings'] if f['accn']==v['accn']),None)
    except Exception as exc:
        row.update(source_status='fetch_failed',review_status='Retrieval failed',error=str(exc)[:220],reported_facts={})
    if not row['reported_facts']:
        row['prior_snapshot']=old.get('reported_facts') or old.get('prior_snapshot',{})
    if row.get('source_status')=='fetch_failed':
        row['prior_filing_links']=old.get('filings') or old.get('prior_filing_links',[])
        row['prior_history']=old.get('history') or old.get('prior_history',[])
    return row

def export(rows,issuers,preview=False):
    for r in rows:
        if 'cik' not in r:continue
        a=issuers.get(r['cik'],{})
        r['status']='identity only' if preview else ('current facts' if a.get('reported_facts') else a.get('review_status','Pending'))
        r['metrics_available']=len(a.get('reported_facts',{}))
        r['latest_filing']=next(iter(a.get('filings',[])),{})
    tracked=[r for r in rows if 'monitored' in r['origins']]
    summary=dict(organizations=len(rows),monitored=len(tracked),monitored_matched=sum('cik' in r for r in tracked),
                 distinct_issuers=len({r['cik'] for r in rows if 'cik' in r}),
                 review_entries=sum(r['status']=='review' for r in rows),
                 current_issuers=None if preview else sum(bool(r['reported_facts']) for r in issuers.values()),
                 retrieval_failures=None if preview else sum(r['source_status']=='fetch_failed' for r in issuers.values()))
    if preview:(DATA/"financial_discovery.json").write_text(json.dumps(dict(records=rows,metrics=summary,index=INDEX,preview=True),indent=2))
    else:write("financial_discovery.json",rows,metrics=summary,index=INDEX,preview=False)
    target=DATA/'financial_coverage.csv'
    tmp=target.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['Company','Scope','Status','Reason','Ticker','CIK','Issuer','SEC profile','Latest filing','Candidates'])
        for r in rows:
            values=[r['company'],', '.join(r['origins']),r['status'],r['reason'],r.get('ticker',''),r.get('cik',''),
                    r.get('issuer',''),r.get('sec_url',''),r.get('latest_filing',{}).get('url',''),
                    ' | '.join(x['title']+' '+x['cik'] for x in r['candidates'])]
            writer.writerow(["'"+v if v.lstrip().startswith(('=','+','-','@')) else v for v in values])
    tmp.replace(target)
    print(summary)

def run(get,preview=False):
    old={str(r['id']):r for r in read('company_financials.json')}
    previous={norm(r['company']):i for i,r in old.items()}
    for r in read('financial_discovery.json'):
        if r.get('cik'):previous.setdefault(norm(r['company']),r['cik'])
    overrides=config('financial_overrides.json',{})
    if not isinstance(overrides,dict) or any(type(i)!=int or i<0 for i in overrides.values()):
        raise ValueError('Overrides must map names to numeric SEC CIKs or 0')
    rows=resolve(inputs(),get(INDEX),previous,overrides)
    issuers={}
    if preview:export(rows,issuers,True);return
    try:
        listings=exchange_index(get(EXCHANGE_INDEX))
    except Exception:
        listings=None
        print('::warning::SEC exchange index unavailable; retain dated listing evidence only')
    for p in rows:
        i=p.get('cik')
        if i and i not in issuers:
            issuers[i]=collect(p,get,old.get(i,{}))
            listing=match(listings,i,p['ticker'],TODAY) if listings is not None else old.get(i,{}).get('market_listing')
            if listing:issuers[i]['market_listing']=listing
    for i,prior in old.items():
        if i not in issuers:
            issuers[i]={**prior,'source_status':'not_revalidated','review_status':'Historical filing retained; issuer requires revalidation'}
            if listings is not None:
                issuers[i]['market_listing']=match(listings,i,prior.get('ticker'),TODAY)
    errors=[dict(company=r['company'],error=r['error']) for r in issuers.values() if 'error' in r]
    export(rows,issuers)
    if not any(r['reported_facts'] for r in issuers.values()):
        raise RuntimeError('No current SEC facts. Prior financial file retained. Check discovery report.')
    write('company_financials.json',list(issuers.values()),errors=errors,
          skipped=[dict(company=r['company'],ticker=', '.join(r['tickers']),reason=r['reason']) for r in rows if 'cik' not in r and r['origins'] not in (['registry'],['website lead'])],
          note='USD US-GAAP 10-K/10-Q. Check reporting durations. Missing facts are not zero. International annual reports linked separately.',
          freshness_limit_days=180)
    if errors:print(f'::warning::{len(errors)} SEC retrieval failures. See data/financial_discovery.json')

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--preview',action='store_true',help='Resolve identities in a temporary workspace only')
    args=parser.parse_args()
    email=os.environ.get('SEC_EMAIL','').strip()
    if not email:raise SystemExit('SEC_EMAIL required')
    headers={'User-Agent':'ADIntelligenceResearch '+email,'Accept':'application/json'}
    def get(url):
        time.sleep(.35)
        return json.loads(fetch(url,headers,limit=100000000))
    if args.preview:
        import tempfile
        global DATA
        DATA=Path(tempfile.mkdtemp(prefix='ad-finance-'))
        print('Preview output:',DATA)
        # Keep inputs in the repository while redirecting writes.
        run(get,True)
    else:run(get)
if __name__=='__main__':main()
