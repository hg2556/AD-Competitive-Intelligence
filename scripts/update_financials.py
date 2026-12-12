from ad_common import *
# Optional SEC XBRL retrieval. US-GAAP only; no inferred cash runway.
email=os.environ.get('SEC_EMAIL'); old={r['id']:r for r in read('company_financials.json')}; errors=[]
if not email: raise SystemExit('SEC_EMAIL required')
headers={'User-Agent':'ADIntelligenceResearch '+email,'Accept':'application/json'}
lookup={x['ticker'].upper():x['cik_str'] for x in json.loads(fetch('https://www.sec.gov/files/company_tickers.json',headers)).values()}
for c in config('companies.json',[]):
    ticker=c.get('ticker'); name=c['company']
    if not ticker or ticker.upper() not in lookup: continue
    cik=lookup[ticker.upper()]; key=str(cik); url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json'
    try:
        facts=json.loads(fetch(url,headers,limit=50000000)).get('facts',{}).get('us-gaap',{}); fields={}
        for concept in ['CashAndCashEquivalentsAtCarryingValue','ShortTermBorrowings','LongTermDebtCurrent','LongTermDebtNoncurrent','NetCashProvidedByUsedInOperatingActivities','ResearchAndDevelopmentExpense','OperatingExpenses']:
            records=[r for r in facts.get(concept,{}).get('units',{}).get('USD',[]) if r.get('form') in ('10-K','10-Q','10-K/A','10-Q/A')]
            if records: fields[concept]=max(records,key=lambda r:(r.get('end',''),r.get('filed','')))
        old[key]=dict(id=key,company=name,ticker=ticker,source=url,checked_at=NOW,reported_facts=fields,review_status='Verify reporting periods; no inferred cash runway'); time.sleep(.3)
    except Exception as e: errors.append(dict(company=name,error=str(e)))
write('company_financials.json',list(old.values()),errors=errors,note='Selected US-GAAP issuers only; values may have different reporting periods')
