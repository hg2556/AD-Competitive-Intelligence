"""One explicit verification outcome per program.

Only an authorized person can make a program "Verified" (review_center.py). Everything here is an automated
comparison with ClinicalTrials.gov and is worded that way. It never edits the curated stage or status.
"""
import re
from datetime import date
from evidence_review import found

ONGOING = {'RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION', 'NOT_YET_RECRUITING'}
STOPPED = {'TERMINATED', 'WITHDRAWN', 'SUSPENDED'}
MAX_AGE = 365
LABELS = {
    'verified': 'Verified',
    'recheck': 'Recheck due',
    'registry_confirmed': 'Registry-confirmed',
    'regulatory': 'FDA record found',
    'registry_stopped': 'Registry: stopped',
    'registry_completed': 'Registry: completed',
    'registry_differs': 'Registry: differs from record',
    'registry_stale': 'Registry: out of date',
    'identity': 'Trial link needs review',
    'source': 'Dated source only',
    'unverified': 'Unverified',
}
MEANING = {
    'verified': 'An authorized reviewer approved the stage and status against a dated source within 90 days.',
    'recheck': 'An authorized review exists but is older than 90 days, or the linked evidence has changed since.',
    'registry_confirmed': 'A linked ClinicalTrials.gov study names this drug, covers Alzheimer’s disease, matches the recorded phase and was updated within 12 months. This is an automated check.',
    'registry_stopped': 'Every matching linked study is terminated, withdrawn or suspended. The stop reason belongs to the study and does not decide the program’s fate.',
    'registry_completed': 'The matching linked studies are complete and none is ongoing. Next steps are not established by the registry.',
    'registry_differs': 'An ongoing linked study names this drug, but its phase or status differs from the record.',
    'regulatory': 'An approved application for this drug is listed in Drugs@FDA. Indication details are in the label.',
    'registry_stale': 'The matching study has not been updated for 12 months, or its status is unknown.',
    'identity': 'A study is linked, but it does not clearly name this drug, combination or Alzheimer’s disease.',
    'source': 'No matching study is linked. The record rests on a dated source.',
    'unverified': 'No matching study and no source dated within 12 months.',
}


def day(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def phases(trial):
    out = set()
    for x in trial.get('phase') or []:
        m = re.search(r'([1-4])', str(x))
        if m:
            out.add(int(m[1]))
    return out


def stage_phases(stage):
    return {int(x) for x in re.findall(r'[1-4]', stage)} if re.search(r'phase', str(stage), re.I) else set()


def identity(asset, trial, aliases):
    """Reuse the existing name matcher, then documented aliases for the components it could not find."""
    # Every component must appear in the study title, its interventions or a documented alias.
    names = ' | '.join((trial.get('interventions') or []) + (trial.get('synonyms') or []) + [str(trial.get('title') or '')])
    known = {a['name'].casefold(): a['match'] for a in aliases if isinstance(a,dict) and 'name' in a and 'match' in a}
    parts = [v.strip() for v in asset.split('+') if v.strip()]
    def present(part):
        main = re.split(r'\s*\(', part)[0].strip()
        options = [main] + re.findall(r'\(([^)]+)\)', part)
        return any(found(k,names) or (k.casefold() in known and found(known[k.casefold()], names)) for k in options if k)
    return 'Study title, intervention text or documented alias' if parts and all(present(p) for p in parts) else ''


def alzheimer(trial):
    conditions = str(trial.get('conditions') or '')
    if re.search('alzheimer', conditions, re.I):
        return True
    # A title can establish the disease, unless the registry lists a different one.
    other = re.search(r'vascular|lewy|frontotemporal|parkinson|huntington|amyloidosis|heart failure|healthy volunteers?|healthy participants?|oncolog|carcinoma', conditions, re.I)
    return not other and bool(re.search('alzheimer', str(trial.get('title')), re.I))


def assess(program, registry, aliases, today, review=None, fda=None):
    """program: a master 'science' row. registry: checks by NCT id. Returns the outcome and its evidence."""
    if review and review['label'] in ('Verified', 'Recheck due'):
        state = 'verified' if review['label'] == 'Verified' else 'recheck'
        return result(state, 'Authorized review dated ' + review['date'], [], evidence=review['source'], date=review['date'])
    if fda and day(fda.get('date')) and day(fda['date']) <= today and re.search('approved', str(program['stage']), re.I):
        return result('regulatory', 'Drugs@FDA application ' + fda['application'], [], evidence=fda['url'], date=fda['date'])
    ids = sorted(set(re.findall(r'NCT\d{8}', str(program.get('studyLinks')) + ' ' + str(program.get('trials')))))
    linked = [registry[n] for n in ids if n in registry]
    rows = [dict(t, method=identity(program['asset'], t, aliases)) for t in linked]
    good = [t for t in rows if t['method'] and alzheimer(t) and day(t.get('posted')) and day(t['posted']) <= today]
    want = stage_phases(program['stage'])
    fresh = lambda t: day(t.get('posted')) and 0 <= (today - day(t['posted'])).days <= MAX_AGE
    note = lambda t: f"{t['nct_id']} · {t['status'].replace('_', ' ').lower()} · updated {t.get('posted') or 'not reported'}"
    listed = bool(re.search('discontinu|withdrawn|terminated', str(program['status']), re.I))
    if good:
        current = [t for t in good if t['status'] in ONGOING and fresh(t)]
        if current and not listed:
            same = [t for t in current if phases(t) & want]
            if same:
                return result('registry_confirmed', note(same[0]), same)
            if want and any(phases(t) for t in current):
                seen = sorted(set().union(*(phases(t) for t in current)))
                return result('registry_differs', 'Recorded ' + program['stage'] + '; registry phase ' + '/'.join(map(str, seen)) + ' · ' + note(current[0]), current,
                              proposal=dict(field='stage', current=program['stage'], registry='Phase ' + '/'.join(map(str, seen))))
            return result('registry_differs', 'The registry gives no comparable phase · ' + note(current[0]), current)
        stopped = [t for t in good if t['status'] in STOPPED]
        if stopped and len(stopped) == len(good):
            why = next((t.get('reason') for t in stopped if t.get('reason')), '') or 'No reason recorded'
            if listed and stopped:
                return result('registry_stopped', note(stopped[0]) + ' · agrees with the recorded status · reason given: ' + why, stopped)
            return result('registry_stopped', note(stopped[0]) + ' · reason given: ' + why, stopped,
                          proposal=dict(field='status', current=program['status'], registry='Linked study ' + stopped[0]['status'].lower()))
        if listed and current:
            return result('registry_differs', 'Recorded as discontinued, but ' + note(current[0]), current,
                          proposal=dict(field='status', current=program['status'], registry='Linked study ' + current[0]['status'].lower()))
        done = [t for t in good if t['status'] == 'COMPLETED']
        rest = [t for t in good if t['status'] not in STOPPED | {'COMPLETED'}]
        if done and not rest:
            return result('registry_completed', note(done[0]), done,
                          proposal=dict(field='status', current=program['status'], registry='Linked study completed'))
        return result('registry_stale', note((rest or good)[0]), rest or good)
    if rows:
        reason = ('The linked study does not name every part of this record' if any(not t['method'] for t in rows) else 'The linked study does not list Alzheimer’s disease' if not any(alzheimer(t) for t in rows) else 'The linked study has a missing or future update date')
        return result('identity', reason + ' · ' + note(rows[0]), rows)
    when = day(program.get('evidence_date'))
    if when and 0 <= (today - when).days <= MAX_AGE and str(program.get('source')).startswith('https://'):
        return result('source', 'Source dated ' + str(when), [], evidence=program['source'], date=str(when))
    return result('unverified', 'Latest source dated ' + str(when) if when else 'No dated source recorded', [], evidence=program.get('source') or '')


def result(state, reason, trials, evidence='', date='', proposal=None):
    t = trials[0] if trials else {}
    return dict(state=state, label=LABELS[state], reason=reason, trial=t.get('nct_id', ''), method=t.get('method', ''),
                date=date or t.get('posted') or '', checked=(t.get('checked') or '')[:10], evidence=evidence or t.get('source', ''), proposal=proposal)
