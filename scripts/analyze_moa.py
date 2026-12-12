#!/usr/bin/env python3
"""Build FITE review packets from both curated and automated comparisons."""
from ad_common import DATA, HEALTH, write
import json

QUESTIONS = ['Was the primary endpoint met?', 'Was target engagement demonstrated?',
             'What limitation was observed versus hypothesized?',
             'Does the peer address that specific limitation?',
             'What human evidence validates the redesign?', 'Did the peer predate the failure?']

def main():
    name = 'fite_intelligence.json'
    obj = json.loads((DATA / name).read_text(encoding='utf-8'))
    rows = []
    seen = set()
    counts = {}
    for key in ('curated_profiles', 'records'):
        items = obj[key]
        if not isinstance(items, list) or any(not isinstance(r, dict) for r in items):
            raise ValueError(f'Invalid FITE collection: {key}')
        counts[key] = len(items)
        for r in items:
            curated = key == 'curated_profiles'
            identifier = r.get('comparison_id' if curated else 'id')
            if not isinstance(identifier, str) or not identifier.strip():
                raise ValueError(f'Missing identifier in {key}')
            identifier = 'curated:' + identifier if curated else identifier
            if identifier in seen:
                raise ValueError(f'Duplicate review packet ID: {identifier}')
            seen.add(identifier)
            c = r.get('curated_comparison') if curated else None
            if curated and not isinstance(c, dict):
                raise ValueError(f'Missing curated comparison: {identifier}')
            packet = dict(id=identifier, comparison=r,
                          origin='Curated baseline' if curated else 'Automated screening',
                          observed_failure=c.get('Observed failure') if curated else r.get('observed_failure'),
                          causal_limitation=None, demonstrated_rescue=None,
                          evidence_grade=c.get('Evidence grade (conservative)') if curated else None,
                          review_status='Curated baseline; fresh scientific review required' if curated else 'Scientific review required',
                          review_questions=list(QUESTIONS))
            if curated:
                packet.update(hypothesized_limitation=c.get('Possible explanation (not proven)'),
                              proposed_differentiation=c.get('What is different / rationale'),
                              evidence_level=c.get('Evidence level'),
                              remaining_risk=c.get('Remaining risk / next test'),
                              evidence_grade_provenance='Inherited curated baseline; not freshly revalidated',
                              evidence_urls=[c[k] for k in ('Historical evidence URL','New program evidence URL','Additional evidence URL') if c.get(k)])
            else:
                packet.update(hypothesized_limitation=r.get('failure_explanation'),
                              proposed_differentiation=r.get('descriptive_differences'),
                              evidence_grade_provenance='Not graded by automation')
            if 'human_review' in r:
                packet['human_review'] = r['human_review']
            rows.append(packet)
    for key, field in [('curated_profiles','curated_count'),('records','total_records')]:
        if field in obj and obj[field] != counts[key]:
            raise ValueError(f'FITE count mismatch: {field}')
    if not counts['curated_profiles']:
        raise ValueError('No curated FITE profiles; refusing to replace review queue')
    HEALTH[name] = dict(status='available', count=len(rows), source_date=obj.get('last_updated'),
                        curated_count=counts['curated_profiles'], automated_count=counts['records'])
    write('moa_analysis_queue.json', rows, source_health=HEALTH,
          curated_count=counts['curated_profiles'], automated_count=counts['records'],
          note='Curated baseline evidence retained; automated leads ungraded. No AI interpretation or automated causal claims.')
    print(f"MOA review: {counts['curated_profiles']} curated + {counts['records']} automated = {len(rows)} packets")

if __name__ == '__main__':
    main()
