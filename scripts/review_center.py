"""Validate batches against the last published review snapshot, then rebuild the public desk."""
import json,os,re,sys,hashlib
from datetime import datetime,timezone
from pathlib import Path
from ad_common import ROOT,DATA,drugs,ncts,sheet,norm
from apply_verified_updates import PAT,atomic,digest,iso,url
CONFIG=ROOT/'config'
LOG=DATA/'review_history.json'
DESK=DATA/'review_desk.json'
INDEX=ROOT/'index.html'
OWNER='hg2556'
STAGE='Latest documented stage';STATUS='Program status';DATE='Stage/status source date';URL='Stage evidence URL'
TRIAL='NCT IDs';CT='ClinicalTrials.gov'
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(path):return json.loads(path.read_text())
def put(path,obj):atomic(path,json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
def history():return read(LOG) if LOG.exists() else dict(entries=[],batches={})
def clean(t,limit=1800):
    require(isinstance(t,str) and 0<len(t.strip())<=limit and not any(c in t for c in '<>\0'),'Invalid text or missing field')
    return t.strip()
def latest(log):
    return {x['key']:x for x in log['entries']}
def pairkey(a,b):return digest([norm(a),norm(b)])[:20]
def queues(m,e,log):
    out={};last=latest(log)
    raw={x['Program ID']:x for x in drugs()}
    science={r['asset']:r for r in m['science']}
    def add(k,group,title,company,cur,proposal,notes,links,grade,**extra):
        r=dict(key=k,group=group,title=title,company=company or '',current=cur,proposal=proposal,notes=notes,links=list(dict.fromkeys(x for x in links if isinstance(x,str) and x.startswith('https://'))),grade=grade,**extra)
        if k in out:
            require(out[k]==r,'Ambiguous identity '+k)
        out[k]=r
    for r in m['science']:
        p=raw[r['id']];now={k:p[k] for k in [STAGE,STATUS,DATE,URL]}
        add('P-'+r['id'],'Programs',r['asset'],r['company'],now,{'stage':p[STAGE],'status':p[STATUS]},[r['priority'],r['assessment'],r['trials'],r['posted'],r['context'],*r['issues'],*[a['title'] for a in r['publications']+r['asset_mentions']]], [r['source'],*r['studyLinks'],p[URL],*[a['source'] for a in r['publications']+r['asset_mentions']]],r['evidence'],pid=r['id'],baseline=r['baseline'])
    seen=set()
    for r in read(CONFIG/'fite_candidates.json'):
        a,b=r['from'],r['to'];seen.add(pairkey(a,b))
        evidence=read(CONFIG/'scientific_context.json')[a][1]
        add('F-'+r['id'],'FITE proposals',a+' → '+b,r['id'],{'Original':a,'Alternative':b,'Trial':r['trial'],'Decision':r['decision']},{'difference':r['difference'],'uncertainty':r['uncertainty'],'trial':r['trial']},[r['difference'],r['uncertainty']],[evidence,'https://clinicaltrials.gov/study/'+r['trial']],'Formal proposal',original=a,alternative=b,initial=r['decision'])
    for r in m['pairs']:
        a,b=r['asset'],r['alternative'];key=pairkey(a,b)
        if key in seen:continue
        ids=ncts(science[b]['studyLinks'])
        add('S-'+key,'FITE shortlist',a+' → '+b,' / '.join(r['companies']),{'Original':a,'Alternative':b,'Stage':r['stage'],'Reason':r['reason']},{'difference':' → '.join(str(x) for x in r['mechanisms']),'uncertainty':'','trial':ids[0] if len(ids)==1 else ''},[r['reason'],r['targets'],r['modalities'],r['stop'],'Confirm the comparator trial and clinical rationale.'],[r['source'],*r['studyLinks']],'Rank '+str(r['rank'])+' • hypothesis',original=a,alternative=b,allowed=ids)
    for r in e['links']:
        p=raw[r['program']]
        add('T-'+r['program']+'-'+r['trial'],'Trial links',r['asset']+' · '+r['trial'],r['company'],{TRIAL:p[TRIAL],CT:p[CT]},{'trial':r['trial']},[r['title'],r['status'],r['trial_sponsor'],r['decision']],[r['source'],p[URL]],r['match'],pid=r['program'])
    for r in m['leads']:
        key='D-'+digest([r['source'],r['asset'],r['company']])[:22]
        add(key,'Discovery',r['asset'],r['company'],{'Origin':r['kind'],'Trial':r.get('trial'),'Status':r.get('status')},{'asset':r['asset'],'company':r['company'] or ''},[r.get('title'),r.get('phase'),r.get('date'),'Approval adds a reviewed lead only.'],[r['source']],'Verify identity')
    # The proposed historical cases use the existing owner-authorized review ledger,
    # not a separate approval system or an automatic scientific promotion.
    for r in read(CONFIG/'therapy_comparisons.json')['records']:
        if r['review_status'] != 'pending':
            continue
        add('Q-'+r['id'],'Atlas comparisons',r['earlier']+' → '+r['later'],'',
            {'Claim fingerprint':digest(r)}, {'decision':'Confirm this exact source-linked comparison'},
            [r['observed'],r['hypothesis'],r['difference'],r['uncertainty'],r['later_result']],
            [r['earlier_source'],r['later_source'],r['extra_source']], 'Expert review pending')
    for k,x in last.items():
        if k not in out:
            out[k]=dict(x['record'],archived=True)
    for k,r in out.items():
        x=last.get(k,{})
        r['state']=x.get('state',r.get('initial','pending'));r['last']=x.get('id','')
        if x.get('values'):r['proposal']=x['values']
        if k.startswith('Q-') and x and r['current']!=x['record']['current']:
            r['changed']=True
            r['state']='pending'
        if x and r['state']=='approved' and (r['notes']!=x['record']['notes'] or r['links']!=x['record']['links']):
            r['changed']=True
        r['version']=digest(r)
    return out
def pending(log):
    new=[];files={p.name:p for p in CONFIG.glob('review-*.json')}
    for f,h in log['batches'].items():
        require(f in files and digest(read(files[f]))==h,'Historical review file missing or changed: '+f)
    for name,path in sorted(files.items()):
        if name not in log['batches']:
            require(re.fullmatch(r'review-[a-z0-9-]{8,80}\.json',name),'Keep original review filename')
            new.append((name,read(path)))
    return new
# id checks below use GitHub event context, never input from the submitted JSON
OWNER_ID='77214521'
REPO_ID='1493194984'
REPO='hg2556/AD-Competitive-Intelligence'
ISSUE_TITLE='Authorize AD review'
def authorized_issue(event, actor, actor_id, trigger, ids):
    require(event.get('action')=='opened','Only new submissions can authorize')
    repo=event['repository'];sender=event['sender'];issue=event['issue']
    require(str(repo['id'])==REPO_ID and str(repo['owner']['id'])==OWNER_ID and repo['full_name']==REPO,'Wrong repository')
    require(issue['title']==ISSUE_TITLE and 'pull_request' not in issue,'Invalid authorization title')
    require(sender['type']=='User' and actor==sender['login']==issue['user']['login']==trigger,'User identity mismatch or third-party rerun')
    require(actor_id==str(sender['id'])==str(issue['user']['id']),'GitHub account mismatch')
    require(actor_id==OWNER_ID or (re.fullmatch('[1-9][0-9]*(,[1-9][0-9]*)*',ids) and actor_id in ids.split(',')),'Account is not on owner allowlist')
    require(isinstance(issue['number'],int) and issue['number']>0,'Invalid issue')
    return {'login':actor,'account_id':actor_id,'issue':issue['number'],'submitted':issue['created_at']}
def parse_issue(body):
    body=body.strip()
    require(len(body.encode())<=60000 and body.startswith('```json\n') and body.endswith('\n```'),'Paste only the complete code block')
    def unique(items):
        require(len(items)==len(dict(items)),'Duplicate JSON field')
        return dict(items)
    b=json.loads(body[8:-4],object_pairs_hook=unique)
    require(set(b)=={'schema','file','head','items'} and b['schema']==1 and re.fullmatch('review-[0-9]+-[a-z0-9]+[.]json',b['file']),'Unexpected submission format')
    require(isinstance(b['items'],list) and 1<=len(b['items'])<=50,'Submit 1–50 decisions')
    for x in b['items']:
        require(set(x)<=set('version values source date reason checked key action at reverse label'.split()),'Unexpected field')
        require(isinstance(x['values'],dict) and isinstance(x['label'],str),'Invalid proposal')
    return b
def principal():
    actor=os.environ['GITHUB_ACTOR'];aid=os.environ.get('GITHUB_ACTOR_ID','')
    trigger=os.getenv('GITHUB_TRIGGERING_ACTOR','')
    require(os.getenv('GITHUB_REPOSITORY')==REPO and os.getenv('GITHUB_REF')=='refs/heads/main','Only main can publish')
    require(os.getenv('GITHUB_RUN_ATTEMPT')=='1','Re-run blocked. Submit a new review after checking History.')
    event=read(Path(os.environ['GITHUB_EVENT_PATH']))
    return authorized_issue(event,actor,aid,trigger,os.getenv('AD_REVIEWER_IDS','')),parse_issue(event['issue']['body'].replace('\r\n','\n'))

def apply():
    log=history();files=pending(log)
    auth=None
    if os.getenv('GITHUB_ACTIONS')=='true':
        require(not files,'Direct review uploads disabled. Use the authenticated GitHub authorization flow.')
        if os.getenv('GITHUB_EVENT_NAME')!='issues':return
        auth,b=principal()
        name=b['file']
        seen=log.get('authorizations',{})
        require(name not in seen and name not in log['batches'],'Previously processed review')
        require(not any(x['issue']==auth['issue'] for x in seen.values()),'Already processed issue')
        files=[(name,b)]
    if not files:return
    require(DESK.exists(),'Deploy the center before reviewing')
    prior=latest(log);desk=read(DESK)
    require(desk['head']==digest(log),'Review ledger changed')
    rows={r['key']:r for r in desk['rows']}
    require(desk['head']==digest(log),'Review ledger changed')
    html=INDEX.read_text();mat=PAT.search(html);db=json.loads(mat[2]);table=db['AD Pipeline']
    columns=table['headers'];programs={row[columns.index('Program ID')]:row for row in table['rows']}
    ledger=DATA/'verified_update_history.json';verified=read(ledger)
    touched=set();changed=set();now=datetime.now(timezone.utc).isoformat()
    for name,b in files:
        require(b['schema']==1 and b['file']==name and b['head']==desk['head'],'Stale batch or renamed file. Refresh and re-review.')
        require(0<len(b['items'])<=500,'Use 1–500 decisions per file')
        for i,item in enumerate(b['items']):
            k=item['key'];r=rows[k];prev=prior.get(k)
            require(k not in touched and r['version']==item['version'],'Conflict for '+k)
            touched.add(k)
            if auth:require(item['label']==r['title'],'Displayed item does not match current record')
            action=item['action'];require(action in ['approved','rejected','deferred','undo'],'Invalid decision')
            require(action=='undo' or (r['state']!='approved' and not r.get('archived')),'Reverse the previous approval first')
            reason=clean(item['reason']);who=auth['login'] if auth else clean(item['reviewer'],90)
            timestamp=datetime.fromisoformat(item['at'].replace('Z','+00:00'))
            require(timestamp.tzinfo and timestamp.timestamp()<=datetime.now(timezone.utc).timestamp()+300,'Invalid timestamp')
            reviewed=auth['submitted'][:10] if auth else timestamp.astimezone(timezone.utc).date().isoformat()
            values=r['proposal'];state=action;before={};after={};source='';date=''
            record={field:v for field,v in r.items() if field not in ['version','last','state','archived']}
            pid=r.get('pid');row=programs.get(pid)
            def change(field,old,new):
                if old==new:return
                require(row is not None and row[columns.index(field)]==old and (pid,field) not in changed,'Conflicting update '+k+' '+field)
                changed.add((pid,field));before[field]=old;after[field]=new;row[columns.index(field)]=new
            if action=='undo':
                require(prev and prev['action']!='undo' and prev['id']==item['reverse'],'Can only undo the latest decision')
                state=prev['previous'];values=prev['record']['proposal']
                for field,v in prev['before'].items():change(field,prev['after'][field],v)
                source=prev['source'];date=prev['date']
            if action=='approved':
                source=url(clean(item['source'],2500));date=item['date']
                require(len(reason)>=8,'A meaningful rationale is required')
                require(iso(date)<=iso(reviewed),'Evidence cannot postdate review')
                require(item.get('checked') is True,'Confirm evidence first')
                v=item['values'];require(set(v)==set(values),'Unexpected proposal fields')
                values={field:clean(value) for field,value in v.items()}
                if k.startswith('P-'):
                    cur=r['current']
                    require(row[columns.index('Candidate / asset')]==r['title'] and all(row[columns.index(f)]==x for f,x in cur.items()),'Program changed since review')
                    if values['stage']!=cur[STAGE] or values['status']!=cur[STATUS]:
                        if cur[DATE]:require(iso(date)>=iso(cur[DATE]),'Source older than current record')
                        for f,x in [(STAGE,values['stage']),(STATUS,values['status']),(DATE,date),(URL,source)]:change(f,cur[f],x)
                elif k.startswith('T-'):
                    n=values['trial'];require(n==r['proposal']['trial'] and re.fullmatch('NCT[0-9]{8}',n),'Trial mismatch')
                    cur=r['current'];require(n not in ncts(cur[TRIAL]),'Already linked')
                    change(TRIAL,cur[TRIAL],'; '.join(ncts(cur[TRIAL])+[n]))
                    if not cur[CT]:change(CT,cur[CT],'https://clinicaltrials.gov/study/'+n)
                elif k.startswith('Q-'):
                    require(auth is not None,'Atlas comparisons require authenticated owner/delegate approval')
                    require(values==r['proposal'] and source in r['links'],'Review the exact case and a listed source')
                elif k.startswith(('F-','S-')):
                    n=values['trial'];require(re.fullmatch('NCT[0-9]{8}',n) and n in r.get('allowed',[r['current'].get('Trial')]),'Select a listed comparator trial')
                    require(len(values['difference'])>=10 and len(values['uncertainty'])>=10,'State the difference and limitations')
            rid=name[:-5]+'-'+str(i+1)
            entry=dict(id=rid,key=k,action=action,state=state,previous=r['state'],reviewer=who,at=item['at'],applied=now,reason=reason,source=source,date=date,values=values,before=before,after=after,record=record,reverse=prev['id'] if action=='undo' else '',actor=os.getenv('GITHUB_ACTOR','local'),revision=os.getenv('GITHUB_SHA','local'))
            if auth:
                entry['authorization']=auth
                entry['reviewed_on']=auth['submitted'][:10]
            log['entries'].append(entry)
            if after:verified['records'].append(dict(review_id=rid,review_hash=digest(entry),program_id=pid,candidate=row[columns.index('Candidate / asset')],reviewer=who,reviewed_on=reviewed,rationale=reason,evidence=[dict(url=source,date=date,summary=reason)],before=before,after=after,applied_at=now))
        if auth:log.setdefault('authorizations',{})[name]=dict(auth,batch_hash=digest(b))
        else:log['batches'][name]=digest(b)
    if changed:
        # Reject attempts to alter the same program with stale field values.
        content=json.dumps(db,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
        atomic(INDEX,html[:mat.start(2)]+content+html[mat.end(2):]);verified['last_updated']=now;put(ledger,verified)
    put(LOG,log);print('Validated decisions',len(touched))
def build():
    m=read(DATA/'master.json');e=read(DATA/'evidence_center.json');log=history()
    require(not pending(log),'Run review_center.py apply first')
    rows=queues(m,e,log);last=latest(log)
    formal={x['id']:x for x in e['fite'] if not x['id'].startswith('S-')}
    for k,r in rows.items():
        if not k.startswith(('F-','S-')):continue
        if k.startswith('S-') and r['state']!='approved':continue
        fid=k[2:] if k.startswith('F-') else k
        v=r['proposal'];entry=last.get(k,{})
        n=v['trial'];study=e['studies'].get(n) or {'nct_id':n,'source':'https://clinicaltrials.gov/study/'+n}
        formal[fid]={'id':fid,'from':r['original'],'to':r['alternative'],**v,'decision':r['state'],'evidence':entry.get('source') or r['links'][0],'comparison':study}
    e['fite']=list(formal.values())
    for decision in ['approved','pending','deferred']:e['metrics'][decision]=sum(x['decision']==decision for x in e['fite'])
    m['metrics']['reviewed']=e['metrics']['curated']+e['metrics']['approved']
    put(DATA/'evidence_center.json',e);put(DATA/'master.json',m);put(LOG,log)
    put(DESK,dict(rows=list(rows.values()),head=digest(log),entries=log['entries'],updated=m['updated']))
    html=INDEX.read_text()
    mark='/* AD-UPGRADE-END */';require(html.count(mark)==1,'Missing site integration')
    src=(ROOT/'scripts/review_center.js').read_text()
    require('function pfHash(s)' in html,'URL integration changed')
    if '/* AD-REVIEW */' in html:
        a=html.index('/* AD-REVIEW */');html=html[:a]+html[html.index(mark,a):]
    atomic(INDEX,html.replace(mark,'/* AD-REVIEW */\n'+src+'\n'+mark))
    print('Review records',len(rows),'Decisions',len(log['entries']))
if __name__=='__main__':{'apply':apply,'build':build}[sys.argv[1]]()
