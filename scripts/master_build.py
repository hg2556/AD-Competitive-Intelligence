"""Derive review material from published evidence. No scientific approvals here."""
import json,math,re,sys
from datetime import date
from collections import Counter
from ad_common import DATA,ROOT,NOW,drugs,norm,sheet
from build_platform import catalysts
TODAY=date.fromisoformat(NOW[:10])
def load(n,base=DATA):return json.loads((base/(n+'.json')).read_text())
def cfg(n):return load(n,ROOT/'config')
def unique(rows,key):
    items={key(r):r for r in rows}
    if len(items)!=len(rows):raise ValueError('Duplicate keys in source '+str(list(items)[:1]))
    return items
def effect(a):
    try:
        low,val,high=map(float,[a['ciLowerLimit'],a['paramValue'],a['ciUpperLimit']])
        if all(map(math.isfinite,[low,val,high])) and low<=val<=high and float(a['ciPctValue'])==95 and a.get('ciNumSides')=='TWO_SIDED':
            return [low,val,high]
    except (TypeError,KeyError,ValueError):pass
def outcomes():
    out=[]
    for row in load('standardized_clinical_results')['records']:
        arms={g['id']:g['title'] for g in row['groups']}
        for a in row['analyses']:
            ci=effect(a)
            if ci and len(a.get('groupIds',[]))==2:
                out.append(dict(trial=row['nct_id'],endpoint=row['endpoint'],title=row['reported_title'],time=row['time_frame'],arms=[arms.get(i,i) for i in a['groupIds']],metric=a.get('paramType'),unit=row['units'],ci=ci,p=a.get('pValue'),source=row['source']))
    safety=[]
    for r in load('clinical_results')['records']:
        m=r.get('adverse_events') or {}
        for a in m.get('eventGroups',[]):
            safety.append(dict(trial=r['nct_id'],arm=a.get('title'),window=m.get('timeFrame'),serious=[a.get('seriousNumAffected'),a.get('seriousNumAtRisk')],deaths=[a.get('deathsNumAffected'),a.get('deathsNumAtRisk')],source=r['source']))
    for t in load('clinical_trials')['trials']:
        data=t.get('master_results')
        if not data:continue
        n=t['nct_id']
        if data['eventGroups']:
            safety=[r for r in safety if r['trial']!=n]
            for a in data['eventGroups']:
                safety.append(dict(trial=n,arm=a['title'],window=data['timeFrame'],serious=[a['seriousNumAffected'],a['seriousNumAtRisk']],deaths=[a['deathsNumAffected'],a['deathsNumAtRisk']],source=t['source']))
        for x in data['measures']:
            arms={g['id']:g['title'] for g in x['groups']}
            out=[r for r in out if (r['trial'],r['title'],r['time'])!=(n,x['title'],x['time'])]
            for a in x['analyses']:
                ci=effect(a)
                if ci and a.get('paramType') and len(a.get('groupIds') or [])==2 and all(arms.get(k) for k in a['groupIds']):
                    out.append(dict(trial=n,endpoint='Registry',title=x['title'],time=x['time'],arms=[arms[k] for k in a['groupIds']],metric=a['paramType'],unit=x['unit'],ci=ci,p=a.get('pValue'),source=t['source']))
    return out,safety
def pattern(s):
    t=norm(re.split(r'[(/+]',s)[0])
    return re.compile(r'(?<![a-z0-9])'+r'[\W_]*'.join(map(re.escape,t.split()))+r'(?![a-z0-9])',re.I) if len(t)>=4 else re.compile('(?!)')
def review(e,p):
    prog=unique(drugs(),lambda x:x['Program ID'])
    queue=unique(p['queue'],lambda x:x['id'])
    if set(prog)!=set(queue) or set(prog)!=set(unique(e['science'],lambda x:x['program'])):raise ValueError('Program scope mismatch')
    pubs=load('pubmed')['articles']
    import entities
    names=entities.drug_aliases()
    out=[];pairs=[]
    for r in e['science']:
        pid=r['program'];x=prog[pid];q=queue[pid];pat=pattern(r['asset'])
        titles=[dict(title=a['title'],source=a['source'],date=a.get('date')) for a in pubs if pat.search(a['title'] or '')]
        issues=[q['flags'],r['flags'],r['stopped_reason']]
        exact=bool(r['trials']) and all(v in ('Intervention text','Listed alias') for v in r['identity'].split(' | '))
        if any(t.get('error') for t in q['trials']):issues.append('Registry unavailable')
        if q['flags']:issues.append('Cross-source conflict')
        if not exact:issues.append('Check identity')
        dates=re.findall(r'\d{4}-\d\d-\d\d',r['updated'])
        if not dates or (TODAY-date.fromisoformat(min(dates))).days>365:issues.append('Missing or older posting')
        label='Investigate' if any(issues) else 'Matched + literature lead' if titles else 'Registry match'
        row=dict(asset=r['asset'],company=r['company'],id=pid,stage=r['stage'],status=r['original_status'],baseline=r['baseline'],target=x['Primary target / pathway'],family=x['Mechanism family'] or 'Unknown',modality=x['Modality (indicative)'],moa=x['Mode of action (summary)'],priority=r['priority'],evidence=label,issues=[i for i in issues if i],trials=r['trial_status'],assessment=r['assessment'],posted=r['updated'],source=r['source'] or r['curated_evidence'],studyLinks=re.findall(r'https://[^ |]+',r['study_sources']),publications=titles[:10],context=r['supplement'] or x.get('Update / clinical context') or '',aliases=sorted({a['alias'] for a in names.get(pid,[])}))
        out.append(row)
    active=set(e['metrics']['confirmed_registry_links'])
    for a in out:
        if 'Stopped' not in a['assessment'] and not re.search('discontinu|failed',a['status'],re.I):continue
        for b in out:
            if b['id'] not in active or a['id']==b['id'] or a['family'] in ['Other','Unknown'] or a['family']!=b['family']:continue
            if a['family'].startswith('Other') or norm(a['asset'])==norm(b['asset']):continue
            exact=bool(a['target']) and a['target']==b['target']
            if not exact and a['family'] not in ('Tau / MAPT','Amyloid-beta'):continue
            score=1+3*exact+int(a['modality']!=b['modality'])+int(a['moa']!=b['moa'])
            pairs.append(dict(asset=a['asset'],alternative=b['asset'],family=a['family'],rank=score,reason=a['assessment'],stop=a['issues'],targets=[a['target'],b['target']],mechanisms=[a['moa'],b['moa']],modalities=[a['modality'],b['modality']],stage=b['stage'],companies=[a['company'],b['company']],source=a['source'],studyLinks=a['studyLinks']+b['studyLinks'],decision='Unreviewed hypothesis'))
    return out,sorted(pairs,key=lambda x:-x['rank'])
def global_data(trials,feeds,science):
    foreign={r['id'].lower():r for r in feeds['eu']}
    for r in cfg('master_registry'):
        if not all(r.get(k) for k in ['id','registry','source','title','checked']) or not r['source'].startswith('https://'):raise ValueError('Incomplete registry import')
        foreign[r['id'].lower()]=r
    known={re.sub('[^a-z0-9]','',y.lower()) for x in science for y in re.split('[()/+]',x['asset'])}
    leads=[];sites=[];by_asset={}
    for t in trials:
        n=t['nct_id']
        for name in set(t.get('countries',[])):sites.append(dict(country=name,trial=n,name=t['title'],source=t['source']))
        for s in t.get('secondary',[]):
            code=s.get('id','').strip()
            if not re.fullmatch(r'(?:jRCT\w+|ACTRN\d+|UMIN\d+|ISRCTN\d+|JapicCTI-?\d+|ChiCTR[\w-]+|\d{4}-\d{6}-\d\d(?:-\d\d)?)',code,re.I):continue
            x=foreign.setdefault(code.lower(),dict(id=code,registry=next((v for k,v in [('jrct','jRCT • Japan'),('umin','UMIN • Japan'),('japic','Japic • Japan'),('actrn','ANZCTR'),('chictr','ChiCTR'),('isrctn','ISRCTN')] if code.lower().startswith(k)),s.get('type','Secondary identifier')),title=t['title'],source=t['source'],checked=t['last_update']))
            x.setdefault('linked',[]).append(n)
        if not re.search('alzheimer',' '.join([t['title'] or '']+t.get('conditions',[])),re.I):continue
        for name in set(t['interventions']):
            clean=re.sub('[^a-z0-9]','',name.lower())
            if len(clean)<4 or any(k in clean for k in known if len(k)>=5) or re.search('placebo|saline|vehicle|sham|tracer|radioligand|diagnostic',name,re.I):continue
            if re.search(r'(?i)(?:18[ ]?F|F[ -]?18|11C|C-11|PET scan|spinal fluid|collection|imaging|tomography|florbet|flutemetamol|flortaucipir|lumbar puncture|MRI|radiopharm)',name):continue
            base=re.split(r'(?i)\s+\d+(?:\.\d+)?\s*(?:mg|mcg|ug|µg|g|ml|IU)\b',name)[0].strip()
            key=(n,norm(base))
            if key in by_asset:
                by_asset[key]['variants'].append(name)
                continue
            by_asset[key]=dict(asset=base,variants=[name],company=t['company'],trial=n,phase=t['phase'],status=t['status'],title=t['title'],source=t['source'],kind='Clinical • check comparator and aliases',date=t['last_update'])
    leads.extend(by_asset.values())
    for a in load('preclinical_discovery')['records']:
        if re.search('alzheimer|dementia|amyloid|\\btau\\b',a['title'],re.I):
            leads.append(dict(asset=a['title'],company=a['company'],source=a['source'],kind='Preclinical lead',date=a['date']))
    return list(foreign.values()),sites,sorted(leads,key=lambda x:x.get('date') or '',reverse=True)
def financial(p):
    rows=[]
    for x in p['issuers']:
        for h in x['history']:
            periods=h['periods'];facts=periods.get('instant',{})
            def usd(m,k):
                f=m.get(k,{})
                if f.get('unit')=='USD' and f.get('end')==h['end']:return f.get('val')
            cash=usd(facts,'CashAndCashEquivalentsAtCarryingValue')
            for period,m in periods.items():
                if period=='instant':continue
                rd=usd(m,'ResearchAndDevelopmentExpense');fin=usd(m,'NetCashProvidedByUsedInFinancingActivities')
                flow=usd(m,'NetCashProvidedByUsedInOperatingActivities')
                if all(v is None for v in (cash,rd,fin,flow)):continue
                rows.append(dict(company=x['company'],ticker=x['ticker'],date=h['end'],period=period,cash=cash,rd=rd,operating=flow,financing=fin,scenario=x['cash'] if h['end']==x['end'] and x['current'] else None,source=x['source']))
    return sorted(rows,key=lambda x:x['date'],reverse=True)
def amount(v):
    m=re.search(r'\$([\d.]+)([MB])\b',v or '',re.I)
    if m:return float(m[1])*(1000 if m[2].upper()=='B' else 1)
def filing_news_row(r):
    """Keep filing identity and searchable excerpt separate from its title."""
    from corporate_events import classify
    f=classify(r,r,r['company'])
    return dict(company=r['company'],title=f['title'],date=r['date'],
                source=r.get('link') or r['source'],channel='SEC • filing date',
                accession=f['accession'],form=f['form'],summary=f['summary'],
                screening_excerpt=r.get('excerpt',''))

def main():
    e=load('evidence_center');p=load('platform');trials=load('clinical_trials')['trials']
    unique(trials,lambda r:r['nct_id'])
    if len(trials)!=load('clinical_trials')['total_trials'] or not trials or len(trials)!=e['metrics']['trials']:raise ValueError('Trial count mismatch')
    feeds=load('master_feeds') if (DATA/'master_feeds.json').exists() else dict(news=[],eu=[],health=[dict(status='No supplemental run')])
    science,pairs=review(e,p)
    foreign,sites,leads=global_data(trials,feeds,science)
    ci,safety=outcomes()
    events=catalysts([],cfg('master_events'),TODAY)+p['events']
    events=sorted({(r['date'],r['name'],r['source']):r for r in events}.values(),key=lambda x:x['date'])
    news={}
    for a in [dict(company=r['company'],title=r['title'],date=r['date'],source=s,channel='Newsroom') for r in p['articles'] for s in r['sources']]+feeds['news']+[filing_news_row(r) for r in e['filings'] if r['match']]:
        if str(a.get('channel','')).startswith('Syndicated') or 'news.google.com' in str(a.get('source','')):
            from unified_db import event_signature
            sig=event_signature(a['title'])
            a=dict(a, company=({'vy7523':'Voyager Therapeutics','donanemab':'Eli Lilly'}.get(sig[0],'') if sig else ''), query_company=a.get('query_company') or a.get('company',''))
        k=('SEC:'+a['accession'],a['date']) if a.get('accession') else (norm(re.split(' - ',a['title'])[0]),a['date'])
        news.setdefault(k,dict(a,links=[]))['links'].append(a['source'])
    windows=[]
    window=re.compile(r'\b(?:(?:[1-4]Q|Q[1-4]|[12]H|H[12]|(?:first|second|third|fourth) (?:quarter|half)|early|mid|late)[ -]*(?:of )?20\d{2})\b',re.I)
    for item in news.values():
        title=item.get('screening_excerpt') or item['title']
        for match in window.finditer(title):
            excerpt=title[max(0,match.start()-105):match.end()+110]
            if int(match[0][-4:])<TODAY.year or not re.search('expect|anticipat|plan|readout|top.?line|target|guidance|forecast',excerpt,re.I):continue
            windows.append(dict(title=excerpt,company=item['company'],window=match[0],source=item['source'],date=item['date'],channel=item['channel']))
    for r in science:
        pat=pattern(r['asset'])
        hits=sorted([a for a in news.values() if pat.search(a['title']+' '+a.get('screening_excerpt',''))],key=lambda x:x['date'] or '',reverse=True)
        r['asset_mentions']=[dict(title=h['title'][:260],date=h['date'],source=h['source']) for h in hits[:5]]
        if any(re.search(r'failed to meet|discontinu|terminat|clinical hold|missed .*endpoint',h['title']+' '+h.get('screening_excerpt',''),re.I) for h in hits):
            r['issues'].append('Potential interruption in source text • verify asset, timeline and indication')
            r['evidence']='Investigate'
    for r in e['deals']:r['stated_millions']=amount(r['total'])
    company=[dict(company=x['company'],country=x['country'],source=x.get('official_source')) for x in load('company_universe')['records']]
    active=e['metrics']['confirmed_registry_links']
    metrics=dict(programs=len(science),ongoing=len(active),preclinical=len(sheet('Preclinical Watch')),phase3=sum(1 for x in science if re.search(r'phase (?:2/)?3\b',x['stage'],re.I)),organizations=len(company),reviewed=e['metrics']['curated']+e['metrics']['approved'],trials=len(trials),events=len(events))
    if sum(r['baseline'] for r in science)!=e['metrics']['baseline'] or not set(active)<=set(x['id'] for x in science):raise ValueError('Evidence counts disagree')
    payload=dict(updated=NOW,windows=windows,metrics=metrics,science=science,active=active,pairs=pairs,foreign=foreign,sites=sites,companies=company,centers=cfg('map_centers'),land=cfg('world_land'),leads=leads,ci=ci,safety=safety,finance=financial(p),deals=e['deals'],events=events,changes=load('latest_changes')['changes'],news=sorted(news.values(),key=lambda a:a['date'] or '',reverse=True),feeds=feeds['health'],coverage=e['history'][-1])
    path=DATA/'master.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(payload,allow_nan=False,ensure_ascii=False,separators=(',',':')));tmp.replace(path)
    idx=ROOT/'index.html';html=idx.read_text();marker='/* AD-UPGRADE-END */'
    src=(ROOT/'scripts/master.js').read_text()
    if html.count(marker)!=1 or '/* AD-MASTER */' in html:raise ValueError('Run build_platform first')
    idx.write_text(html.replace(marker,'\n/* AD-MASTER */\n'+src+'\n'+marker))
    print(metrics,{k:len(v) for k,v in payload.items() if isinstance(v,list)})
if __name__=='__main__':main()
