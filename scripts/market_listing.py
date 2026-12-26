"""Validate listing identity, not price data. SEC exchange index is not a market-data feed."""
from datetime import date
import re

INDEX='https://www.sec.gov/files/company_tickers_exchange.json'
EXCHANGES={'nasdaq':'NASDAQ','nyse':'NYSE','new york stock exchange':'NYSE'}

def key(cik,ticker):
    if not isinstance(ticker,str) or not re.fullmatch(r'[A-Z]{1,5}',ticker):return None
    if not re.fullmatch(r'[0-9]+',str(cik)):return None
    return str(int(cik)),ticker

def exchange_index(payload):
    fields=payload['fields'];rows=payload['data']
    if len(set(fields))!=len(fields) or not {'cik','ticker','exchange'}<=set(fields) or not isinstance(rows,list) or not rows:
        raise ValueError('Invalid SEC exchange index')
    out={}
    for row in rows:
        if not isinstance(row,list) or len(row)!=len(fields):raise ValueError('Invalid SEC exchange row')
        r=dict(zip(fields,row));k=key(r['cik'],r['ticker'])
        if k:out.setdefault(k,set()).add(EXCHANGES.get(str(r['exchange']).strip().lower()))
    if not out:raise ValueError('Empty SEC exchange index')
    return out

def match(index,cik,ticker,asof):
    k=key(cik,ticker)
    if not k:return None
    values=index.get(k,set())
    exchange=next(iter(values)) if len(values)==1 else None
    return dict(cik=k[0],ticker=k[1],exchange=exchange,date=str(asof),source=INDEX,status='matched' if exchange else 'not_matched')

def choose_listing(profile,observed,seeds,asof):
    k=key((profile.get('firm',{}).get('finance') or {}).get('cik'),profile.get('ticker'))
    if not k:return None
    record=observed.get(k) or seeds.get(k)
    if not record or record.get('status')!='matched' or record.get('exchange') not in ('NASDAQ','NYSE'):return None
    if key(record.get('cik'),record.get('ticker'))!=k:return None
    try:
        age=(date.fromisoformat(asof)-date.fromisoformat(record['date'])).days
    except (KeyError,TypeError,ValueError):return None
    if not 0<=age<=180:return None
    source=record.get('source','')
    if source!=INDEX and not re.fullmatch(r'https://www\.sec\.gov/Archives/edgar/data/'+k[0]+r'/[0-9]+/[\w.-]+',source):return None
    return {name:record[name] for name in ('cik','ticker','exchange','date','source','status')}
