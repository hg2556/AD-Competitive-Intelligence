"""Read-only automated scientific adjudication. Never writes the approval ledger.
Reuses existing collected registry and FITE evidence; no additional network calls.
"""
import hashlib
import html
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
import verification
from registry_identity import identity
import fite_evidence
from functools import lru_cache
from program_integrity import cohort
historical_cohort = lru_cache(maxsize=1)(cohort)

VERSION = '1.3'
DISCLAIMER = ('Automated evidence review using deterministic rules; no expert approval or independent AI '
              'peer review is implied. Registry facts describe individual studies, not drug efficacy, '
              'commercial prospects or the current fate of the entire program. FITE explanations are '
              'hypotheses based on the recorded source-linked summaries, not established causal mechanisms '
              'or head-to-head comparisons. Read the original evidence before relying on these interpretations.')
LABELS = ('Recorded', 'Registry confirmed', 'Source verified (specific trial facts)', 'Machine-reviewed hypothesis')
def read(p): return json.loads(p.read_text())
def norm(x): return ' '.join(re.findall(r'[a-z0-9]+', str(x or '').lower()))
def h(x): return html.escape(str(x if x is not None else 'Not available'))
def fingerprint(x): return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def day(x): return verification.day(x)
def good_date(x, asof, age):
    d=day(x)
    return bool(d and 0 <= (asof-d).days <= age)
def safe(u):
    try:
        p=urlsplit(u)
        return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password
    except (ValueError,TypeError): return False
def direct(t, tid):
    return t.get('source') == 'https://clinicaltrials.gov/study/'+tid
def exact_identity(asset, aliases, t):
    return identity(asset, aliases, t)
def program_review(row, canonical, dbdrug, registry, trials, asof, version=VERSION):
    claims=[]; historical=[]; holds=[]
    if any(v.get('correction') for v in row['publications']):
        holds.append('Correction notice linked; interpretation must not be promoted.')
    for link in canonical['registry']:
        tid=link['id']; t=registry.get(tid); other=trials.get(tid)
        if not t or t.get('error') or not direct(t,tid):
            holds.append(tid+': no direct collected registry check');continue
        if not exact_identity(row['asset'],canonical['aliases'],t) or not verification.alzheimer(t):
            holds.append(tid+': exact intervention/combination or Alzheimer indication not established');continue
        if not good_date(t.get('posted'),asof,36500) or not good_date(t.get('checked'),asof,90):
            holds.append(tid+': missing, future or stale collection date; refresh required');continue
        if t.get('status') not in verification.ONGOING | verification.STOPPED | {'COMPLETED','AVAILABLE','NO_LONGER_AVAILABLE','APPROVED_FOR_MARKETING','TEMPORARILY_NOT_AVAILABLE','WITHHELD'}:
            holds.append(tid+': status unavailable');continue
        # Independent consistency check against the separately collected trial-list snapshot.
        # It is the same registry, NOT an independent scientific source.
        check = bool(other and direct(other,tid) and
                     exact_identity(row['asset'],canonical['aliases'],other) and verification.alzheimer(other) and
                     t.get('status') == other.get('status') and
                     set(t.get('phase') or []) == set(other.get('phase') or []) and
                     day(t.get('posted')) == day(other.get('last_update')))
        if link.get('conflict') or (other and not check):
            holds.append(tid+': registry collections differ or lack exact agreement; retain recorded state')
            continue
        destination=claims if good_date(t.get('posted'),asof,365) else historical
        if destination is historical:
            holds.append(tid+': registry posting older than one year; historical facts only')
            if not check:continue
        destination.append(dict(trial=tid,source=t['source'],date=t['posted'],checked=t['checked'][:10],
                           fields=dict(status=t['status'],phase=t.get('phase') or [],conditions=t.get('conditions') or [],interventions=t.get('interventions') or []),
                           level=LABELS[2] if check else LABELS[1],
                           rationale='Exact named intervention, AD indication, dated direct record; '+('status, phase and update date agree across two registry snapshots.' if check else 'second registry snapshot unavailable; direct record only.')))
    # A correction is a hold on scientific conclusions, not a deletion of otherwise traceable trial facts.
    level=LABELS[2] if any(x['level']==LABELS[2] for x in claims) else LABELS[1] if claims else LABELS[0]
    matches=[x for x in claims if verification.stage_phases(row['stage']) and
             verification.stage_phases(row['stage']) & verification.phases(x['fields'])]
    return dict(asset=row['asset'],baseline=(row['baseline'] or (version==VERSION and dbdrug.get('id') in historical_cohort())),level=level,recorded_stage=row['stage'],
                recorded_status=row['status'],registry_assessment=dbdrug['verification']['state'],
                authorized_review=dbdrug['verification']['state']=='verified',claims=claims,historical_trial_facts=historical,
                stage_corroborated=bool(matches),program_status_verified=False,
                interpretation='A matching study phase corroborates the recorded phase, not current program-wide status.' if matches else 'No qualifying matching phase established in this review.',
                holds=list(dict.fromkeys(holds)),dated_leads=sum(bool(x['date']) for x in row['publications']),
                open_text=row['open_text'],input_sha256=fingerprint([row,canonical,dbdrug['verification'],[registry.get(x['id']) for x in canonical['registry']],[trials.get(x['id']) for x in canonical['registry']],str(asof),version]))
def comparison_review(c, config, asof):
    # Review the supplied analysis, not articles that have not been retrieved.
    open_question=c['later'].startswith('No confirmed')
    fields=('observed','hypothesis','difference','uncertainty','result')
    reasons=[]
    if any(not str(c.get(k) or '').strip() for k in fields): reasons.append('Incomplete scientific reasoning')
    sources=c['sources']
    if not sources or not all(safe(s) for s in sources): reasons.append('Missing or invalid source link')
    if not open_question and (len(sources)<2 or sources[0]==sources[1]): reasons.append('Distinct historical and comparison sources required')
    if not good_date(c.get('checked'),asof,365): reasons.append('Source-check date is missing, future or older than one year')
    if config and (not sources or config['earlier_source']!=sources[0] or (not open_question and (len(sources)<2 or config['later_source']!=sources[1]))): reasons.append('Source mapping mismatch')
    if norm(c['earlier'])==norm(c['later']): reasons.append('Identical approaches')
    level=LABELS[0] if reasons else LABELS[3]
    return dict(id=c['id'],categories=c['categories'],level=level,legacy_review=c['review'],
        historical_observation=c['observed'],possible_explanation=c['hypothesis'],
        design_difference=c['difference'],later_result=c['result'],remaining_uncertainty=c['uncertainty'],
        logic=('The proposed explanation for '+c['earlier']+' is: '+c['hypothesis']+' The rationale for examining '+c['later']+' is its reported design difference: '+c['difference']+' This is a testable comparison, not evidence that the change solved the failure.') if not open_question else ('No confirmed successor. The proposed explanation remains an open research question: '+c['hypothesis']),
        limitations=['Source links and structured summaries checked, not full-text claim entailment.',
                     'Different trials may differ in participants, exposure, endpoints, follow-up and safety; no causal or efficacy ranking.',
                     'A later success or failure alone cannot isolate the responsible mechanism.'],
        sources=[dict(role='Historical evidence' if i==0 else 'Comparison evidence' if i==1 and not open_question else 'Additional source',url=s) for i,s in enumerate(sources)],
        source_checked=c['checked'],holds=reasons,input_sha256=fingerprint([c,config,str(asof),VERSION]))
def summarize(programs, comparisons):
    base=[x for x in programs.values() if x['baseline']]
    proposed=[x for x in comparisons.values() if x['legacy_review']!='curated']
    result=dict(programs=len(programs),baseline_cohort=len(base),
                baseline_with_checked_trial_facts=sum(bool(x['claims']) for x in base),
                baseline_source_verified_trial_facts=sum(x['level']==LABELS[2] for x in base),
                baseline_registry_only=sum(x['level']==LABELS[1] for x in base),
                baseline_no_qualifying_trial_facts=sum(not x['claims'] for x in base),
                baseline_stage_corroborated=sum(x['stage_corroborated'] for x in base),
                baseline_program_status_unresolved=sum(not x['program_status_verified'] for x in base),
                authorized_verified_programs=sum(x['authorized_review'] for x in programs.values()),
                new_expert_approvals=0,program_levels=dict(Counter(x['level'] for x in programs.values())),
                comparisons=len(comparisons),proposed_comparisons=len(proposed),
                proposed_machine_reviewed=sum(x['level']==LABELS[3] for x in proposed),
                proposed_held=sum(x['level']!=LABELS[3] for x in proposed))
    if any('historical_trial_facts' in x for x in base):
        result['baseline_with_historical_trial_facts']=sum(bool(x.get('historical_trial_facts')) for x in base)
    if any('full_text' in x for x in comparisons.values()):
        result.update(proposed_with_full_text=sum(any(z.get('status')=='retrieved' for z in x.get('full_text',{}).get('sources',[])) for x in proposed),
                      proposed_with_exact_claim_match=sum(any(z.get('status')=='exact sentence match' for z in x.get('full_text',{}).get('claims',[])) for x in proposed),
                      proposed_evidence_changes=sum(bool(x.get('full_text',{}).get('changes')) for x in proposed))
    return result
def trial_leads(programs,canonical,trials):
    # Build once. A candidate may trigger a fresh lookup but never becomes a sponsor decision.
    from registry_identity import forms
    index={}
    for tid,t in trials.items():
        if not re.fullmatch(r'NCT[0-9]{8}',tid) or not direct(t,tid) or not verification.alzheimer(t):continue
        for i in t.get('intervention_details') or [{'name':v} for v in t.get('interventions',[])]:
            for label in [i.get('name',''),*(i.get('aliases') or [])]:
                for key in forms(label):
                    if len(key)>=5:index.setdefault(key,set()).add(tid)
    for pid,r in programs.items():
        rec=canonical[pid]
        status=str(r['recorded_status']).lower()
        study={str(c['fields']['status']).upper().replace(' ','_') for c in r['claims']}
        if r['holds']:state='Conflicting or incomplete evidence'
        elif not study:state='Historical evidence only' if r['historical_trial_facts'] else 'Current study evidence missing'
        elif study & {'RECRUITING','ACTIVE_NOT_RECRUITING','ENROLLING_BY_INVITATION'} and re.search('discontinued|terminated|stopped',status):state='Open trial and stopped program record differ'
        elif r['stage_corroborated']:state='Study phase aligns with record'
        else:state='Study and recorded phase need reconciliation'
        r['reconciliation']=state
        r['trial_leads']=[]
        if not r['baseline'] or r['claims']:continue
        terms=[r['asset'],*rec['aliases']]
        ids={i for a in terms if isinstance(a,str) for k in forms(a) for i in index.get(k,())}
        known={v['id'] for v in rec['registry']}
        r['trial_leads']=[i for i in sorted(ids-known) if exact_identity(r['asset'],rec['aliases'],trials[i])][:10]
def calculate(site,out):
    d=site/'data';db=read(d/'atlas_db.json');asof=day(out['updated'])
    registry={x['nct_id']:x for x in read(d/'registry_checks.json')['records']}
    trials={x['nct_id']:x for x in read(d/'clinical_trials.json')['trials']}
    drugs={x['id']:x for x in db['drugs']}
    config={x['id']:x for x in read(Path('config/therapy_comparisons.json'))['records']}
    programs={k:program_review(r,out['programs'][k],drugs[k],registry,trials,asof) for k,r in out['recovery']['programs'].items()}
    trial_leads(programs,out['programs'],trials)
    comparisons={c['id']:comparison_review(c,config.get(c['id']),asof) for c in db['comparisons']}
    snapshot=fite_evidence.load(d/'fite_evidence.json')
    for cid,c in comparisons.items():
        c['full_text']=fite_evidence.public_record(snapshot,config.get(cid),cid)
        c['limitations'][0]='Full-text screening results, where available, are shown separately; text overlap does not establish claim entailment or causality.'
    return dict(schema=1,rule_version=VERSION,asof=str(asof),method='Deterministic rule-based review; no LLM or human approval',disclaimer=DISCLAIMER,
                summary=summarize(programs,comparisons),programs=programs,comparisons=comparisons)
def validate(report,out):
    if set(report['programs'])!=set(out['programs']): raise ValueError('Scientific review program scope mismatch')
    if report['summary']!=summarize(report['programs'],report['comparisons']): raise ValueError('Scientific review counter mismatch')
    if report['summary']['new_expert_approvals'] or any(x['program_status_verified'] for x in report['programs'].values()): raise ValueError('Automated review cannot grant approval or certify program status')
    for p in report['programs'].values():
        for c in p['claims']:
            if c['level'] not in LABELS[1:3] or c['source']!='https://clinicaltrials.gov/study/'+c['trial'] or not good_date(c['date'],day(report['asof']),365) or not good_date(c['checked'],day(report['asof']),90): raise ValueError('Unsupported trial claim')
    for p in report['programs'].values():
        for c in p.get('historical_trial_facts',[]):
            if c['level']!=LABELS[2] or not good_date(c['checked'],day(report['asof']),90) or not good_date(c['date'],day(report['asof']),36500) or good_date(c['date'],day(report['asof']),365) or c['source']!='https://clinicaltrials.gov/study/'+c['trial']:raise ValueError('Invalid historical fact')
    for c in report['comparisons'].values():
        if c['level']==LABELS[3] and (c['holds'] or not c['sources'] or not all(safe(s['url']) for s in c['sources'])): raise ValueError('Unsupported FITE review')
def link(u,label):
    return f'<a href="{h(u)}" rel="noopener">{h(label)}</a>' if safe(u) else h(label)
def section(body):
    return '<section id="autonomous-scientific-review" style="margin:24px auto;padding:20px;border:1px solid #cbded5;border-radius:12px;max-width:1100px"><h2>Autonomous scientific verification &amp; review</h2>'+body+'<p><small>'+h(DISCLAIMER)+'</small></p></section>'
def append(path,body):
    s=path.read_text()
    if 'id="autonomous-scientific-review"' in s: raise ValueError('Duplicate scientific review section '+str(path))
    marker='</main>' if '</main>' in s else '</body>'
    if marker not in s: marker='</html>'
    if marker not in s: raise ValueError('Unrecognized page '+str(path))
    path.write_text(s.replace(marker,section(body)+marker,1))
def program_body(r):
    claims=''.join('<li>'+link(c['source'],c['trial'])+' · '+h(c['level'])+' · '+h(c['fields']['status'])+' · '+h(', '.join(c['fields']['phase']) or 'Phase not reported')+' · updated '+h(c['date'])+'; collected '+h(c['checked'])+'<p>'+h(c['rationale'])+'</p></li>' for c in r['claims'])
    historical=''.join('<li>'+link(c['source'],c['trial'])+' — '+h(c['fields']['status'])+' (registry posting '+h(c['date'])+'; collected '+h(c['checked'])+')</li>' for c in r.get('historical_trial_facts',[]))
    if historical:claims+= '<li><b>Historical registry facts (not current status)</b><ul>'+historical+'</ul></li>'
    leads=''.join('<li>'+link('https://clinicaltrials.gov/study/'+tid,tid)+'</li>' for tid in r.get('trial_leads',[]))
    intro='<p><b>'+h(r.get('reconciliation','Review required'))+'</b></p>'+('<details><summary>Additional intervention matches · identity and sponsorship pending</summary><ul>'+leads+'</ul></details>' if leads else '')
    return intro+'<p><b>'+h(r['level'])+'</b> · '+h(r['interpretation'])+'</p><p>Recorded status: '+h(r['recorded_status'])+'. Program-wide status is not established by automated review.</p><ul>'+claims+'</ul>'+('' if claims else '<p>No eligible exact, current registry claim.</p>')+'<p>Dated evidence leads: '+str(r['dated_leads'])+' · Open-text links: '+str(r['open_text'])+' (not independently interpreted).</p>'+(' <details><summary>Unresolved checks</summary><ul>'+''.join('<li>'+h(x)+'</li>' for x in r['holds'])+'</ul></details>' if r['holds'] else '')
def comparison_body(r):
    evidence=fite_evidence.render(r.get('full_text',{}))
    return evidence+ '<p><b>'+h(r['level'])+'</b> · '+h(r['source_checked'])+' (recorded source-check date)</p><dl>'+''.join('<dt><b>'+h(k)+'</b></dt><dd>'+h(v)+'</dd>' for k,v in [('Why the comparison makes sense',r['logic']),('What remains unresolved',r['remaining_uncertainty'])])+'</dl><p>'+ ' · '.join(link(s['url'],s['role']) for s in r['sources'])+'</p><ul>'+''.join('<li>'+h(x)+'</li>' for x in r['limitations']+r['holds'])+'</ul>'
def render(site,report):
    s=report['summary']
    summary=f'<p><b>{s["baseline_cohort"]}</b> historical baseline records · <b>{s["baseline_with_checked_trial_facts"]}</b> with checked trial facts ({s["baseline_source_verified_trial_facts"]} cross-snapshot verified) · <b>{s["baseline_no_qualifying_trial_facts"]}</b> without qualifying trial facts. {s["baseline_stage_corroborated"]} have corroborating study phase; {s["baseline_program_status_unresolved"]} program-wide status conclusions remain unverified by this method.</p><p>{s["proposed_machine_reviewed"]}/{s["proposed_comparisons"]} proposed FITE comparisons machine-reviewed for structure and source mapping; {s["proposed_held"]} held. No expert approvals issued.</p>'
    summary+=f'<p>{s.get("baseline_with_historical_trial_facts",0)} baseline programs have separately labeled historical registry facts; they do not count as current. {s.get("proposed_with_full_text",0)}/{s["proposed_comparisons"]} proposed comparisons have at least one retrieved open article; {s.get("proposed_with_exact_claim_match",0)} have an exact sentence match, not independent scientific verification. {s.get("proposed_evidence_changes",0)} have detected evidence changes in the most recent collection.</p>'
    rows=''.join('<li><a href="/drugs/'+h(k)+'/">'+h(r['asset'])+'</a> · '+h(r['level'])+' · '+h(r['reconciliation'])+' · '+str(len(r['trial_leads']))+' additional leads</li>' for k,r in report['programs'].items() if r['baseline'])
    append(site/'quality/index.html',summary+'<details><summary>Baseline program results</summary><ul>'+rows+'</ul></details><p><a href="/data/scientific-adjudication.json">Reproducible evidence and review records</a></p>')
    append(site/'evolution/index.html',summary+'<p>Open each FITE comparison for the reasoning, source roles, limitations and unresolved questions.</p>')
    for k,r in report['programs'].items(): append(site/'drugs'/k/'index.html',program_body(r))
    for k,r in report['comparisons'].items(): append(site/'failures'/k/'index.html',comparison_body(r))

def verify_site(site):
    out=read(site/'data/release-quality.json')
    report=read(site/'data/scientific-adjudication.json')
    validate(report,out)
    d=site/'data'
    db=read(d/'atlas_db.json')
    registry={x['nct_id']:x for x in read(d/'registry_checks.json')['records']}
    trials={x['nct_id']:x for x in read(d/'clinical_trials.json')['trials']}
    drugs={x['id']:x for x in db['drugs']}
    asof=day(report['asof'])
    if report['rule_version'] not in ('1.0','1.1','1.2',VERSION) or asof!=day(out['updated']): raise ValueError('Review version or snapshot mismatch')
    reconstructed={pid:program_review(row,out['programs'][pid],drugs[pid],registry,trials,asof,report['rule_version']) for pid,row in out['recovery']['programs'].items()}
    if report['rule_version'] in ('1.2',VERSION):trial_leads(reconstructed,out['programs'],trials)
    for pid,r in report['programs'].items():
        expected=reconstructed[pid]
        if report['rule_version']!='1.0' and expected!=r: raise ValueError('Scientific claim cannot be reproduced: '+pid)
        if (site/'drugs'/pid/'index.html').read_text().count('id="autonomous-scientific-review"')!=1: raise ValueError('Missing/duplicate review page: '+pid)
    cases={c['id']:c for c in db['comparisons']}
    if set(cases)!=set(report['comparisons']): raise ValueError('Comparison scope mismatch')
    for cid,r in report['comparisons'].items():
        c=cases[cid]
        ft=r.get('full_text',{})
        if report['rule_version']!='1.0' and ft.get('state')=='automated passage screening only':
            stored=fite_evidence.load(d/'fite_evidence.json')['records'].get(cid,{})
            if any(ft.get(k)!=v for k,v in stored.items()) or not stored:raise ValueError('FITE evidence snapshot mismatch: '+cid)
            if any(x['url'] not in c['sources'] for x in ft.get('sources',[])):raise ValueError('Unlinked literature evidence: '+cid)
        if [x['url'] for x in r['sources']]!=c['sources'] or r['legacy_review']!=c['review']: raise ValueError('Comparison source or authorization mismatch: '+cid)
        for key,name in [('historical_observation','observed'),('possible_explanation','hypothesis'),('design_difference','difference'),('later_result','result'),('remaining_uncertainty','uncertainty')]:
            if r[key]!=c[name]: raise ValueError('Comparison claim changed: '+cid)
        if (site/'failures'/cid/'index.html').read_text().count('id="autonomous-scientific-review"')!=1: raise ValueError('Missing/duplicate FITE page: '+cid)
    if report['summary']!=out['scientific_review'] or report['summary']!=read(d/'home.json')['scientific_review']: raise ValueError('Public scientific review counter mismatch')
    return report['summary']
if __name__=='__main__':
    import os
    s=verify_site(Path('site'))
    print(json.dumps(s,indent=2,sort_keys=True))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            f.write('\n### Autonomous scientific review (no expert approvals)\n\n| Measure | Value |\n|---|---:|\n')
            for k,v in s.items():
                if isinstance(v,int): f.write('| '+k.replace('_',' ')+' | '+str(v)+' |\n')
