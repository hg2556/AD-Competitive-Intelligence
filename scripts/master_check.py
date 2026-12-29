"""Offline PR and publication validation, plus optional post-deploy probe."""
from pathlib import Path
import argparse, hashlib, json, os, sys, re, subprocess, time, urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlencode
R=Path(__file__).resolve().parents[1]
def check(ok,msg):
    if not ok:raise ValueError(msg)
def read(name):return json.loads((R/name).read_text())
def preflight():
    w=(R/'.github/workflows/update_pipeline.yml').read_text()
    paths=re.findall(r'scripts/[\w.-]+\.(?:py|js|sh)\b',w)
    paths+=['scripts/'+s for s in ['master_check.py','master_build.py','master_sources.py','master.js','master_outcomes.py','ad_common.py','platform.js','evidence_center.js']]
    paths+=['config/'+s+'.json' for s in 'company_sources companies program_corrections entity_aliases unified_sources source_discovery pipeline_reviews company_classification_reviews news_backups scientific_context fite_candidates coverage_seed ownership_evidence master_events master_registry map_centers world_land'.split()]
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
# The receipt is part of the checksummed Pages artifact, not an independent data source.
LIVE = 'https://neurodrugatlas.com/'
METRICS = ('data/master.json', 'data/home.json', 'data/pipeline_health.json', 'data/release-quality.json')
DELAYS = (0, 5, 10, 20, 35, 60, 90, 120)

class ReleaseTag(HTMLParser):
    def __init__(self, html):
        super().__init__(); self.ids=[]; self.feed(html)
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='meta' and a.get('name','').lower()=='atlas-release':self.ids.append(a.get('content'))

def digest(raw):return hashlib.sha256(raw).hexdigest()
def stamp_release(site):
    site=Path(site)
    run=os.getenv('GITHUB_RUN_ID','local')
    attempt=os.getenv('GITHUB_RUN_ATTEMPT','1')
    revision=os.getenv('AD_BASE',os.getenv('GITHUB_SHA','local'))
    check(run=='local' or re.fullmatch(r'[0-9]+',run),'Invalid run identity')
    check(re.fullmatch(r'[1-9][0-9]*',attempt),'Invalid attempt')
    check(revision=='local' or re.fullmatch(r'[0-9a-f]{40}',revision),'Invalid source revision')
    release=run+'-'+attempt
    if run=='local':release+='-'+digest((site/'data/master.json').read_bytes())[:16]
    receipt=dict(schema=1,release_id=release,run_id=run,run_attempt=attempt,
                 source_revision=revision,built_at=datetime.now(timezone.utc).isoformat())
    html=(site/'index.html').read_text()
    check(not ReleaseTag(html).ids and html.count('</head>')==1,'Homepage receipt insertion failed')
    (site/'index.html').write_text(html.replace('</head>','<meta name="atlas-release" content="'+release+'"></head>',1))
    (site/'deployment.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt

def local_release(site, expected_run=None, expected_attempt=None):
    site=Path(site)
    manifest=(site/'manifest.json').read_bytes()
    files=json.loads(manifest)
    for path in ('deployment.json','index.html',*METRICS):
        check(path in files and digest((site/path).read_bytes())==files[path], 'Release integrity error: '+path)
    receipt=json.loads((site/'deployment.json').read_bytes())
    check(receipt.get('schema')==1,'Unsupported release receipt')
    check(ReleaseTag((site/'index.html').read_text()).ids==[receipt['release_id']],'Invalid homepage release identity')
    if expected_run is not None:
        check(receipt['run_id']==str(expected_run) and receipt['run_attempt']==str(expected_attempt),'Artifact run/attempt mismatch')
        check(receipt['release_id']==str(expected_run)+'-'+str(expected_attempt),'Invalid release identity')
        runs=json.loads((site/'data/pipeline_health.json').read_bytes()).get('runs',[])
        check(runs and str(runs[0]['id'])==str(expected_run),'Artifact pipeline health run mismatch')
    return receipt, manifest, files

class ProbeIssue(Exception):
    def __init__(self,status,detail):
        self.status=status; super().__init__(detail)

class SameOrigin(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        p=urlsplit(newurl)
        if p.scheme!='https' or p.netloc!='neurodrugatlas.com':
            raise ProbeIssue('unconfirmed','Unexpected redirect outside the public origin')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def remote(base,path,nonce):
    url=base+path+'?'+urlencode({'atlas_verify':nonce})
    req=urllib.request.Request(url,headers={'Cache-Control':'no-cache, max-age=0','Pragma':'no-cache',
                                          'Accept-Encoding':'identity','User-Agent':'NeuroDrugAtlas release verification'})
    with urllib.request.build_opener(SameOrigin()).open(req,timeout=12) as r:
        raw=r.read(32*1024*1024+1)
        check(len(raw)<=32*1024*1024,'Remote file too large: '+path)
        return raw

def verify_once(base, receipt, manifest, files, nonce, fetch=remote):
    def get(path):
        try:return fetch(base,path,nonce)
        except ProbeIssue:raise
        except Exception as ex:raise ProbeIssue('unconfirmed',path+': '+type(ex).__name__+' '+str(ex)[:100]) from ex
    # Old/cached or superseded receipt is not evidence of an invalid deployment.
    raw_receipt=get('deployment.json')
    try:actual=json.loads(raw_receipt)
    except (ValueError,TypeError) as ex:raise ProbeIssue('unconfirmed','Release receipt is not valid JSON') from ex
    if actual!=receipt:
        raise ProbeIssue('pending','Expected '+receipt['release_id']+'; received '+str(actual.get('release_id','unknown') if isinstance(actual,dict) else 'unknown')[:80])
    if digest(raw_receipt)!=files['deployment.json']:
        raise ProbeIssue('integrity_mismatch','Receipt byte checksum differs')
    if get('manifest.json')!=manifest:
        raise ProbeIssue('integrity_mismatch','Published manifest differs from expected artifact')
    # HTML transforms can change bytes; the explicit semantic tag survives minification.
    html=get('').decode('utf8',errors='replace')
    if ReleaseTag(html).ids!=[receipt['release_id']]:
        raise ProbeIssue('integrity_mismatch','Homepage release identity differs')
    for path in METRICS:
        if digest(get(path))!=files[path]:
            raise ProbeIssue('integrity_mismatch',path+' SHA256 differs')
    return 'verified'

def probe(base, site=Path('site'), expected_run=None, expected_attempt=None,
          delays=DELAYS, fetch=remote, sleep=time.sleep):
    check(base.rstrip('/')+'/'==LIVE,'Use the canonical public HTTPS domain')
    receipt,manifest,files=local_release(site,expected_run,expected_attempt)
    summary=[]; started=time.monotonic()
    for i,delay in enumerate(delays,1):
        if i>1 and time.monotonic()-started+delay>480:break
        sleep(delay)
        try:
            verify_once(LIVE,receipt,manifest,files,receipt['release_id']+'-'+str(time.time_ns()),fetch)
            status='verified'; detail='Exact artifact receipt, manifest, homepage and four critical datasets verified'
        except ProbeIssue as ex:status=ex.status;detail=str(ex)
        line=f'Attempt {i}/{len(delays)}: {status}: {detail}'
        print(line,flush=True);summary.append(line)
        if status=='verified':break
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as h:
            h.write('\n### Public deployment verification\n- Release: '+receipt['release_id']+'\n- Result: **'+status+'**\n- Manifest SHA256: '+digest(manifest)+'\n')
            for line in summary:h.write('- '+line.replace('\n',' ')+'\n')
    if status!='verified':
        raise RuntimeError('Publication '+status+' after bounded checks. Use verification-only mode before another collection; inspect Pages and cache. '+detail)
    return True

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe')
    parser.add_argument('--site-dir',type=Path,default=Path('site'))
    parser.add_argument('--expected-run',default=os.getenv('GITHUB_RUN_ID'))
    parser.add_argument('--expected-attempt',default=os.getenv('GITHUB_RUN_ATTEMPT'))
    parser.add_argument('--built',action='store_true')
    parser.add_argument('--check-release',action='store_true')
    args=parser.parse_args()
    if args.probe:probe(args.probe,args.site_dir,args.expected_run,args.expected_attempt)
    elif args.check_release:
        receipt,_,_=local_release(args.site_dir,args.expected_run,args.expected_attempt)
        print('Local release verified:',receipt['release_id'])
    else:
        preflight()
        if args.built:built()
