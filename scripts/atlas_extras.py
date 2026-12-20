"""Optional scheduled enrichment. Never copy provider credentials into site assets."""
import csv,datetime as dt,json,math,os,re,time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
TODAY=dt.date.today()
def read(path):
    return json.loads(Path(path).read_text())
def request(url,headers=None,body=None):
    with urlopen(Request(url,data=body,headers=headers or {}),timeout=7) as r:
        return json.loads(r.read(3000000))
def valid(x):
    return type(x) in (float,int) and math.isfinite(x)
def quote(rows):
    result=[]
    for r in rows:
        day=dt.date.fromisoformat(r['date'])
        if 0<=(TODAY-day).days<=7 and valid(r.get('price')) and r['price']>0:
            result.append((day.isoformat(),r['price']))
    return max(result,default=None)
def segments(rows,issuer):
    for a in issuer['facts']:
        if a['period']!='annual':continue
        rev=a['v'].get('Revenues') or a['v'].get('RevenueFromContractWithCustomerExcludingAssessedTax')
        if not rev or rev[0]<=0:continue
        for r in rows:
            if r.get('date')!=a['date'] or r.get('reportedCurrency')!='USD' or r.get('period') not in ('FY','annual'):continue
            d=r.get('data')
            if not isinstance(d,dict) or not d or not all(valid(v) and v>=0 for v in d.values()):continue
            if abs(sum(d.values())/1e6-rev[0])<=rev[0]*0.005:
                return dict(date=a['date'],total=rev[0],items={k:v/1e6 for k,v in d.items()})
        break
def enrich(issuers):
    key=os.getenv('FMP_API_KEY','')
    allowed=os.getenv('ATLAS_PUBLISH_FMP')=='yes' and bool(key)
    def enrich_one(i):
        symbol=i.get('ticker') or ''
        if not allowed or not re.fullmatch('[A-Z]{1,6}',symbol):return
        for path,label,parse in [('historical-price-eod/light','quote',quote),('revenue-product-segmentation','segments',lambda x:segments(x,i))]:
            try:
                params=dict(symbol=symbol,apikey=key)
                if label=='segments':params.update(period='annual',limit=3)
                else:params['from']=(TODAY-dt.timedelta(days=8)).isoformat()
                rows=request('https://financialmodelingprep.com/stable/'+path+'?'+urlencode(params))
                if not isinstance(rows,list):continue
                values=parse([x for x in rows if x.get('symbol')==symbol])
                if values:i[label]=values
            except Exception:pass
            finally:time.sleep(.9)
    with ThreadPoolExecutor(2) as pool:list(pool.map(enrich_one,issuers))
    print('Market data enabled',allowed,'recent USD ticker closes',sum('quote' in i for i in issuers),'reconciled product tables',sum('segments' in i for i in issuers))
def expand(issuers):
    lookup={(i['ticker'],i['company']):i for i in issuers}
    with open('data/international_financials.csv',encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            i=lookup.get((row['ticker'],row['company']))
            if i is None:continue
            try:value=float(row['value'])/1e6
            except ValueError:continue
            if valid(value):i.setdefault('international',[]).append([row['period'],row['currency'],row['concept'],value,row['source']])
    enrich(issuers)
    return [{k:x.get(k) for k in ['company','status','reason','sec_url','issuer','ticker']} for x in read('data/financial_discovery.json')['records']]
def diagnostics():
    if not os.getenv('GITHUB_STEP_SUMMARY') or os.getenv('GITHUB_EVENT_NAME') not in ['schedule','workflow_dispatch','push']:return
    results=['### Atlas service checks','No messages sent. A working site key alone does not establish sign-in or delivery.']
    def test(label,fn):
        try:ok=fn()
        except Exception:ok=False
        results.append('- '+label+' — '+('passed' if ok else 'unconfirmed'))
    test('Account configuration',lambda:request('https://accounts.neurodrugatlas.com/config',{'Content-Type':'application/json','Origin':'https://neurodrugatlas.com'},b'{}').get('key'))
    for prefix,kind,value in [('resend._domainkey','TXT','p='),('send','CNAME','send.forge.rmta.net'),('rsend','CNAME','rsend.forge.rmta.net')]:
        def check():
            rows=request('https://dns.google/resolve?'+urlencode(dict(name=prefix+'.mail.neurodrugatlas.com',type=kind))).get('Answer',[])
            return any((value in x['data'] and len(x['data'])>80) if kind=='TXT' else x['data'].rstrip('.')==value for x in rows)
        test(prefix+' '+kind,check)
    results.append('DNS checks use the supplied Resend setup. Confirm domain status in Resend. Check the owner dashboard for queue and delivery events.')
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write('\n'.join(results)+'\n')
