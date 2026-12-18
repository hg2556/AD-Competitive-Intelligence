"""Issuer reports sit outside the newsroom and US GAAP metrics."""
from datetime import date
from urllib.parse import quote
import re, math

def current_reports(sub,today):
    r=sub['filings']['recent'];rows=[]
    for i,f in enumerate(r['form']):
        if f not in ('6-K','8-K','6-K/A','8-K/A'):continue
        dt=date.fromisoformat(r['filingDate'][i])
        if not 0<=(today-dt).days<=180:continue
        a=r['accessionNumber'][i];doc=r['primaryDocument'][i]
        if not doc or not re.fullmatch(r'\d{10}-\d{2}-\d{6}',a):continue
        rows.append(dict(form=f,date=str(dt),accession=a,items=(r.get('items') or ['']*len(r['form']))[i],
                         source=f"https://www.sec.gov/Archives/edgar/data/{int(sub['cik'])}/{a.replace('-','')}/{quote(doc)}"))
    return sorted(rows,key=lambda x:x['date'],reverse=True)[:24]

def international(data,filings):
    return annual_values(data,filings,'ifrs-full')+annual_values(data,filings,'us-gaap')
def annual_values(data,filings,taxonomy):
    metrics=['CashAndCashEquivalents','Assets','Liabilities','Equity','Revenue','RevenueFromContractsWithCustomers','ResearchAndDevelopmentExpense','ProfitLoss','CashFlowsFromUsedInOperatingActivities']
    if taxonomy=='us-gaap':metrics=['CashAndCashEquivalentsAtCarryingValue','Assets','Liabilities','StockholdersEquity','Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','ResearchAndDevelopmentExpense','NetIncomeLoss','NetCashProvidedByUsedInOperatingActivities']
    result=[]
    for filing in filings:
        if filing['form'] not in ('20-F','40-F','20-F/A','40-F/A'):continue
        by_currency={}
        for i,metric in enumerate(metrics):
            for currency,rows in data.get('facts',{}).get(taxonomy,{}).get(metric,{}).get('units',{}).items():
                if not re.fullmatch('[A-Z]{3}',currency):continue
                values=set()
                for row in rows:
                    if row.get('accn')!=filing['accn'] or row.get('end')!=filing['end'] or row.get('form')!=filing['form']:continue
                    if i<4 and row.get('start'):continue
                    if i>=4:
                        if not row.get('start') or not 350<=(date.fromisoformat(row['end'])-date.fromisoformat(row['start'])).days+1<=380:continue
                    if type(row.get('val')) in (float,int) and math.isfinite(row['val']):values.add((row.get('start'),row['val']))
                if len(values)==1:
                    start,value=values.pop()
                    by_currency.setdefault(currency,{})[metric]={'value':value,'start':start}
        for unit,facts in by_currency.items():result.append(dict(**filing,taxonomy=taxonomy,currency=unit,metrics=facts))
    return result
