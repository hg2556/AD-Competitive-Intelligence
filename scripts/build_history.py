from ad_common import *
old=read('pipeline_history.json'); current=[dict(id=p['Program ID'],candidate=p['Candidate / asset'],stage=p['Latest documented stage'],status=p['Program status'],company=p['Developer / company'],source=p['Stage evidence URL'],evidence_date=p['Stage/status source date']) for p in drugs()]
latest={r['id']:r for r in old}; changes=[]
for p in current:
    prior=latest.get(p['id']); fields=['stage','status','company','source','evidence_date']
    if not prior or any(prior.get(k)!=p.get(k) for k in fields): changes.append(dict(p,recorded_at=NOW,event='Baseline observed' if not prior else 'Curated record changed',previous={k:prior.get(k) for k in fields} if prior else None))
write('pipeline_history.json',old+changes,new_events=len(changes),note='Records observed changes after installation; no retroactive history inferred')
