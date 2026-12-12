"""Period-aligned SEC financial intelligence; compatible with existing website."""
from ad_common import *
from datetime import date
import math

FORMS={'10-K','10-Q','10-K/A','10-Q/A'}
BAL={
 'CashAndCashEquivalentsAtCarryingValue':['CashAndCashEquivalentsAtCarryingValue'],
 'ShortTermInvestments':['ShortTermInvestments','ShortTermInvestmentsAvailableForSale','MarketableSecuritiesCurrent'],
 'ShortTermBorrowings':['ShortTermBorrowings','ShortTermDebtCurrent'],
 'LongTermDebtCurrent':['LongTermDebtCurrent'],
 'LongTermDebtNoncurrent':['LongTermDebtNoncurrent']}
FLOW={k:[k] for k in ('NetCashProvidedByUsedInOperatingActivities','ResearchAndDevelopmentExpense','OperatingExpenses')}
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

def candidates(facts,tags,end,accessions):
    for tag in tags:
        for r in facts.get(tag,{}).get('units',{}).get('USD',[]):
            v=r.get('val'); filed=day(r.get('filed'))
            if r.get('end')==end and r.get('accn') in accessions and r.get('form') in FORMS and filed and filed<=TODAY and isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v):
                yield dict(r,concept=tag,unit='USD')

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

def main():
    email=os.environ.get('SEC_EMAIL'); errors=[]; rows=[]; skipped=[]
    if not email:raise SystemExit('SEC_EMAIL required')
    headers={'User-Agent':'ADIntelligenceResearch '+email,'Accept':'application/json'}
    lookup={x['ticker'].upper():x['cik_str'] for x in json.loads(fetch('https://www.sec.gov/files/company_tickers.json',headers)).values()}
    seen=set(); old={str(r.get('id')):r for r in read('company_financials.json')}
    for c in config('companies.json',[]):
        name=c['company']; ticker=str(c.get('ticker') or '').upper(); cik=lookup.get(ticker)
        if not cik:skipped.append({'company':name,'ticker':ticker,'reason':'No exact SEC ticker match'});continue
        key=str(cik)
        if key in seen:continue
        seen.add(key); url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json'
        row=dict(id=key,company=name,ticker=ticker,source=url,checked_at=NOW,reported_facts={})
        try:
            suburl=f'https://data.sec.gov/submissions/CIK{cik:010d}.json'; sub=json.loads(fetch(suburl,headers));time.sleep(.3)
            facts=json.loads(fetch(url,headers,limit=50000000)).get('facts',{}).get('us-gaap',{});time.sleep(.3)
            flat,groups,anchor,warnings=aligned(facts,reports(sub))
            row.update(reported_facts=flat,period_groups=groups,latest_report=anchor,warnings=warnings,review_status='Period aligned; verify XBRL facts and durations' if flat else 'No current supported financial facts',source_status='retrieved',submissions_source=suburl)
        except Exception as e:
            errors.append(dict(company=name,error=str(e))); row.update(source_status='fetch_failed',review_status='Retrieval failed; prior values withheld from current view',prior_snapshot=old.get(key,{}).get('reported_facts',{}) or old.get(key,{}).get('prior_snapshot',{}))
        rows.append(row)
    write('company_financials.json',rows,errors=errors,skipped=skipped,note='USD US-GAAP 10-K/10-Q only. Exact report period and accession matching; missing values are not zero. Quarterly, YTD and annual groups are separate; legacy view prefers quarter, then YTD. No inferred cash runway.',freshness_limit_days=180)
    print(f'Financials: {len(rows)} issuers, {len(errors)} retrieval failures, {len(skipped)} unmatched entries')
if __name__=='__main__':main()
