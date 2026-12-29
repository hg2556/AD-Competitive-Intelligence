from ad_common import *
# Only explicit, reviewed alias equivalences; no fuzzy merging.
company_alias={'bms':'bristol myers squibb','bristol myers squibb':'bristol myers squibb','lilly':'eli lilly','eli lilly and company':'eli lilly','genentech':'genentech'}
company_alias.update({norm(r['company']):norm(r.get('canonical_company') or r['company']) for r in config('company_sources.json',[])})
company_alias.update(config('company_aliases.json',{}))
from entities import drug_aliases
listed=drug_aliases()
rows=[]; aliases_index=defaultdict(set)
for p in drugs():
    pid=p['Program ID']; a=[*aliases(p['Candidate / asset'])]; a+=[x['alias'] for x in listed.get(pid,[]) if len(x['alias'])>3 and x['alias'] not in a]; target=norm(p['Primary target / pathway']); company=norm(p['Developer / company'])
    rows.append(dict(id=pid,candidate=p['Candidate / asset'],aliases=a,company_label=p['Developer / company'],company_key=company_alias.get(company,company),company_keys=[company_alias.get(norm(x),norm(x)) for x in p['Developer / company'].split(' / ')],target_label=p['Primary target / pathway'],target_key=target,nct_ids=ncts(p['NCT IDs']),source=p['Stage evidence URL']))
    for x in a: aliases_index[norm(x)].add(pid)
write('normalized_entities.json',rows,ambiguous_aliases={k:sorted(v) for k,v in aliases_index.items() if len(v)>1},note='Exact normalized labels only; ownership and complex targets require review')
