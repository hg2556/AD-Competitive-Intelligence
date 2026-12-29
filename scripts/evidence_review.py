"""Read-only program assessment. Never infers a program decision from trial status."""
from ad_common import ROOT,DATA,NOW,drugs,read,write,ncts,norm,config,fetch
from pathlib import Path
from datetime import date,timedelta
import re,json,time,csv,os
from registry_identity import details
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor

TODAY=date.fromisoformat(NOW[:10])
def day(s):
    try:return date.fromisoformat(s)
    except (ValueError,TypeError):return None

def study(raw,n):
    p=raw['protocolSection']; ident=p['identificationModule'];st=p['statusModule']
    if ident['nctId']!=n:raise ValueError('Study ID mismatch')
    posted=st['lastUpdatePostDateStruct']['date']
    if not day(posted) or day(posted)>TODAY:raise ValueError('Check posting date')
    sponsor=p.get('sponsorCollaboratorsModule',{})
    iv=p.get('armsInterventionsModule',{}).get('interventions',[])
    return dict(nct_id=n,title=ident['briefTitle'],status=st['overallStatus'],reason=st.get('whyStopped',''),
        phase=p.get('designModule',{}).get('phases',[]),conditions=p.get('conditionsModule',{}).get('conditions',[]),
        intervention_details=details(p.get('armsInterventionsModule',{})),
        interventions=[x['name'] for x in iv],synonyms=[a for x in iv for a in x.get('otherNames',[])],
        descriptions=[x.get('description','')[:260] for x in iv],sponsor=sponsor.get('leadSponsor',{}).get('name'),
        partners=[x.get('name') for x in sponsor.get('collaborators',[])],posted=posted,
        enrollment=p.get('designModule',{}).get('enrollmentInfo',{}),results=raw.get('hasResults'),
        endpoints=[x.get('measure') for x in p.get('outcomesModule',{}).get('primaryOutcomes',[])][:5],
        checked=NOW,source='https://clinicaltrials.gov/study/'+n)

def resolve(ids,local=None):
    cache={x['nct_id']:x for x in read('registry_checks.json')}; snap={x['nct_id']:x for x in read('clinical_trials.json','trials',True)}
    def get(n):
        prior=cache.get(n,{})
        cur=snap.get(n,{})
        if not local and prior and prior.get('intervention_details') and prior.get('checked','')[:10]>=str(TODAY-timedelta(days=6)) and prior['posted']>=str(cur.get('last_update') or '') and not prior.get('error'):return prior
        if not local and os.getenv('ATLAS_OFFLINE') and (cur or prior):
            if prior.get('intervention_details') and prior.get('posted','')>=str(cur.get('last_update') or ''):return prior
            iv=cur.get('intervention_details') or []
            # No download: use the dated study list, which has everything needed to match a drug and disease.
            return dict(nct_id=n,title=cur.get('title') or '',status=cur.get('status') or 'UNAVAILABLE',reason='',phase=cur.get('phase') or [],conditions=cur.get('conditions') or [],
                intervention_details=[],interventions=cur.get('interventions') or [],synonyms=[a for x in iv for a in x.get('aliases') or []],descriptions=[],sponsor=cur.get('company'),partners=[],
                posted=cur.get('last_update') or '',enrollment={},results=None,endpoints=[],checked='',source='https://clinicaltrials.gov/study/'+n)
        try:
            if local:raw=json.loads((Path(local)/n).read_bytes())
            else:
                time.sleep(1)
                raw=json.loads(fetch('https://clinicaltrials.gov/api/v2/studies/'+n,limit=10000000))
            x=study(raw,n)
            if x['posted']<max(str(cur.get('last_update') or ''),prior.get('posted','')):raise ValueError('Newer registry observation on file')
            return x
        except Exception as e:
            if prior and prior.get('posted','')>=str(cur.get('last_update') or ''):return dict(prior,error=str(e)[:120])
            return dict(nct_id=n,source='https://clinicaltrials.gov/study/'+n,status=cur.get('status','UNAVAILABLE'),posted=cur.get('last_update') or '',phase=cur.get('phase',[]),interventions=cur.get('interventions',[]),title=cur.get('title',''),sponsor=cur.get('company'),error=str(e)[:120],checked='')
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(get,sorted(ids)))
    write('registry_checks.json',rows)
    return {x['nct_id']:x for x in rows}

def found(term,text):
    t=norm(term)
    if not t:return False
    return bool(re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)',norm(text)))

def match(asset,t):
    pieces=[re.split(r'\s*\(',v)[0].strip() for v in asset.split('+')]
    names=' | '.join(t.get('interventions',[])+t.get('synonyms',[]))
    more=' '.join(t.get('descriptions',[]))+' '+t.get('title','')
    if all(found(x,names) for x in pieces):return 'Intervention text'
    if all(found(x,names+' '+more) for x in pieces):return 'Title or description'
    if any(found(x,names) for x in re.findall(r'\(([^)]+)\)',asset)):return 'Listed alias'
    return 'Check identity or combination'

def explain(t):
    reason=t.get('reason','').lower()
    if t.get('error'):return 'Registry refresh incomplete'
    if t['status'] in ('TERMINATED','WITHDRAWN','SUSPENDED'):
        if any(x in reason for x in ['did not achieve statistical significance','did not demonstrate efficacy','failed to meet the primary']):return 'Stopped · efficacy concern'
        if any(x in reason for x in ['strateg','business','resource','sponsor decision','study desig']):return 'Stopped · sponsor or design decision'
        return 'Stopped · check reason'
    if t['status']=='COMPLETED':return 'Completed · assess results'
    if t['status'] in ('UNKNOWN','UNAVAILABLE'):return 'Status uncertain'
    if t['status']=='NOT_YET_RECRUITING':return 'Planned · enrollment not established'
    return 'Registry follow-up'

def candidates(programs,trials):
    out=defaultdict(set)
    for r in programs:
        asset=r['Candidate / asset']
        terms=[x.strip() for x in re.split(r'[()]',asset) if re.fullmatch(r'[a-zA-Z]{2,9}[- ]?\d{3,8}',x.strip())]
        if asset in ('Mivelsiran','XPro1595'):terms=[asset]
        if not terms:continue
        for t in trials:
            if t['nct_id'] in ncts(r['NCT IDs']):continue
            if any(found(term,' '.join(t.get('interventions',[]))+' '+t['title']) for term in terms):
                out[r['Program ID']].add(t['nct_id'])
    return out

def export(name,rows):
    if not rows:return
    with (DATA/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(rows[0].keys())
        for r in rows:
            vals=[str(r.get(k) if r.get(k)!=None else '') for k in rows[0]]
            w.writerow(["'"+v if v.lstrip().startswith(('=','+','-','@')) else v for v in vals])

def main(local=None):
    programs=drugs(); trials=read('clinical_trials.json','trials',True)
    extra=candidates(programs,trials)
    # Carry separately flagged leads into the existing bounded direct NCT lookup.
    for row in read('registry_leads.json') if (DATA/'registry_leads.json').exists() else []:
        if row.get('program') in {p['Program ID'] for p in programs}:
            extra[row['program']].update(t for t in row['ids'][:5] if re.fullmatch(r'NCT[0-9]{8}',t))
    known={p['Program ID']:set(ncts(p['NCT IDs'])) for p in programs}
    ids=set().union(*known.values(),*extra.values())
    allstudies=resolve(ids,local)
    notes=config('scientific_context.json',{})
    queue={x['id']:x for x in read('pipeline_update_queue.json',required=True)}
    rows=[];audit=[];links=[]
    for p in programs:
        pid=p['Program ID'];name=p['Candidate / asset'];baseline='baseline' in str(p['Program status']).lower()
        q=queue[pid];evidence=notes.get(name,[])
        ss=[allstudies[n] for n in sorted(known[pid])]
        classifications=sorted(set(explain(t) for t in ss))
        for n in sorted(extra[pid]):
            t=allstudies[n]
            links.append(dict(program=pid,asset=name,company=p['Developer / company'],trial=n,trial_sponsor=t.get('sponsor'),status=t['status'],match=match(name,t),title=t['title'],source=t['source'],decision='Review relationship, sponsor and indication'))
        flags=list(q.get('reconciliation_flags',[]))
        if any(t.get('error') for t in ss):flags.append('Missing direct confirmation')
        if len(set(t['status'] for t in ss))>1:flags.append('Multiple trial statuses')
        if any(match(name,t).startswith('Check') for t in ss):flags.append('Check identity or combination')
        if any(len(t.get('interventions',[]))>=5 for t in ss):flags.append('Check individual trial arm')
        if any(t['status'] in ('UNKNOWN','UNAVAILABLE') or (day(t.get('posted')) and (TODAY-day(t['posted'])).days>365) for t in ss):flags.append('Check currency')
        if evidence:flags.append('Read supplemental source')
        if not ss:flags.append('No curated NCT')
        if extra[pid]:flags.append('Potential new link')
        priority='1 · decision review' if q.get('reconciliation_flags') or any(x.startswith('Stopped') for x in classifications) else '2 · investigate' if flags or q.get('company_evidence_leads') or 'Completed · assess results' in classifications else '3 · routine'
        row=dict(program=pid,asset=name,company=p['Developer / company'],baseline=baseline,stage=p['Latest documented stage'],original_status=p['Program status'],priority=priority,assessment=' | '.join(classifications) or 'Insufficient registry evidence',flags=' | '.join(flags),trials=', '.join(sorted(known[pid])),trial_status=' | '.join(t['nct_id']+' '+t['status'] for t in ss),updated=' | '.join(t['posted'] for t in ss),stopped_reason=' | '.join(t.get('reason','') for t in ss if t.get('reason')),identity=' | '.join(match(name,t) for t in ss),study_sources=' | '.join(t['source'] for t in ss),supplement=evidence[0] if evidence else '',source=evidence[1] if evidence else '',potential_links=', '.join(sorted(extra[pid])),curated_evidence=p['Stage evidence URL'],leads=len(q.get('company_evidence_leads',[])))
        rows.append(row)
        if baseline:audit.append(row)
    rows.sort(key=lambda x:(x['priority'],x['asset']))
    write('scientific_assessments.json',rows,links=links,summary=dict(baseline=len(audit),registry_errors=sum(bool(r.get('error')) for r in allstudies.values()),priority=dict(Counter(r['priority'] for r in audit))))
    export('baseline_review.csv',sorted(audit,key=lambda x:(x['priority'],x['asset'])))
    export('candidate_trial_links.csv',links)
    print('Programs',len(rows),'Baseline',len(audit),'Extra links',len(links),'Study IDs',len(ids),'Direct failures',[x for x in ids if allstudies[x].get('error')])
if __name__=='__main__':main()
