from ad_common import *
rows=[]
for trial in read('clinical_results.json',required=True):
    for i,o in enumerate(trial.get('outcomes') or []):
        title=o.get('title',''); t=title.lower(); endpoint=next((k for k,terms in {'CDR-SB':['cdr-sb','clinical dementia rating sum'],'ADAS-Cog':['adas-cog','alzheimer disease assessment scale cognitive'],'iADRS':['iadrs','integrated alzheimer'],'MMSE':['mmse','mini-mental'],'Amyloid PET':['amyloid pet'],'Tau PET':['tau pet']}.items() if any(a in t for a in terms)), 'Other / unclassified')
        rows.append(dict(id=uid(trial['nct_id'],i),nct_id=trial['nct_id'],endpoint=endpoint,reported_title=title,outcome_type=o.get('type'),time_frame=o.get('timeFrame'),units=o.get('unitOfMeasure'),param_type=o.get('paramType'),dispersion_type=o.get('dispersionType'),groups=o.get('groups',[]),classes=o.get('classes',[]),analyses=o.get('analyses',[]),source=trial.get('source'),checked_at=trial.get('checked_at'),review_status='Reported registry data; arm mapping and clinical interpretation required'))
write('standardized_clinical_results.json',rows,source_health=HEALTH,note='No cross-trial pooling or inferred treatment effects; adverse events remain in clinical_results.json')
