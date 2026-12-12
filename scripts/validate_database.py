from ad_common import *
errors=[]; warnings=[]; p=drugs(); ids=[x['Program ID'] for x in p]
if not p or len(ids)!=len(set(ids)) or not all(ids): errors.append('Empty or duplicate curated program IDs')
for x in p:
    for k in ('Candidate / asset','Developer / company','Latest documented stage'):
        if not x.get(k): warnings.append(f"{x['Program ID']}: missing {k}")
for f,k,idkey in [('clinical_trials.json','trials','nct_id'),('normalized_entities.json','records','id'),('pipeline_update_queue.json','records','id'),('target_network.json','records','id'),('standardized_clinical_results.json','records','id')]:
    try:
        rows=read(f,k,True); keys=[r[idkey] for r in rows];
        if len(keys)!=len(set(keys)) or not all(keys): errors.append(f+' duplicate or missing IDs')
        if f in ('clinical_trials.json','normalized_entities.json','pipeline_update_queue.json') and not rows: errors.append(f+' empty')
        if f in ('normalized_entities.json','pipeline_update_queue.json') and set(keys)!=set(ids): errors.append(f+' differs from curated program IDs')
    except Exception as e: errors.append(f+': '+str(e))
for f in DATA.glob('*.json'):
    try: json.loads(f.read_text())
    except Exception as e: errors.append(f.name+': '+str(e))
write('validation_report.json',[],errors=errors,warnings=warnings,passed=not errors,source_health=HEALTH)
if errors: raise SystemExit('\n'.join(errors))
print('Validation passed; warnings:',len(warnings))
