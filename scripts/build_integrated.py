"""Build linked, review-only AD intelligence; preserve curated HTML data."""
import json,re, pathlib, datetime, collections, urllib.request, time, os
ROOT=pathlib.Path(__file__).resolve().parents[1]; DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
NOW=datetime.datetime.now(datetime.timezone.utc).isoformat()
def read(name,key):
 p=DATA/name
 try:
  d=json.loads(p.read_text()); rows=d[key]; assert isinstance(rows,list); health[name]={'status':'available','count':len(rows),'timestamp':d.get('last_updated',d.get('last_checked'))}; return rows
 except Exception as e: health[name]={'status':'unavailable','error':str(e)}; return []
def write(name,d):
 p=DATA/name; tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2)); tmp.replace(p)
health={}; d=json.loads(re.search(r'<script id="dataset" type="application/json">(.*?)</script>',(ROOT/'index.html').read_text(),re.S)[1]); P=d['AD Pipeline']['rows']; assert len(P)>0 and len({r[0] for r in P})==len(P) and all(len(r)==len(d['AD Pipeline']['headers']) for r in P)
trials=read('clinical_trials.json','trials'); news=read('company_news.json','articles'); pubs=read('pubmed.json','articles'); deals=read('deal_intelligence.json','records'); alerts=read('alerts.json','records'); changes=read('latest_changes.json','changes'); fite=read('fite_intelligence.json','records'); companies=read('company_universe.json','records')
byid={t['nct_id']:t for t in trials if re.fullmatch(r'NCT\d{8}',str(t.get('nct_id','')))}
def match(name,text):
 return len(name)>=5 and bool(re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',text,re.I))
def hits(r,items):
 return [dict(title=x.get('title'),source=x.get('source'),date=x.get('date') or x.get('published'),review_status='Name match; review required') for x in items if match(r[1],str(x.get('title','')))][:40]
profiles=[]; targets=collections.defaultdict(list)
for r in P:
 ids=re.findall(r'NCT\d{8}',str(r[13])); linked=[byid[i] for i in ids if i in byid]; profiles.append({'id':r[0],'candidate':r[1],'target':r[5],'company':r[2],'curated_stage':r[10],'curated_date':r[12],'registry_trials':linked,'publication_leads':hits(r,pubs),'company_leads':hits(r,news),'deal_leads':hits(r,deals),'review_status':'Drug-level verification required','possible_fite_ids':[x.get('id') for x in fite if any((x.get(k) or {}).get('candidate')==r[1] for k in ('failed_program','possible_successor'))]});targets[r[5] or 'Unspecified'].append(r[0])
# Registry outcomes are kept in the reported arm/group structure, never inferred as efficacy.
old={}
try: old={x['nct_id']:x for x in json.loads((DATA/'clinical_results.json').read_text())['records']}
except (OSError,ValueError,KeyError): pass
ids=sorted({i for r in P for i in re.findall(r'NCT\d{8}',str(r[13]))})
# Prioritize missing/stale records and cap requests per run. Failed fetches retain prior evidence.
limit=int(os.environ.get('AD_RESULTS_LIMIT','40')); errors=[]
for nct in sorted(ids,key=lambda i:old.get(i,{}).get('checked_at',''))[:limit]:
 try:
  with urllib.request.urlopen('https://clinicaltrials.gov/api/v2/studies/'+nct,timeout=20) as resp: s=json.load(resp)
  p=s.get('protocolSection',{}); rs=s.get('resultsSection',{}); assert p.get('identificationModule',{}).get('nctId')==nct
  old[nct]={'nct_id':nct,'checked_at':NOW,'source':'https://clinicaltrials.gov/study/'+nct,'title':p.get('identificationModule',{}).get('briefTitle'),'enrollment':p.get('designModule',{}).get('enrollmentInfo'),'eligibility':p.get('eligibilityModule',{}),'has_results':bool(s.get('hasResults')),'outcomes':rs.get('outcomeMeasuresModule',{}).get('outcomeMeasures',[]),'adverse_events':rs.get('adverseEventsModule',{}),'review_status':'Registry reported; interpretation pending'}
 except Exception as e: errors.append({'nct_id':nct,'error':str(e)}); 
 time.sleep(.15)
write('clinical_results.json',{'last_updated':NOW,'records':list(old.values()),'errors':errors,'eligible_ids':len(ids),'coverage':len(set(ids)&old.keys())})
write('integrated_intelligence.json',{'last_updated':NOW,'profiles':profiles,'targets':dict(targets),'source_health':health,'registry_changes':changes,'company_count':len(companies) if health['company_universe.json']['status']=='available' else None,'review_status':'Screened links only; no curated stage changes','results_errors':errors})
print(f'{len(profiles)} linked profiles; {len(old)} result checks; {len(errors)} request errors')
