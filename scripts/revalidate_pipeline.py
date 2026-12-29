from ad_common import *
trials={r['nct_id']:r for r in read('clinical_trials.json','trials',True)}
news=read('company_news.json','articles'); entities={r['id']:r for r in read('normalized_entities.json',required=True)}
unified=read('unified_intelligence.json','records'); cases=read('unified_intelligence.json','cases'); rows=[]
for p in drugs():
    pid=p['Program ID']; e=entities[pid]; linked=[trials[n] for n in e['nct_ids'] if n in trials]; leads=[]
    for x in news:
        title=x.get('title','');
        if any(mentions(title,a) for a in e['aliases']): leads.append({k:x.get(k) for k in ('title','source','published','company')})
    seen={x.get('source') for x in leads}
    for u in unified:
        if not u.get('current_input') or u.get('possible_program_ids')!=[pid] or u.get('event_type') not in ('discontinuation','endpoint_failure','safety','clinical_progress','registry_stop','regulatory'):continue
        if u.get('source') in seen:
            for lead in leads:
                if lead.get('source')==u.get('source'):
                    lead.setdefault('unified_signal_types',[]).append(u['event_type'])
                    lead['unified_excerpt']=u.get('excerpt')
            continue
        seen.add(u.get('source'))
        leads.insert(0,dict(title=u['title'],source=u['source'],published=u.get('date'),company=u.get('company'),unified_signal_types=[u['event_type']],unified_excerpt=u.get('excerpt'),review_status='Unified evidence lead; no automatic stage update'))
    # Material evidence first, prior historical headlines retained below.
    leads.sort(key=lambda x:not bool(x.get('unified_signal_types')))
    phase_map={'EARLY_PHASE1':'Early Phase 1','PHASE1':'Phase 1','PHASE2':'Phase 2','PHASE3':'Phase 3','PHASE4':'Phase 4'}
    rank={'Early Phase 1':0,'Phase 1':1,'Phase 2':2,'Phase 3':3,'Phase 4':4}
    baseline=re.search(r'Phase\s*(?:[1-4]/)?([1-4])',str(p['Latest documented stage']),re.I)
    for t in linked:
        phases=[phase_map[x] for x in t.get('phase',[]) if x in phase_map]
        if baseline and phases and max(rank[x] for x in phases)>int(baseline[1]) and t.get('status') in ('RECRUITING','ACTIVE_NOT_RECRUITING','ENROLLING_BY_INVITATION','NOT_YET_RECRUITING'):
            leads.append(dict(title='Higher registered trial phase; verify program advancement',source=t.get('source'),nct_id=t['nct_id'],registered_phases=phases,review_status='Potential phase advancement; not verified'))
    rows.append(dict(id=pid,candidate=p['Candidate / asset'],curated_stage=p['Latest documented stage'],curated_status=p['Program status'],curated_evidence_date=p['Stage/status source date'],curated_source=p['Stage evidence URL'],registry_evidence=[{k:t.get(k) for k in ('nct_id','phase','status','last_update','source')} for t in linked],company_evidence_leads=leads[:30],reconciliation_flags=[flag for c in cases if c.get('program_id')==pid for flag in c.get('flags',[])],proposed_stage=None,proposed_status=None,review_status='Needs drug-level verification',checked_at=NOW))
write('pipeline_update_queue.json',rows,source_health=HEALTH,note='Registry phase and headline mentions are evidence leads, not program-level updates')
