from ad_common import *
entities=read('normalized_entities.json',required=True); nodes={}; edges=[]
for p in entities:
    pid=p['id']; tid='target:'+p['target_key']; cid='company:'+p['company_key']; nodes[pid]=dict(id=pid,label=p['candidate'],kind='drug');
    for key,label,kind,rel in [(tid,p['target_label'],'target','recorded_target'),(cid,p['company_label'],'company','recorded_developer')]:
        if not label: continue
        nodes[key]=dict(id=key,label=label,kind=kind); edges.append(dict(source=pid,target=key,relationship=rel,evidence=p['source']))
for r in read('fite_intelligence.json'):
    a=(r.get('failed_program') or {}).get('program_id'); b=(r.get('possible_successor') or {}).get('program_id');
    if a in nodes and b in nodes: edges.append(dict(source=a,target=b,relationship='potential FITE peer',comparison_id=r['id'],review_status='Unverified relationship'))
write('target_network.json',list(nodes.values()),edges=edges,source_health=HEALTH)
