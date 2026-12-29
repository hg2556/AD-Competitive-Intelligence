"""Read-only guards. Quality targets warn; broken contracts and severe regressions block."""
import json,sys,os
from pathlib import Path
def audit(data,science):
    rows=data['rows'];m=data['metrics']
    if not rows or len(rows)!=m['total'] or len({r['company'] for r in rows})!=len(rows):raise ValueError('Invalid source cohort')
    us=[r for r in rows if r['tier']=='US listed']
    if not us:raise ValueError('US scope missing')
    for r in rows:
        if any('candidate candidate' in k for k in r['links']) or len(set(r['links'].values()))!=len(r['links']):raise ValueError('Repeated source labels or URLs')
    s=science['summary']
    if s['baseline_cohort']<142 or s['proposed_machine_reviewed']<18:raise ValueError('Baseline or FITE review scope fell below the release floor')
    metrics=[('News',m['news'],m['total'],75,20),('US news',m['us_news'],len(us),90,20),('US pipeline read',m['us_pages'],len(us),90,50),('US URL',sum(r['direct'] for r in us),len(us),95,60),('Baseline trial facts',s['baseline_with_checked_trial_facts'],s['baseline_cohort'],85,40),('FITE full text',s['proposed_with_full_text'],s['proposed_comparisons'],80,0)]
    failures=[]
    for label,n,total,target,floor in metrics:
        if not total or n<0 or n>total:raise ValueError(label)
        print(f"{label} {n}/{total} · target {target}% · {'below target' if n*100<target*total else 'on target'}")
        if n*100<floor*total:failures.append(label)
    prior=[x for x in sorted(data['history']) if x<data['asof']]
    if prior:
        prev=data['history'][prior[-1]]
        for key in ['news','pipeline_read','us_news','us_pages']:
            size='us_total' if key.startswith('us_') else 'total'
            if prev.get(size)==m[size] and key in prev and prev[key]-m[key]>m[size]*.15:failures.append(key+' fell over 15 percentage points')
    if failures:raise ValueError('Release blocked pending source review: '+', '.join(failures))
if __name__=='__main__':
    read=lambda n:json.loads(Path('site/data/'+n+'.json').read_text())
    audit(read('source-monitor'),read('scientific-adjudication'))
