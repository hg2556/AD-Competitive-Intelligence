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

VERSION = '1.0'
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
    terms={norm(x) for x in (t.get('interventions') or [])}
    parts=asset.split('+')
    for part in parts:
        options=[part.split('(')[0], *re.findall(r'\(([^)]+)\)',part)]
        if len(parts)==1: options += aliases
        if not any(len(norm(x))>=4 and norm(x) in terms for x in options): return False
    return True
def program_review(row, canonical, dbdrug, registry, trials, asof):
    claims=[]; holds=[]
    if any(v.get('correction') for v in row['publications']):
        holds.append('Correction notice linked; interpretation must not be promoted.')
    for link in canonical['registry']:
        tid=link['id']; t=registry.get(tid); other=trials.get(tid)
        if not t or not direct(t,tid):
            holds.append(tid+': no direct collected registry check');continue
        if not exact_identity(row['asset'],canonical['aliases'],t) or not verification.alzheimer(t):
            holds.append(tid+': exact intervention/combination or Alzheimer indication not established');continue
        if not good_date(t.get('posted'),asof,365) or not good_date(t.get('checked'),asof,90):
            holds.append(tid+': missing, future or stale source/check date');continue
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
        claims.append(dict(trial=tid,source=t['source'],date=t['posted'],checked=t['checked'][:10],
                           fields=dict(status=t['status'],phase=t.get('phase') or [],conditions=t.get('conditions') or [],interventions=t.get('interventions') or []),
                           level=LABELS[2] if check else LABELS[1],
                           rationale='Exact named intervention, AD indication, dated direct record; '+('status, phase and update date agree across two registry snapshots.' if check else 'second registry snapshot unavailable; direct record only.')))
    # A correction is a hold on scientific conclusions, not a deletion of otherwise traceable trial facts.
    level=LABELS[2] if any(x['level']==LABELS[2] for x in claims) else LABELS[1] if claims else LABELS[0]
    matches=[x for x in claims if verification.stage_phases(row['stage']) and
             verification.stage_phases(row['stage']) & verification.phases(x['fields'])]
    return dict(asset=row['asset'],baseline=row['baseline'],level=level,recorded_stage=row['stage'],
                recorded_status=row['status'],registry_assessment=dbdrug['verification']['state'],
                authorized_review=dbdrug['verification']['state']=='verified',claims=claims,
                stage_corroborated=bool(matches),program_status_verified=False,
                interpretation='A matching study phase corroborates the recorded phase, not current program-wide status.' if matches else 'No qualifying matching phase established in this review.',
                holds=list(dict.fromkeys(holds)),dated_leads=sum(bool(x['date']) for x in row['publications']),
                open_text=row['open_text'],input_sha256=fingerprint([row,canonical,dbdrug['verification'],[registry.get(x['id']) for x in canonical['registry']],[trials.get(x['id']) for x in canonical['registry']],str(asof),VERSION]))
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
    if config and (config['earlier_source']!=sources[0] or (not open_question and (len(sources)<2 or config['later_source']!=sources[1]))): reasons.append('Source mapping mismatch')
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
    return dict(programs=len(programs),baseline_cohort=len(base),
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
def calculate(site,out):
    d=site/'data';db=read(d/'atlas_db.json');asof=day(out['updated'])
    registry={x['nct_id']:x for x in read(d/'registry_checks.json')['records']}
    trials={x['nct_id']:x for x in read(d/'clinical_trials.json')['trials']}
    drugs={x['id']:x for x in db['drugs']}
    config={x['id']:x for x in read(Path('config/therapy_comparisons.json'))['records']}
    programs={k:program_review(r,out['programs'][k],drugs[k],registry,trials,asof) for k,r in out['recovery']['programs'].items()}
    comparisons={c['id']:comparison_review(c,config.get(c['id']),asof) for c in db['comparisons']}
    return dict(schema=1,rule_version=VERSION,asof=str(asof),method='Deterministic rule-based review; no LLM or human approval',disclaimer=DISCLAIMER,
                summary=summarize(programs,comparisons),programs=programs,comparisons=comparisons)
def validate(report,out):
    if set(report['programs'])!=set(out['programs']): raise ValueError('Scientific review program scope mismatch')
    if report['summary']!=summarize(report['programs'],report['comparisons']): raise ValueError('Scientific review counter mismatch')
    if report['summary']['new_expert_approvals'] or any(x['program_status_verified'] for x in report['programs'].values()): raise ValueError('Automated review cannot grant approval or certify program status')
    for p in report['programs'].values():
        for c in p['claims']:
            if c['level'] not in LABELS[1:3] or c['source']!='https://clinicaltrials.gov/study/'+c['trial'] or not good_date(c['date'],day(report['asof']),365) or not good_date(c['checked'],day(report['asof']),90): raise ValueError('Unsupported trial claim')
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
    return '<p><b>'+h(r['level'])+'</b> · '+h(r['interpretation'])+'</p><p>Recorded status: '+h(r['recorded_status'])+'. Program-wide status is not established by automated review.</p><ul>'+claims+'</ul>'+('' if claims else '<p>No eligible exact, current registry claim.</p>')+'<p>Dated evidence leads: '+str(r['dated_leads'])+' · Open-text links: '+str(r['open_text'])+' (not independently interpreted).</p>'+(' <details><summary>Unresolved checks</summary><ul>'+''.join('<li>'+h(x)+'</li>' for x in r['holds'])+'</ul></details>' if r['holds'] else '')
def comparison_body(r):
    return '<p><b>'+h(r['level'])+'</b> · '+h(r['source_checked'])+' (recorded source-check date)</p><dl>'+''.join('<dt><b>'+h(k)+'</b></dt><dd>'+h(v)+'</dd>' for k,v in [('Why the comparison makes sense',r['logic']),('What remains unresolved',r['remaining_uncertainty'])])+'</dl><p>'+ ' · '.join(link(s['url'],s['role']) for s in r['sources'])+'</p><ul>'+''.join('<li>'+h(x)+'</li>' for x in r['limitations']+r['holds'])+'</ul>'
def render(site,report):
    s=report['summary']
    summary=f'<p><b>{s["baseline_cohort"]}</b> historical baseline records · <b>{s["baseline_with_checked_trial_facts"]}</b> with checked trial facts ({s["baseline_source_verified_trial_facts"]} cross-snapshot verified) · <b>{s["baseline_no_qualifying_trial_facts"]}</b> without qualifying trial facts. {s["baseline_stage_corroborated"]} have corroborating study phase; {s["baseline_program_status_unresolved"]} program-wide status conclusions remain unverified by this method.</p><p>{s["proposed_machine_reviewed"]}/{s["proposed_comparisons"]} proposed FITE comparisons machine-reviewed for structure and source mapping; {s["proposed_held"]} held. No expert approvals issued.</p>'
    rows=''.join('<li><a href="/drugs/'+h(k)+'/">'+h(r['asset'])+'</a> · '+h(r['level'])+'</li>' for k,r in report['programs'].items() if r['baseline'])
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
    if report['rule_version']!=VERSION or asof!=day(out['updated']): raise ValueError('Review version or snapshot mismatch')
    for pid,r in report['programs'].items():
        expected=program_review(out['recovery']['programs'][pid],out['programs'][pid],drugs[pid],registry,trials,asof)
        if expected!=r: raise ValueError('Scientific claim cannot be reproduced: '+pid)
        if (site/'drugs'/pid/'index.html').read_text().count('id="autonomous-scientific-review"')!=1: raise ValueError('Missing/duplicate review page: '+pid)
    cases={c['id']:c for c in db['comparisons']}
    if set(cases)!=set(report['comparisons']): raise ValueError('Comparison scope mismatch')
    for cid,r in report['comparisons'].items():
        c=cases[cid]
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
