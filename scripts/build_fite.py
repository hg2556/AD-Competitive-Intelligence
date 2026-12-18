#!/usr/bin/env python3
"""FITE-AD: build reproducible, unverified failure-to-peer review leads.
Run from GitHub as python scripts/build_fite.py. Standard library only.
No network calls, no AI inference, no changes to curated pipeline or comparisons.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def aliases(name):
    text = str(name or '')
    parts = [re.sub(r'\([^)]*\)', '', text), *re.findall(r'\(([^)]*)\)', text)]
    return {p.strip() for p in parts if len(p.strip()) >= 5 and p.strip().lower() not in {'unknown', 'placebo', 'not verified'}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    root = parser.parse_args().root
    data = root / 'data'
    data.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    health = {}

    def load(name, key='records'):
        path = data / name
        if not path.exists():
            health[name] = {'status': 'Missing', 'count': 0}
            return []
        obj = json.loads(path.read_text(encoding='utf-8'))
        rows = obj.get(key)
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise ValueError(f'Invalid schema: {name}.{key}')
        health[name] = {'status': 'Loaded', 'count': len(rows), 'source_timestamp': obj.get('last_updated') or obj.get('last_checked')}
        return rows

    def write(name, obj):
        p = data / name
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        tmp.replace(p)

    html = (root / 'index.html').read_text(encoding='utf-8')
    match = re.search(r'<script\b[^>]*\bid=["\']dataset["\'][^>]*>(.*?)</script>', html, re.S)
    if not match:
        raise ValueError('Curated dataset not found in index.html')
    base = json.loads(match.group(1))

    def sheet(name):
        s = base[name]
        if any(len(r) != len(s['headers']) for r in s['rows']):
            raise ValueError(f'Invalid row width in {name}')
        return [dict(zip(s['headers'], r)) for r in s['rows']]

    programs = {p['Program ID']: p for p in sheet('AD Pipeline')}
    curated = sheet('MOA Failure Comparisons')
    if not programs or not curated:
        raise ValueError('Empty curated dataset; refusing to build')
    failures = load('moa_failure_intelligence.json')
    evidence = load('scientific_evidence.json')
    deals = load('deal_intelligence.json')
    trials = {t['nct_id']: t for t in load('clinical_trials.json', 'trials')}
    old = {r['id']: r for r in load('fite_intelligence.json')}
    # Optional, separately maintained human review file; never overwritten.
    decisions = {r['id']: r for r in load('fite_reviews.json')}
    patterns = {pid: [re.compile(r'(?<!\w)' + re.escape(a) + r'(?!\w)', re.I) for a in aliases(p['Candidate / asset'])] for pid, p in programs.items()}

    def match_ids(text):
        return {pid for pid, ps in patterns.items() if any(rx.search(str(text or '')) for rx in ps)}

    def ids(record):
        return {x for x in record.get('possible_program_ids', []) if x in programs}

    def target(p):
        return ' '.join(str(p.get('Primary target / pathway') or '').casefold().split())

    def profile(pid):
        p = programs[pid]
        return {'program_id': pid, 'candidate': p['Candidate / asset'], 'company': p['Developer / company'],
                'target': p.get('Primary target / pathway'), 'moa': p.get('Mode of action (summary)'),
                'modality': p.get('Modality (indicative)'), 'curated_stage': p.get('Latest documented stage'),
                'curated_status': p.get('Program status'), 'stage_evidence_date': p.get('Stage/status source date'),
                'stage_source': p.get('Stage evidence URL'),
                'linked_registry_trials': [{k: trials[n].get(k) for k in ('nct_id', 'phase', 'status', 'source', 'last_update')} for n in sorted(set(re.findall(r'NCT\d{8}', str(p.get('NCT IDs') or '')))) if n in trials]}

    def source_record(r):
        return {k: r.get(k) for k in ('id','title','source','source_type','date','company','categories','supporting_sources')}

    def links(pid):
        return {'possible_evidence': [source_record(r) for r in evidence if pid in ids(r) and len(ids(r)) == 1],
                'possible_deals': [dict(source_record(r), amount_mentions=r.get('amount_mentions', []), stage_mentions=r.get('stage_mentions', []), verified_deal_value=None, verified_stage_at_deal=None) for r in deals if any(p.get('program_id') == pid for p in r.get('possible_programs', []))]}

    records = {}
    def add(origin, failed_id, peer_id, source, historical=None):
        key = '|'.join([origin, str(source.get('id') or source.get('source')), str(failed_id), str(peer_id)])
        rid = hashlib.sha256(key.encode()).hexdigest()[:24]
        prev = old.get(rid, {})
        peer = profile(peer_id) if peer_id else None
        failed = profile(failed_id) if failed_id else None
        comparison = None
        if failed and peer:
            comparison = {k: {'historical': failed[k], 'peer': peer[k]} for k in ('moa','modality')}
        rec = dict(id=rid, origin=origin, first_detected=prev.get('first_detected',now), last_seen=now,
                   source=source, historical_comparison_id=historical, failed_program=failed, possible_successor=peer,
                   target_relationship='Exact recorded target label; biological equivalence not verified' if failed and peer else 'Unresolved',
                   descriptive_differences=comparison, observed_failure=None, failure_explanation=None,
                   causal_relationship=None, demonstrated_differentiation=None, evidence_grade=None,
                   commercial_validation=None, review_status='Pending scientific review',
                   outstanding_questions=['Confirm AD-specific trial outcome and program identity', 'Distinguish demonstrated limitation from hypothesis', 'Check whether peer addresses limitation and whether development preceded failure', 'Verify human evidence, current stage and deal terms'],
                   **(links(peer_id) if peer_id else {'possible_evidence': [], 'possible_deals': []}))
        if rid in decisions:
            rec['human_review'] = decisions[rid]
        records[rid] = rec

    failure_urls={r.get('source') for r in failures if r.get('source')}
    for r in failures:
        if r.get('related_primary_source') in failure_urls and r.get('source_type')=='Secondary news':
            continue  # Explicitly curated same-event references are attached to primary source.
        if not r.get('source'):
            continue
        matched = ids(r)
        if len(matched) != 1:
            add('New failure screening', None, None, source_record(r))
            continue
        fid = next(iter(matched)); t = target(programs[fid])
        peers = [pid for pid,p in programs.items() if pid != fid and t and t not in {'unknown','not disclosed','other','not specified'} and target(p) == t]
        for pid in peers or [None]:
            add('New failure screening', fid, pid, source_record(r))

    # Enrich the known comparisons without altering their original evidence grades.
    curated_profiles = []
    for c in curated:
        peer_text = str(c.get('New candidate / approach') or '').split(';')[0]
        matched = match_ids(peer_text) if str(c.get('New developer')).casefold() != 'not verified' else set()
        curated_profiles.append({'comparison_id': c['Comparison ID'], 'curated_comparison': c,
                                 'possible_successor_programs': [dict(profile(pid), **links(pid)) for pid in sorted(matched)],
                                 'link_status': 'Exact-name candidate linkage; verify' if matched else 'No verified automatic linkage',
                                 'review_status': 'Curated baseline retained; not freshly revalidated'})
    # Keep historical leads even if an upstream feed stops returning them.
    for rid, r in old.items():
        if rid not in records:
            records[rid] = dict(r, current_input=False)
    for rid, r in records.items():
        if r.get('last_seen') == now:
            r['current_input'] = True
        if rid in decisions:
            r['human_review'] = decisions[rid]
    out = {'schema_version': 1, 'last_updated': now, 'total_records': len(records),
           'new_records': len(set(records)-set(old)), 'curated_count': len(curated_profiles),
           'source_health': health, 'records': sorted(records.values(), key=lambda r:r['id']),
           'curated_profiles': curated_profiles,
           'limitations': 'Screening only. Exact recorded target and candidate matches do not prove a successor relationship, clinical failure, mechanistic rescue or commercial validation. All new comparisons require scientific review. No fresh revalidation of curated stages.'}
    write('fite_intelligence.json', out)
    print(f'FITE: {len(curated_profiles)} curated profiles; {len(records)} review leads; {out["new_records"]} new.')


if __name__ == '__main__':
    main()
