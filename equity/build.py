"""Incremental company coverage for the Atlas static release."""
from pathlib import Path
import datetime as dt, json, os, re, hashlib, time, urllib.request as http, urllib.parse as url
import xml.etree.ElementTree as ET
from decimal import Decimal
from collections import defaultdict
here=Path(__file__).parent
site=Path('site')
today=dt.datetime.now(dt.timezone.utc).date().isoformat()
pack=os.getenv('PACK_SEED')
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def data(k):return json.loads((site/'data'/(k+'.json')).read_text())
def norm(s):
    return re.sub(r'[^a-z0-9]+','',re.sub(r'(?:[ ,.]+(?:incorporated|inc|llc|ltd|limited|corp|corporation|plc|a/s)\.?)+$','',s.strip().lower()).replace('&','and'))
def slug(s):return (re.sub('[^a-z0-9]+','-',s.lower()).strip('-')[:58] or 'entry')+'-'+hashlib.sha256(s.encode()).hexdigest()[:9]
def fetch(path,address):
    if pack:return Path(path).read_bytes()
    time.sleep(.35)
    with http.urlopen(http.Request(address,headers={'User-Agent':'NeuroDrugAtlas research contact@neurodrugatlas.com'}),timeout=10) as r:return r.read(30000000)
def trials(n):
    q={'query.spons':n,'pageSize':1000,'sort':'LastUpdatePostDate:desc','fields':'NCTId,BriefTitle,LeadSponsorName,CollaboratorName,Condition,InterventionName,Phase,OverallStatus,PrimaryCompletionDate,LastUpdatePostDate,LocationCountry'}
    res=json.loads(fetch('raw/'+hashlib.sha256(n.encode()).hexdigest()[:12],'https://clinicaltrials.gov/api/v2/studies?'+url.urlencode(q,quote_via=url.quote)))
    if res and 'studies' not in res:raise ValueError()
    names={norm(n)}|{norm(x) for x in {'Merck':['Merck Sharp & Dohme LLC','Merck & Co.'],'Eli Lilly':['Eli Lilly and Company'],'Bristol Myers Squibb':['Bristol Myers Squibb Company']}.get(n,[])}
    out={}
    for row in res.get('studies',[]):
        p=row['protocolSection']
        s=p['sponsorCollaboratorsModule']
        lead=s['leadSponsor']['name']
        match=next((a['name'] for a in s.get('collaborators',[]) if norm(a['name']) in names),None)
        if norm(lead) in names:role='Lead'
        elif match:role='Collaborator · '+match
        else:continue
        i=p['identificationModule']
        t=p['statusModule']
        out[i['nctId']]=[role,lead,i.get('briefTitle'),p.get('conditionsModule',{}).get('conditions',[]),p.get('designModule',{}).get('phases',[]),t.get('overallStatus'),t.get('primaryCompletionDateStruct',{}).get('date'),t.get('lastUpdatePostDateStruct',{}).get('date'),sorted({x['country'] for x in p.get('contactsLocationsModule',{}).get('locations',[]) if x.get('country')}),[x['name'] for x in p.get('armsInterventionsModule',{}).get('interventions',[])]]
    return dict(date=today,rows=out,more=bool(res.get('nextPageToken')),screened=len(res.get('studies',[])))
def filing(f):
    assert re.fullmatch(r'https://www.sec.gov/Archives/edgar/data/[0-9]+/[0-9]+/[\w.-]+',f['url'])
    b=fetch('reports/'+f['accn'],f['url'])
    root=ET.fromstring(b.decode('utf8').lstrip('\ufeff'))
    units={x.get('id'):x.findtext('{*}measure','').split(':')[-1] for x in root.findall('.//{*}unit')}
    ctx={}
    inst={}
    for x in root.findall('.//{*}context'):
        end=x.findtext('.//{*}endDate')
        start=x.findtext('.//{*}startDate')
        if x.findtext('.//{*}instant')==f['end'] and x.find('.//{*}segment') is None and x.find('.//{*}scenario') is None:
            inst[x.get('id')]=('',f['end'],(),0)
        if not start or not end or x.find('.//{*}typedMember') is not None:continue
        days=(dt.date.fromisoformat(end)-dt.date.fromisoformat(start)).days
        lag=(dt.date.fromisoformat(f['end'])-dt.date.fromisoformat(end)).days
        if not (lag==0 or 355<=lag<=375):continue
        if not (75<=days<=105 if f['form']=='10-Q' else 340<=days<=380):continue
        dims=tuple(sorted((m.get('dimension').split(':')[-1],m.text.split(':')[-1]) for m in x.findall('.//{*}explicitMember')))
        ctx[x.get('id')]=(start,end,dims,lag)
    values=defaultdict(set)
    for x in root.findall('.//{*}nonFraction'):
        c=ctx.get(x.get('contextRef'))
        unit=units.get(x.get('unitRef'),'')
        key=x.get('name','').split(':')[-1]
        instant=key in ('Assets','Liabilities','CashAndCashEquivalentsAtCarryingValue','CashAndCashEquivalents','LongTermDebtNoncurrent','ShortTermInvestments','StockholdersEquity')
        if instant:c=inst.get(x.get('contextRef'))
        if not c or not re.fullmatch('[A-Z]{3}',unit):continue
        if not instant and not re.fullmatch('Revenues?|SalesRevenueNet|SalesRevenueGoodsNet|RevenueFromSaleOfGoods|RevenueFromRenderingOfServices|RevenueFromContractWithCustomer(?:Excluding|Including)AssessedTax|RevenueFromCollaborativeArrangementExcludingRevenueFromContractWithCustomer|(?:Net|Product|Royalty|Royalties|Licensing|License|Collaboration|Collaborative|Contract|Service|Other|Milestone|Operating|Commercial|And)+(?:Revenues?|Sales)(?:Net)?|ResearchAndDevelopmentExpense|NetIncomeLoss|ProfitLoss|OperatingIncomeLoss',key):continue
        if c[2] and key in ('ResearchAndDevelopmentExpense','NetIncomeLoss','ProfitLoss','OperatingIncomeLoss'):continue
        if re.search('ProForma|Restatement|Scenario|ConsolidationItems|Elimination|DiscontinuedOperations',str(c[2]),re.I):continue
        raw=''.join(x.itertext()).strip().replace(',','').replace(' ','')
        if not re.fullmatch(r'\d+(?:\.\d+)?',raw):continue
        val=Decimal(x.get('sign','')+raw)*10**int(x.get('scale','0'))
        values[key,unit,c[2],c[3]>0].add((c[0],c[1],float(val)))
    rows=[]
    for (key,unit,dims,prior),items in values.items():
        if prior or len(items)!=1:continue
        a,z,val=next(iter(items))
        other=values.get((key,unit,dims,True),set())
        category='Consolidated' if not dims else 'Markets' if re.search('Geograph|Country|Region|Territor|Countries',str(dims),re.I) else 'Products & partners' if re.search('Product|Service|Drug|Partner|Customer|Brand|Collaboration',str(dims),re.I) else 'Segments & other'
        rows.append([category,key,dims,unit,a,z,val,next(iter(other)) if len(other)==1 else None])
    if not rows:raise ValueError('No eligible facts')
    return dict(url=f['url'],form=f['form'],end=f['end'],accn=f['accn'],rows=rows)
def extra(c):
    raw=json.loads(fetch('reports/'+str(c),'https://data.sec.gov/submissions/CIK%010d.json'%c))
    if int(raw['cik'])!=c:raise ValueError()
    r=raw['filings']['recent']
    docs=[]
    for i,v in enumerate(r['form']):
        if v not in ('10-Q','10-K','20-F','8-K','6-K'):continue
        a=r['accessionNumber'][i]
        docs.append(dict(accn=a,form=v,filed=r['filingDate'][i],end=r['reportDate'][i],url='https://www.sec.gov/Archives/edgar/data/%d/%s/%s'%(c,a.replace('-',''),r['primaryDocument'][i])))
    return dict(issuer=raw['name'],ticker=next(iter(raw.get('tickers',[])),None),filings=docs[:100])
def build():
    universe={x['company']:x for x in data('company_universe')['records']}
    fin={x['company']:x for x in data('company_financials')['records']}
    master=data('master')
    ad={x['nct_id']:x for x in data('clinical_trials')['trials']}
    cache=Path('data/equity-cache.json')
    state={} if pack else json.loads((cache if cache.exists() else here/'seed.json').read_text())
    state={n:state.get(n,{}) for n in universe}
    offline=os.getenv('ATLAS_OFFLINE')=='1' or os.getenv('GITHUB_EVENT_NAME')=='pull_request'
    start=time.monotonic()
    for n in ([] if offline else sorted(state,key=lambda n:state[n].get('attempt','')))[:len(state) if pack else 40]:
        x=state[n]
        if not pack and (time.monotonic()-start>80 or x.get('attempt')==today):continue
        x['attempt']=today
        try:
            v=trials(n)
            if not v['rows'] and x.get('rows'):raise ValueError()
            x.update(v,error=False)
        except Exception:x['error']=True
    mapping=json.loads((here/'issuers.json').read_text())
    for n in sorted(state,key=lambda n:state[n].get('checked','')):
        if n in fin or n not in mapping:continue
        x=state[n]
        if not offline and (pack or (x.get('checked')!=today and time.monotonic()-start<110)):
            x['checked']=today
            try:
                x['supplement']=extra(mapping[n])
                x['sec_date']=today
            except Exception:print('SEC submissions unavailable',n)
        if x.get('supplement'):fin[n]=x['supplement']
    for n,x in state.items():
        f=fin.get(n,{})
        if x.get('issuer')!=f.get('issuer'):x.pop('docs',None)
        x['issuer']=f.get('issuer')
        for forms in [('10-K','20-F'),('10-Q',)]:
            doc=next((i for i in f.get('filings',[]) if i['form'] in forms),None)
            if not doc or offline:continue
            d=x.setdefault('docs',{})
            if d.get(forms[0],{}).get('accn')==doc['accn']:continue
            if not pack and time.monotonic()-start>140:break
            try:d[forms[0]]=filing(doc)
            except Exception:print('Unparsed',n,doc['accn'])
    cache.parent.mkdir(exist_ok=True)
    cache.write_text('{\n'+',\n'.join(dump(k)+':'+dump(v) for k,v in state.items())+'\n}')
    out={}
    linked_rows=defaultdict(list)
    for k,keys in [("science",["company"]),("windows",["company"]),("news",["company"]),("deals",["buyer","seller"])]:
        for v in master.get(k,[]):
            for name in {norm(a) for key in keys for a in str(v.get(key) or "").split(" / ")}:
                if name:linked_rows[k,name].append(v)
    for n,u in universe.items():
        f=fin.get(n,{})
        x=state[n]
        rows=dict(x.get('rows',{}))
        for r in u.get('registry_trials',[]):
            i=r['nct_id']
            t=ad.get(i,{})
            rows.setdefault(i,['Atlas · '+str(r.get('role')),t.get('company'),r.get('title'),t.get('conditions',[]),r.get('phase'),r.get('status'),t.get('primary_completion'),t.get('last_update'),t.get('countries',[]),r.get('interventions')])
        def linked(k,*keys):return linked_rows[k,norm(n)]
        out[n]=dict({k:u.get(k) for k in ('classification','country','parent_company','official_source','pipeline_url','listing_status','classification_evidence')}|x,rows=rows,ticker=f.get('ticker') or u.get('ticker'),facts=f.get('reported_facts',{}),filings=f.get('filings',[])[:10],news=linked('news','company'),deals=linked('deals','buyer','seller'),windows=linked('windows','company'),programs=linked('science','company'))
        out[n].pop('supplement',None)
        p=site/'companies'/slug(n)/'index.html'
        if p.exists() and '/equity/?company=' not in p.read_text():
            p.write_text(p.read_text().replace('</h1>','</h1><p><a href="/equity/?company='+url.quote(n,safe='')+'">Revenue, markets &amp; clinical portfolio →</a></p>',1))
    target=site/'equity'
    target.mkdir(exist_ok=True)
    template=(here/'view.html').read_text().replace('ASOF',today)
    (target/'index.html').write_text(template.replace('/*DATA*/null','null'))
    (target/'directory.json').write_text(dump({n:slug(n) for n in sorted(out)}))
    for n,x in out.items():(target/(slug(n)+'.json')).write_text(dump(x))
    if pack:Path('Company_Research.html').write_text(template.replace('/*DATA*/null',dump(out).replace('<','\\u003c')))
    js=site/'edition.js'
    if js.exists():
        s=js.read_text()
        if 'equity/?company=' not in s:js.write_text(s.replace("sheet(x.company,'<p>'+E(", """sheet(x.company,'<p><a href="/equity/?company='+encodeURIComponent(x.company)+'">Revenue, markets &amp; clinical portfolio →</a></p><p>'+E(""",1))
    p=site/'index.html'
    if js.exists():p.write_text(re.sub(r'edition\.js\?v=[a-f0-9]+','edition.js?v='+hashlib.sha256(js.read_bytes()).hexdigest()[:12],p.read_text()))
    if 'equity-entry' not in p.read_text():p.write_text(p.read_text().replace('</body>','''<script id="equity-entry">(()=>{let i=0,t=setInterval(()=>{let r=document.getElementById('ndaDiscover')?.shadowRoot,b=r?.querySelector('#rail');if(b&&!r.querySelector('#equityLink'))b.insertAdjacentHTML('afterend','<a id="equityLink" style="display:inline-block;padding:12px;color:#056963;font-weight:bold;background:white" href="/equity/">Company research · Revenue, markets &amp; trials →</a>');if(++i>50)clearInterval(t)},300)})()</script></body>''',1))
    print('Company profiles',len(out),'issuer matches',sum(bool(x['issuer']) for x in out.values()))
if __name__=='__main__':build()
