"""Incremental company coverage for the Atlas static release."""
from pathlib import Path
import datetime as dt, json, os, re, hashlib, time, sys, urllib.request as http, urllib.parse as url
import xml.etree.ElementTree as ET
from decimal import Decimal
from collections import defaultdict
here=Path(__file__).parent
sys.path.insert(0,str(here.resolve()))
from portfolio import build_intel
sys.path.insert(0,str((here.parent/"scripts").resolve()))
from market_listing import choose_listing,key
site=Path('site')
today=dt.datetime.now(dt.timezone.utc).date().isoformat()
pack=os.getenv('PACK_SEED')
collect=os.getenv('ATLAS_OFFLINE')!='1' and os.getenv('ATLAS_COLLECT')!='no'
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
    q={'query.spons':n,'pageSize':1000,'sort':'LastUpdatePostDate:desc','fields':'NCTId,BriefTitle,LeadSponsorName,CollaboratorName,Condition,InterventionName,InterventionType,InterventionArmGroupLabel,InterventionOtherName,ArmGroupLabel,ArmGroupType,Phase,OverallStatus,PrimaryCompletionDate,LastUpdatePostDate,LocationCountry'}
    res=json.loads(fetch('raw/'+hashlib.sha256(n.encode()).hexdigest()[:12],'https://clinicaltrials.gov/api/v2/studies?'+url.urlencode(q,quote_via=url.quote)))
    if res and 'studies' not in res:raise ValueError()
    names={norm(n)}|{norm(x) for x in {'Merck':['Merck Sharp & Dohme LLC','Merck & Co.'],'Eli Lilly':['Eli Lilly and Company'],'Bristol Myers Squibb':['Bristol Myers Squibb Company']}.get(n,[])}
    out={};details={}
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
        arms=p.get('armsInterventionsModule',{})
        armtypes={a.get('label'):a.get('type') for a in arms.get('armGroups',[]) if a.get('label')}
        details[i['nctId']]=[dict(name=a.get('name'),type=a.get('type'),aliases=a.get('otherNames',[]),arms=[armtypes.get(label) for label in a.get('armGroupLabels',[])]) for a in arms.get('interventions',[]) if a.get('name')]
        out[i['nctId']]=[role,lead,i.get('briefTitle'),p.get('conditionsModule',{}).get('conditions',[]),p.get('designModule',{}).get('phases',[]),t.get('overallStatus'),t.get('primaryCompletionDateStruct',{}).get('date'),t.get('lastUpdatePostDateStruct',{}).get('date'),sorted({x['country'] for x in p.get('contactsLocationsModule',{}).get('locations',[]) if x.get('country')}),[x['name'] for x in p.get('armsInterventionsModule',{}).get('interventions',[])]]
    return dict(date=today,rows=out,intervention_details=details,more=bool(res.get('nextPageToken')),screened=len(res.get('studies',[])))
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
def unify(rows,db,feed):
    '''One record per company. Alias and division labels from the registry are folded into it.'''
    drugs={x['id']:x for x in db['drugs']}
    out={};aliases={}
    for firm in db['companies']:
        labels=[firm['name'],*(m['name'] for m in firm['members'])]
        parts=[rows[n] for n in labels if n in rows]
        x={}
        for part in parts:
            for k,v in part.items():
                if k in ('rows','news','deals','windows','facts','programs','intervention_details','financial_freshness','withheld_financial_facts','financial_status'):continue
                if x.get(k) in (None,'',[],{}):x[k]=v
        x['rows']={}
        for part in parts:x['rows'].update({k:v for k,v in part['rows'].items() if k not in x['rows'] or x['rows'][k][0].startswith('Atlas')})
        x['intervention_details']={}
        for part in parts:
            for i,v in part.get('intervention_details',{}).items():
                if i in x['rows'] and part['rows'].get(i)==x['rows'][i] and v:
                    x['intervention_details'].setdefault(i,v)
        for k in ('news','deals','windows'):x[k]=list({dump(v):v for part in parts for v in part.get(k,[])}.values())
        financial=next((part for part in parts if part.get('facts')),next((part for part in parts if part.get('withheld_financial_facts')),{}))
        x['facts']=financial.get('facts',{})
        for k in ('financial_freshness','withheld_financial_facts','financial_status'):x[k]=financial.get(k)
        x['programs']=[{k:drugs[i][k] for k in ('id','name','stage','mechanism','status','source','verification')} for i in firm['drugs'] if i in drugs]
        x['calendar']=[c for c in feed['calendar'] if c['company'] in labels or set(c['drugs'])&set(firm['drugs'])][:12]
        x['events']=[r for r in feed['records'] if r['company']==firm['name'] and r['kind'] in ('Company','Financial','Deal','Regulatory')]
        x['filing_register']=[f for f in feed.get('filings',[]) if f['company']==firm['name']]
        x['firm']=firm
        x.setdefault('filings',[])
        for k in ('screened','more','error','date','issuer'):x.setdefault(k,None)
        for k in ('classification','country','ticker'):x[k]=firm.get(k) or x.get(k)
        out[firm['name']]=x
        for n in labels[1:]+[r['former'] for r in firm.get('former',[])]:
            if n!=firm['name']:aliases[n]=firm['name']
    missing=set(rows)-set(out)-set(aliases)
    if missing:raise ValueError('Companies missing from the unified database: '+', '.join(sorted(missing)[:5]))
    return out,aliases
def build():
    universe={x['company']:x for x in data('company_universe')['records']}
    fin={x['company']:x for x in data('company_financials')['records']}
    master=data('master')
    ad={x['nct_id']:x for x in data('clinical_trials')['trials']}
    cache=Path('data/equity-cache.json')
    state={} if pack or not cache.exists() else json.loads(cache.read_text())
    state={n:state.get(n,{}) for n in universe}
    start=time.monotonic()
    # Backfill old retained sponsor rows first; failed attempts rotate rather than starve other companies.
    def priority(n):
        x=state[n]
        direct=any(r[0]=='Lead' for r in x.get('rows',{}).values())
        legacy=direct and not any(a.get('type') for v in x.get('intervention_details',{}).values() for a in v)
        return (0 if legacy and x.get('metadata_attempt')!=today else 1, x.get('metadata_attempt' if legacy else 'attempt',''), n)
    backfill=os.getenv('ATLAS_PORTFOLIO_BACKFILL')=='true'
    queue=[n for n in sorted(state,key=priority) if pack or state[n].get('attempt')!=today or (priority(n)[0]==0)]
    for n in queue[:len(state) if pack else (80 if backfill else 40) if collect else 0]:
        x=state[n]
        if not pack and time.monotonic()-start>(180 if backfill else 80):break
        x['attempt']=today;x['metadata_attempt']=today
        try:
            v=trials(n)
            if not v['rows'] and x.get('rows'):raise ValueError()
            # A successful legacy backfill must not erase previous metadata or retained studies.
            if x.get('rows'):
                v['rows']={**x['rows'],**v['rows']}
                v['intervention_details']={**x.get('intervention_details',{}),**{k:d for k,d in v['intervention_details'].items() if d}}
            x.update(v,error=False)
        except Exception:x['error']=True
    mapping=json.loads((here/'issuers.json').read_text())
    for n in sorted(state,key=lambda n:state[n].get('checked','')):
        if n in fin or n not in mapping:continue
        x=state[n]
        if pack or collect and (x.get('checked')!=today and time.monotonic()-start<(210 if backfill else 110)):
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
            if not doc:continue
            d=x.setdefault('docs',{})
            if d.get(forms[0],{}).get('accn')==doc['accn']:continue
            if not pack and (not collect or time.monotonic()-start>(240 if backfill else 140)):break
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
        out[n]=dict({k:u.get(k) for k in ('classification','country','parent_company','official_source','pipeline_url','listing_status','classification_evidence')}|x,rows=rows,ticker=f.get('ticker') or u.get('ticker'),facts=f.get('reported_facts',{}),financial_freshness=f.get('freshness',{}),withheld_financial_facts=f.get('withheld_financial_facts',[]),financial_status=f.get('review_status'),filings=f.get('filings',[])[:10],news=linked('news','company'),deals=linked('deals','buyer','seller'),windows=linked('windows','company'),programs=linked('science','company'))
        out[n].pop('supplement',None)
    db=data('atlas_db')
    out,aliases=unify(out,db,data('feed'))
    observations={}
    for f in fin.values():
        r=f.get('market_listing')
        if r:
            k=key(r.get('cik'),r.get('ticker'))
            if k and r.get('date','')>=observations.get(k,{}).get('date',''):observations[k]=r
    seeds_path=Path('config/market_widget_reference.json')
    seeds={key(r['cik'],r['ticker']):r for r in json.loads(seeds_path.read_text())} if seeds_path.exists() else {}
    for x in out.values():
        x['market_listing']=choose_listing(x,observations,seeds,today)
    print('Dated SEC exchange/ticker matches for provider chart:',sum(bool(x['market_listing']) for x in out.values()))
    # Reuse existing source-monitor metadata; a page check is not asset verification.
    monitor=site/'data'/'company_pipeline_monitor.json'
    by_name={}
    if monitor.exists():
        by_name={r['company']:r for r in data('company_pipeline_monitor').get('records',[]) if r.get('company')}
        for name,x in out.items():
            record=by_name.get(name)
            if record and record.get('source'):
                x['portfolio_source_check']={k:record.get(k) for k in ('source','status','checked_at','attempted_at','fallback_source','fallback_status','fallback_checked_at')}
    reviewed_path=Path('config/portfolio_reviewed.json')
    reviewed=json.loads(reviewed_path.read_text()) if reviewed_path.exists() else []
    for name,x in out.items():
        x['portfolio_intel']=build_intel(x,by_name.get(name),[r for r in reviewed if r.get('company')==name],today)
    target=site/'equity'
    target.mkdir(exist_ok=True)
    from exposure import integrate
    integrate(out,db,today,target)
    template=(here/'view.html').read_text().replace('ASOF',today)
    (target/'market-chart.html').write_text((here/'market-chart.html').read_text())
    (target/'index.html').write_text(template.replace('/*DATA*/null','null'))
    (target/'directory.json').write_text(dump(dict(companies={n:slug(n) for n in sorted(out)},aliases=aliases,tickers={n:x.get('ticker') for n,x in out.items() if x.get('ticker')})))
    for n,x in out.items():(target/(slug(n)+'.json')).write_text(dump(x))
    if pack:Path('Company_Research.html').write_text(template.replace('/*DATA*/null',dump(out).replace('<','\\u003c')))
    print('Company profiles',len(out),'issuer matches',sum(bool(x['issuer']) for x in out.values()))
if __name__=='__main__':build()
