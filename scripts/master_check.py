"""Offline PR and publication validation, plus optional post-deploy probe."""
from pathlib import Path
import json,sys,re,subprocess,time,urllib.request
R=Path(__file__).resolve().parents[1]
def check(ok,msg):
    if not ok:raise ValueError(msg)
def read(name):return json.loads((R/name).read_text())
def preflight():
    w=(R/'.github/workflows/update_pipeline.yml').read_text()
    paths=re.findall(r'scripts/[\w.-]+\.(?:py|js|sh)\b',w)
    paths+=['scripts/'+s for s in ['master_check.py','master_build.py','master_sources.py','master.js','master_outcomes.py','ad_common.py','platform.js','evidence_center.js']]
    paths+=['config/'+s+'.json' for s in 'company_sources companies unified_sources source_discovery pipeline_reviews company_classification_reviews news_backups scientific_context fite_candidates coverage_seed ownership_evidence master_events master_registry map_centers world_land'.split()]
    paths+=['tests/test_master.py','tests/test_evidence_upgrade.py','.github/workflows/validate_pull_request.yml','index.html']
    missing=[x for x in paths if not (R/x).is_file()]
    check(not missing,'Install missing files: '+str(missing))
    misplaced=[str(x.relative_to(R)) for dir in ['config','.github/workflows'] for x in (R/dir).rglob('*') if x.suffix in ['.py','.js','.sh']]
    check(not misplaced,'Incorrect folder: '+str(misplaced))
    for f in (R/'config').glob('*.json'):json.loads(f.read_text())
    for f in (R/'scripts').glob('*.py'):compile(f.read_text(),str(f),'exec')
    for f in (R/'scripts').glob('*.js'):subprocess.run(['node','--check',str(f)],check=True)
    import pipeline
    missing=[x['command'][0] for x in pipeline.STEPS if not (R/x['command'][0]).is_file()]
    missing+=[n for x in pipeline.STEPS for n in x['inputs'] if n.startswith('config/') and not (R/n).is_file() and n!='config/financial_overrides.json']
    check(not missing,'Pipeline files missing: '+str(missing))
    names=[x['name'] for x in pipeline.STEPS];check(len(names)==len(set(names)),'Duplicate pipeline step')
    services=[x['service'] for x in pipeline.STEPS]
    check(list(dict.fromkeys(services))==list(pipeline.SERVICES) and services==sorted(services,key=list(pipeline.SERVICES).index),'Services out of order')
    order=['master_check.py','pipeline.py plan',*('pipeline.py '+s for s in pipeline.SERVICES),'publish_checked.sh','deploy-pages@','master_check.py --probe','pipeline.py alert']
    pos=[w.index(x) for x in order];check(pos==sorted(pos),'Workflow order changed')
    for name in ['master_build.py','unified_db.py','launch.py','check_release.py','check_site.py']:
        check(any(name in ' '.join(x['command']) for x in pipeline.STEPS),'Pipeline step removed: '+name)
    check(isinstance(read('config/master_registry.json'),list) and isinstance(read('config/master_events.json'),list),'Expected lists for optional imports')
    print('Installation checks passed')
def built():
    d=read('data/master.json');m=d['metrics'];e=read('data/evidence_center.json')
    check(m['programs']==len(d['science'])>0 and m['ongoing']==len(set(d['active'])),'Homepage discrepancy')
    check(m['trials']==len(read('data/clinical_trials.json')['trials'])>0,'Registry discrepancy')
    check(m['organizations']==len(d['companies']) and m['events']==len(d['events']),'Stale homepage')
    check(m['reviewed']==e['metrics']['curated']+sum(x['decision']=='approved' for x in e['fite']),'FITE classification error')
    check((R/'index.html').read_text().count('/* AD-MASTER */')==1,'Dashboard missing or installed twice')
    for x in d['ci']:
        a,b,c=x['ci'];check(a<=b<=c,'Invalid confidence interval')
    if d['coverage'].get('regression'):print('::warning::Direct source coverage dropped')
    print('Verified',m)
def probe(base):
    stamp=read('data/master.json')['updated']
    for retry in range(5):
        try:
            url=base.rstrip('/')+'/'
            def remote(path):
                with urllib.request.urlopen(url+path+'?build='+str(time.time_ns()),timeout=20) as r:return r.read()
            if json.loads(remote('data/master.json'))['updated']==stamp and b'/* AD-MASTER */' in remote('index.html'):
                print('Published revision verified');return
        except Exception as ex:print(ex)
        time.sleep(12)
    raise RuntimeError('Deployment submitted, published snapshot could not be confirmed. Check Pages before retrying.')
if __name__=='__main__':
    if '--probe' in sys.argv:probe(sys.argv[-1])
    else:
        preflight()
        if '--built' in sys.argv:built()
