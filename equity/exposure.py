"""Build dated listing scope and company-specific science links."""
from pathlib import Path
from datetime import date
from collections import Counter
import json,re

def integrate(out,db,today,target):
    history=Path('data/us_listing_history.json')
    old=json.loads(history.read_text()) if history.exists() else {}
    recovery=json.loads(Path('config/source_recovery.json').read_text())['related_sources']
    drugs={d['id']:d for d in db['drugs']}
    scope={}
    for name,x in out.items():
        firm=x['firm']
        deals=sorted((a for a in firm.get('acquired',[]) if a.get('buyerName') and a.get('source') and a.get('date','')<=today),key=lambda a:a['date'])
        event=recovery.get(name,{})
        parent=deals[-1]['buyerName'] if deals else event.get('parent')
        source=deals[-1]['source'] if deals else event.get('url')
        obs=x.get('market_listing') or {}
        if parent:tier='Acquired'
        elif obs and 0<=(date.fromisoformat(today)-date.fromisoformat(obs['date'])).days<=30:tier='US listed'
        elif re.search('academic|nonprofit|hospital|university',str(firm.get('classification')),re.I):tier='Academic / nonprofit'
        elif str(firm.get('listing')).startswith('Private'):tier='Private / unlisted'
        else:tier='Global / unresolved'
        state=' / '.join([obs[k] for k in ('exchange','ticker','cik')]) if tier=='US listed' else tier+(' · '+parent if parent else '')
        log=old.setdefault(name,[])
        if not log or log[-1]['state']!=state:log.append(dict(date=today,state=state,source=source or obs.get('source')))
        scope[name]=dict(tier=tier,parent=parent,exchange=obs.get('exchange'),changed=log[-1]['date'] if len(log)>1 else None)
        x['coverage']=dict(scope[name],history=log,source=source,parent_profile=parent if parent in out else None)
        if tier!='US listed':continue
        own=set(firm['drugs'])
        groups={k for i in own for k in drugs[i]['categories']}
        peers=[{k:d[k] for k in ('id','name','company_label','stage','status')} for i,d in drugs.items() if i not in own and name not in d['companies'] and groups.intersection(d['categories'])]
        prior=[{k:r[k] for k in ('earlier','observed','uncertainty','page','review')} for r in db['comparisons'] if groups.intersection(r['categories'])]
        x['ad_context']=dict(peers=peers,prior=prior)
    for name,x in out.items():x['coverage']['children']=[n for n,r in scope.items() if r['parent']==name]
    (target/'scope.json').write_text(json.dumps(dict(asof=today,companies=scope,counts=dict(Counter(r['tier'] for r in scope.values())))))
    tmp=history.with_suffix('.tmp')
    tmp.write_text(json.dumps(old,indent=2)+'\n')
    tmp.replace(history)
