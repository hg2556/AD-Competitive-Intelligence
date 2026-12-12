from ad_common import *
# Build review packets, not a causal inference engine. No paid API.
rows=[]
for r in read('fite_intelligence.json',required=True):
    rows.append(dict(id=r['id'],comparison=r,observed_failure=None,causal_limitation=None,demonstrated_rescue=None,evidence_grade=None,review_status='Scientific review required',review_questions=['Was the primary endpoint met?','Was target engagement demonstrated?','What limitation was observed versus hypothesized?','Does the peer address that specific limitation?','What human evidence validates the redesign?','Did the peer predate the failure?']))
write('moa_analysis_queue.json',rows,source_health=HEALTH,note='Evidence packets only; no AI interpretation or automated causal claims')
