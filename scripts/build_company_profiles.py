"""Generate a self-contained company explorer from the site's published evidence."""
from ad_common import ROOT,DATA,NOW,norm
from pathlib import Path
import re,json,csv
from collections import defaultdict,Counter
from datetime import date

ALIASES={'bms':'Bristol Myers Squibb','j j':'Johnson & Johnson','ionis':'Ionis Pharmaceuticals'}
def parts(n):
    return re.split(r'\s+/\s+|\s*;\s*',n or '')
def build():
    h=(ROOT/'index.html').read_text()
    sheets=json.loads(re.search(r'<script[^>]*id="dataset"[^>]*>(.*?)</script>',h,re.S)[1])
    deals=json.JSONDecoder().raw_decode(h.split('const dealRows = ')[1])[0]
    docs={};meta={};profiles={};issues=[]
    def load(name,key='records'):
        if name not in docs:
            path=DATA/(name+'.json')
            try:docs[name]=json.loads(path.read_text())
            except (OSError,ValueError):docs[name]={}
        d=docs[name];v=d.get(key)
        if not isinstance(v,list):
            issues.append(['Source unavailable',name,key]);return []
        meta[name]=d.get('last_updated') or d.get('last_checked')
        return v
    def profile(n):
        n=ALIASES.get(norm(n),str(n).strip())
        k=norm(n)
        if not k or k in ('unknown','none','n a','not disclosed','public market investors','not specified'):return None
        if k not in profiles:profiles[k]={'name':n,'items':defaultdict(list)}
        return profiles[k]['items']
    def add(n,kind,row):
        p=profile(n)
        if p is not None:p[kind].append(row)
    for key,idx,kind in [('Company Index',0,'Identity'),('AD Pipeline',2,'Pipeline'),('Preclinical Watch',1,'Preclinical'),('Change Log',2,'History'),('MOA Failure Comparisons',2,'FITE'),('MOA Failure Comparisons',7,'FITE')]:
        tab=sheets[key]
        for row in tab['rows']:
            if kind=='Pipeline' and 'baseline' in str(row[11]).lower():
                issues.append(['Baseline only',row[2],row[0]+' '+row[1]])
            for n in parts(row[idx]):
                obj=dict(zip(tab['headers'],row))
                add(n,kind,obj)
    fields=['Date','Buyer or investor','Seller or recipient','Transaction','AD relevance','Asset','Stage at deal','Stage detail','Mechanism','Upfront or equity','Contingent','Total or ceiling','Context','Source','Additional source','Royalties','Rights','Premium','Interpretation']
    for row in deals:
        for n in set(row[1:3]):add(n,'Deals',dict(zip(fields,row)))
    trials={r['nct_id']:r for r in load('clinical_trials','trials')}
    linked=defaultdict(set)
    for r in load('company_universe'):
        n=r['company']
        add(n,'Identity',{k:v for k,v in r.items() if k not in ('registry_trials','programs')})
        for t in r.get('registry_trials',[]):
            ident=t['nct_id'];linked[ident].add(norm(n))
            full=trials.get(ident,{})
            if full and full.get('status')!=t.get('status'):issues.append(['Trial snapshots disagree',n,ident])
            add(n,'Trials',{**t,**full,'role':t.get('role'),'discovery_status':t.get('status')})
    for ident,t in trials.items():
        if not linked[ident] or not any(r.get('role')=='Lead sponsor' for k in linked[ident] if k in profiles for r in profiles[k]['items']['Trials'] if r.get('nct_id')==ident):
            add(t['company'],'Trials',t)
    outcomes=defaultdict(list)
    for name in ('clinical_results','standardized_clinical_results'):
        for r in load(name):outcomes[r['nct_id']].append(r)
    for name,key,kind in [('source_directory','records','Sources'),('company_pipeline_monitor','records','Monitoring'),('company_news','source_status','Monitoring'),('sec_filings','filings','Filings'),('deal_intelligence','records','Deal leads'),('company_news','articles','News'),('unified_intelligence','records','Signals'),('financial_discovery','records','SEC matching'),('company_financials','records','Financials')]:
        for r in load(name,key):
            if not r.get('company'):continue
            n=r['company']
            if kind=='Financials':
                for tag,f in r.get('reported_facts',{}).items():
                    add(n,'USD metrics',{'Metric':tag,**f})
                for f in r.get('filings',[]):add(n,'Filings',f)
                if not r.get('reported_facts'):issues.append(['No current comparable figures',n,r.get('review_status')])
            add(n,kind,r)
    plus=json.loads((DATA/'evidence_center.json').read_text())
    for r in plus['annual']:add(r['company'],'International annual',r)
    for r in plus['reports']:add(r['company'],'Filings',r)
    for r in plus['filings']:
        if r.get('match'):add(r['company'],'SEC signals',r)
    for r in plus['deals']:
        if r['completion']:
            for n in (r['seller'],r['buyer']):add(n,'Ownership history',r)
    candidates=defaultdict(list)
    for r in plus['links']:
        candidates[r['program']].append(r)
        issues.append(['Potential missing trial link',r['company'],r['asset']+' '+r['trial']])
    flags=[x for x in load('unified_intelligence','cases') if x.get('flags')]
    for key,p in profiles.items():
        g=p['items']
        for t in g.get('Pipeline',[]):
            for link in candidates[t['Program ID']]:g['Trial candidates'].append(link)
            for n in re.findall(r'NCT[0-9]{8}',str(t.get('NCT IDs'))):
                if n in plus['studies']:g['Registry checks'].append(plus['studies'][n])
            for flag in flags:
                if flag['program_id']==t['Program ID']:
                    flag=dict(flag)
                    flag['evidence']=[{k:x.get(k) for k in ('date','title','source')} for x in docs['unified_intelligence']['records'] if x.get('id') in flag['evidence_ids']]
                    flag['registry']=[trials[i] for i in flag.get('active_trial_ids',[]) if i in trials]
                    g['Review'].append(flag);issues.append(['Conflicting evidence',p['name'],flag['candidate']])
        for ident in set(t['nct_id'] for t in g.get('Trials',[])):
            g['Results'].extend(outcomes.get(ident,[]))
        for kind in ('News','Signals','Filings','Trials','FITE'):
            seen={}
            for r in g.get(kind,[]):
                key=(r.get('accession') or r.get('accn') or r.get('nct_id') or r.get('Comparison ID') or (str(r.get('source') or '').rstrip('/'),norm(r.get('title'))))
                if key not in seen:seen[key]=dict(r)
                elif r!=seen[key]:seen[key].setdefault('additional_evidence',[]).append(r)
            if seen:g[kind]=sorted(seen.values(),key=lambda r:str(r.get('date') or r.get('filed') or r.get('published') or r.get('last_update') or ''),reverse=True)
        p['items']={k:v for k,v in g.items() if v}
    for r in load('source_coverage'):
        if r.get('collector_entry') and r.get('news_status')!='retrieved':issues.append(['News coverage gap',r['company'],r.get('news_status')])
    for r in docs['company_news']['articles']:
        if not r.get('published'):issues.append(['Undated announcement',r.get('company'),r.get('title')])
    if not profiles or not trials:raise ValueError('Missing core company or registry data')
    if not meta.get('company_financials') or str(meta['company_financials'])[:10]<NOW[:10]:issues.append(['Financial snapshot not refreshed','SEC',meta.get('company_financials')])
    rows=sorted(profiles.values(),key=lambda p:p['name'].lower())
    payload=dict(updated=NOW,profiles=rows,source_dates=meta,issues=issues)
    raw=json.dumps(payload,ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    page=Path(__file__).with_name('profiles_template.html').read_text().replace('/*PROFILE_DATA*/',raw)
    (DATA/'company_profiles.html').write_text(page)
    (DATA/'company_audit.json').write_text(json.dumps(dict(updated=NOW,counts=dict(Counter(r[0] for r in issues)),issues=issues,source_dates=meta),indent=2))
    print('Profiles',len(rows),'Issues',Counter(r[0] for r in issues))
    title='<h2>Global company coverage</h2>'
    if 'data/company_profiles.html' not in h:
        if title not in h:raise ValueError('Company view changed, add the profiles link manually')
        h=h.replace(title,title+'<a class="action" href="./data/company_profiles.html" target="_blank" rel="noopener">Explore company profiles ↗</a>',1)
        marker="pfProfileHeader(p,'Organization profile · exact and split-name matches')+`"
        h=h.replace(marker,marker+'<p><a class="action" target="_blank" rel="noopener" href="./data/company_profiles.html#${encodeURIComponent(p.id)}">Open full evidence profile ↗</a></p>')
    h=h.replace("450*86400000?'Stale (>450 days)'","180*86400000?'Stale (>180 days)'").replace("source:r.source})));return facts","source:f.filing_url||r.source})));return facts")
    (ROOT/'index.html').write_text(h)
if __name__=='__main__':build()
