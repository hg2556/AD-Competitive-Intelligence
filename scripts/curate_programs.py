#!/usr/bin/env python3
"""Apply dated, sourced corrections to the curated program table, and keep registry-based statuses current.

config/program_corrections.json holds three lists:
  corrections      one program, with the earlier value (expected) and the corrected value (new) of each field
  additions        complete rows for programs that were missing
  registry_status  programs whose status is read from their linked ClinicalTrials.gov studies on every run

A correction is applied only while the record still holds the expected value. Fields set by an approved review
(data/verified_update_history.json) are never touched. Nothing here marks a program as Verified.
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(os.environ.get('AD_ROOT', Path(__file__).resolve().parents[1]))
CONFIG = 'config/program_corrections.json'
STAGE, STATUS, WHEN, URL = 'Latest documented stage', 'Program status', 'Stage/status source date', 'Stage evidence URL'
ONGOING = {'RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION'}
ENDED = {'TERMINATED', 'WITHDRAWN', 'SUSPENDED'}
BASELINE = 'Baseline only - recheck'
WORDS = dict(ongoing='Trial ongoing', planned='Trial registered, not started', stopped='Trial stopped early',
             completed='Trial completed; next step not confirmed', stale='No trial update in over a year')
MAX_AGE = 365
IMAGING = re.compile(r'\b(?:18-?F|F-?\s?18|11-?C|C-?\s?11|64Cu|PET|radiotracer|tracer|flortaucipir|florbeta\w+|flutemetamol)\b', re.I)


def registry(root):
    """The newest dated observation of each study."""
    out = {}
    for name, key, stamp in (('clinical_trials', 'trials', 'last_update'), ('registry_checks', 'records', 'posted')):
        path = root / 'data' / (name + '.json')
        if not path.exists():
            continue
        for t in json.loads(path.read_text(encoding='utf-8'))[key]:
            when = str(t.get(stamp) or '')[:10]
            if re.fullmatch(r'\d{4}-\d\d-\d\d', when) and when >= out.get(t['nct_id'], ('', ''))[1]:
                out[t['nct_id']] = (t.get('status'), when)
    return out


def trial_status(ids, studies, today):
    """Plain wording for the linked studies: (status, study used, date the registry was updated)."""
    known = [(n, *studies[n]) for n in ids if n in studies and studies[n][0] and studies[n][0] != 'UNAVAILABLE' and date.fromisoformat(studies[n][1])<=today]
    if not known:
        return None
    fresh = [k for k in known if (today - date.fromisoformat(k[2])).days <= MAX_AGE]
    newest = lambda rows: max(rows, key=lambda k: k[2])
    for word, rows in (('ongoing', [k for k in fresh if k[1] in ONGOING]), ('planned', [k for k in fresh if k[1] == 'NOT_YET_RECRUITING']),
                       ('stale', [k for k in known if k[1] not in ENDED | {'COMPLETED'}]), ('completed', [k for k in known if k[1] == 'COMPLETED']),
                       ('stopped', known)):
        if rows:
            pick = newest(rows)
            return WORDS[word], pick[0], pick[2]


def validate(cfg, headers):
    if cfg.get('schema_version') != 1:
        raise ValueError('Invalid program corrections')
    seen = set()
    for c in cfg['corrections']:
        if c['program'] in seen:
            raise ValueError('Two corrections for ' + c['program'])
        seen.add(c['program'])
        for field, change in c['fields'].items():
            if field not in headers or field == 'Program ID' or set(change) != {'expected', 'new'}:
                raise ValueError('Invalid correction: ' + c['program'] + ' / ' + field)
        if URL in c['fields'] and not str(c['fields'][URL]['new']).startswith('https://'):
            raise ValueError('HTTPS source required: ' + c['program'])
    for r in cfg['additions']:
        if set(r) != set(headers) or r['Program ID'] in seen or not str(r[URL]).startswith('https://'):
            raise ValueError('Invalid added program: ' + str(r.get('Program ID')))
        date.fromisoformat(r[WHEN])
        seen.add(r['Program ID'])


def curate(rows, headers, cfg, studies, approved, today):
    """Update rows in place. Returns counts and the corrections that no longer fit the record."""
    validate(cfg, headers)
    col = {h: i for i, h in enumerate(headers)}
    byid = {r[0]: r for r in rows}
    done, skipped = 0, []
    for c in cfg['corrections']:
        row = byid.get(c['program'])
        if row is None:
            skipped.append(c['program'] + ': program not found')
            continue
        for field, change in c['fields'].items():
            now = row[col[field]]
            if now == change['new'] or (c['program'], field) in approved:
                continue
            if now == change['expected']:
                row[col[field]] = change['new']
                done += 1
            elif not (c['program'] in cfg['registry_status'] and field in (STATUS, WHEN, URL, 'Source classification')):
                skipped.append(c['program'] + ' / ' + field + ': changed since the check')
    names = {(r[col['Candidate / asset']].casefold(), r[col['Developer / company']].casefold()) for r in rows}
    added = 0
    for r in cfg['additions']:
        if r['Program ID'] in byid:
            continue
        if (r['Candidate / asset'].casefold(), r['Developer / company'].casefold()) in names:
            skipped.append(r['Program ID'] + ': the same program is already listed')
            continue
        rows.append([r[h] for h in headers])
        byid[r['Program ID']] = rows[-1]
        names.add((r['Candidate / asset'].casefold(),r['Developer / company'].casefold()))
        added += 1
    live = 0
    for pid in cfg['registry_status']:
        row = byid.get(pid)
        # A status written by a person is left alone.
        if row is None or (pid, STATUS) in approved or row[col[STATUS]] not in {BASELINE, 'registry', 'Trial status not confirmed', *WORDS.values()}:
            continue
        found = trial_status(re.findall(r'NCT\d{8}', str(row[col['NCT IDs']])), studies, today)
        if not found:
            if row[col[STATUS]] == 'registry':
                row[col[STATUS]] = 'Trial status not confirmed'
            continue
        values = {STATUS: found[0], WHEN: found[2], URL: 'https://clinicaltrials.gov/study/' + found[1],
                  'Source classification': 'Registry record', 'Review priority': 'Routine — source checked'}
        for field, value in values.items():
            if (pid, field) not in approved and row[col[field]] != value:
                row[col[field]] = value
                live += 1
    return dict(corrected=done, added=added, status_fields=live, skipped=skipped)


def run(root=ROOT, apply=False, today=None):
    from apply_verified_updates import PAT, atomic
    config = root / CONFIG
    if not config.exists():
        return None
    index = root / 'index.html'
    page = index.read_text(encoding='utf-8')
    found = list(PAT.finditer(page))
    if len(found) != 1:
        raise ValueError('Expected exactly one embedded dataset')
    m = found[0]
    dataset = json.loads(m[2])
    sheet = dataset['AD Pipeline']
    before_rows = json.loads(json.dumps(sheet['rows'], ensure_ascii=False))
    before = json.dumps(before_rows, ensure_ascii=False)
    ledger = root / 'data/verified_update_history.json'
    history = json.loads(ledger.read_text(encoding='utf-8'))['records'] if ledger.exists() else []
    approved = {(r['program_id'], f) for r in history for f in r['after']}
    from program_change_history import changes, load, batch, rollback, FILENAME
    cfg=json.loads(config.read_text(encoding='utf-8'))
    journal=load(root)
    mode=cfg.get('mode','apply')
    if mode=='hold':
        return dict(corrected=0,added=0,status_fields=0,skipped=[])
    if mode=='rollback_latest':
        latest=next((x for x in reversed(journal['batches']) if x.get('at')==cfg.get('rollback_batch') and not x.get('rolled_back') and x.get('kind','apply')=='apply'),None)
        report=rollback(sheet['rows'],sheet['headers'],latest,approved) if latest else dict(corrected=0,added=0,status_fields=0,skipped=[])
    elif mode=='apply':
        latest=None
        report=curate(sheet['rows'],sheet['headers'],cfg,registry(root),approved,today or date.today())
    else:
        raise ValueError('Unknown curation mode')
    if apply and json.dumps(sheet['rows'], ensure_ascii=False) != before:
        payload = json.dumps(dataset, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        for a, b in (('<', '\\u003c'), ('>', '\\u003e'), ('&', '\\u0026')):
            payload = payload.replace(a, b)
        delta=changes(before_rows,sheet['rows'],sheet['headers'])
        if latest is not None:latest['rolled_back']=True
        entry=batch(delta);entry['kind']='rollback' if mode=='rollback_latest' else 'apply'
        journal['batches'].append(entry)
        # Both changes are persisted in the same guarded Git commit, only after all publication checks.
        atomic(root/FILENAME,json.dumps(journal,ensure_ascii=False,indent=2))
        atomic(index, page[:m.start(2)] + payload + page[m.end(2):])
    print('Program records:', report['corrected'], 'fields corrected,', report['added'], 'programs added,', report['status_fields'], 'registry fields refreshed' + ('' if apply else ' (dry run)'))
    for line in report['skipped']:
        print('::warning::Correction not applied:', line)
    return report


def gaps(root=ROOT):
    """Ongoing Alzheimer's drug studies that no program record names, and records their registry entries contradict."""
    import verification
    config = json.loads((root / CONFIG).read_text(encoding='utf-8'))
    db = json.loads((root / 'data/atlas_db.json').read_text(encoding='utf-8'))['drugs']
    trials = json.loads((root / 'data/clinical_trials.json').read_text(encoding='utf-8'))['trials']
    linked = {n for d in db for n in d['trials']} | set(config.get('left_out', {}))
    words = {re.split(r'\s*\(', part)[0].strip() for d in db for name in [d['name'], *[a['name'] for a in d['aliases']]] for part in [*name.split('+'), *re.findall(r'\(([^)]+)\)', name)]}
    pattern = re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(w) for w in sorted(words, key=len, reverse=True) if len(w) > 3) + r')(?!\w)', re.I)
    missing = []
    for t in trials:
        kinds = {x.get('type') for x in t.get('intervention_details') or []}
        if t['nct_id'] in linked or t.get('status') not in ONGOING | {'NOT_YET_RECRUITING'} or not verification.phases(t) or not kinds & {'DRUG', 'BIOLOGICAL', 'GENETIC'} or not verification.alzheimer(t):
            continue
        text = ' '.join([t.get('title') or '', *(t.get('interventions') or []), *[a for x in t.get('intervention_details') or [] for a in x.get('aliases') or []]])
        # Scans and tracers are not treatments.
        if IMAGING.search(' '.join(t.get('interventions') or [])):
            continue
        if not pattern.search(text):
            missing.append(dict(trial=t['nct_id'], title=t.get('title'), sponsor=t.get('company'), interventions=t.get('interventions'), phase=t.get('phase'), updated=t.get('last_update')))
    differ = [dict(program=d['id'], name=d['name'], recorded=d['stage'] + ' · ' + d['status'], registry=d['verification']['reason']) for d in db if d['verification']['state'] in ('registry_differs', 'identity')]
    return missing, differ


def report_gaps(root=ROOT):
    missing, differ = gaps(root)
    lines = ['### Drug record check', '%d ongoing Alzheimer’s drug studies have no matching record; %d records need a look.' % (len(missing), len(differ)), '']
    lines += ['- No record: %s · %s · %s · https://clinicaltrials.gov/study/%s' % (m['trial'], ', '.join(m['interventions'] or [])[:90], m['sponsor'], m['trial']) for m in missing]
    lines += ['- Look at: %s %s · recorded %s · %s' % (d['program'], d['name'], d['recorded'], d['registry']) for d in differ]
    print('\n'.join(lines))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n\n')
    return missing, differ


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--gaps', action='store_true', help='list studies without a record and records the registry contradicts')
    a = p.parse_args()
    report_gaps() if a.gaps else run(apply=not a.dry_run)
