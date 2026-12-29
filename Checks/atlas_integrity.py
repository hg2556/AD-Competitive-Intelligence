"""Fail before release on deterministic contradictions. Keep unavailable evidence visible."""
import json,re,collections
from pathlib import Path
def read(p):return json.loads(Path(p).read_text())
def require(ok,reason):
    if not ok:raise ValueError(reason)
def site(n):return read('site/data/'+n+'.json')
report=site('release-quality')
members=site('mechanism-members')
require(len(members)==10,'Incomplete mechanism export')
for c in report['therapeutic_categories']:
    require(sorted(c['programs'])==members[c['key']],c['key'])
cohort=read('config/source_recovery.json')['ownership_cohort']
review=site('ownership-review')
require(len(set(cohort))==len(cohort) and set(cohort)<={x['company'] for x in review},'Missing ownership records')
for x in review:
    if x.get('parent'):
        require(x['parent']!=x['company'] and x['url'].startswith('https://'),'Missing acquisition evidence')
    if x.get('alias'):require(x.get('alias_source','').startswith('https://'),'Missing alias evidence')
facts=0
for firm in read('data/company_financials.json')['records']:
    for name,x in firm.get('reported_facts',{}).items():
        require(x.get('unit')=='USD' and re.fullmatch(r'\d{10}-\d{2}-\d{6}',x.get('accn','')),firm['company']+' '+name+' needs unit or filing review')
        facts+=1
e=read('data/fite_evidence.json')['records']
counts=collections.Counter()
for i,row in e.items():
    for source in row['sources']:
        counts[source['status']]+=1
        if source['status']=='retrieved':
            require(re.fullmatch('PMC[0-9]+',source['pmcid']) and source.get('body_sha256'),i+' missing text provenance')
require(len(e)>=report['metrics']['proposed_fite'],'FITE evidence inventory incomplete')
print('Reconciled categories:',len(members),'Ownership rows:',len(review),'USD filing facts:',facts,'FITE source states:',dict(counts))
