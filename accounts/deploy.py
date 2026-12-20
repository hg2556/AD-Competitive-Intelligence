"""Only redeploy an existing, already bound Atlas service."""
import json,os,re,urllib.request
from pathlib import Path
account=os.environ['CLOUDFLARE_ACCOUNT_ID']
db=os.environ['ATLAS_DB_ID']
if not re.fullmatch('[0-9a-f]{32}',account) or not re.fullmatch('[0-9a-f-]{36}',db):raise SystemExit('Check resource IDs')
def get(path):
    req=urllib.request.Request('https://api.cloudflare.com/client/v4/accounts/'+account+'/'+path,headers={'Authorization':'Bearer '+os.environ['CLOUDFLARE_API_TOKEN']})
    with urllib.request.urlopen(req,timeout=15) as r:return json.load(r)['result']
name='atlas-accounts'
settings=get('workers/scripts/'+name+'/settings')
bindings={x['name']:x for x in settings['bindings']}
if bindings.get('DB',{}).get('id')!=db or get('d1/database/'+db)['name']!='atlas-members':raise SystemExit('Existing database binding mismatch')
needed=set('TURNSTILE_SITE_KEY TURNSTILE_SECRET OTP_SECRET ADMIN_EMAIL ADMIN_SECRET RESEND_KEY WEBHOOK_SECRET WEEKLY_ENABLED'.split())
if needed-set(bindings):raise SystemExit('Configure missing bindings first: '+str(needed-set(bindings)))
host='accounts.neurodrugatlas.com'
if not any(x['hostname']==host and x['service']==name for x in get('workers/domains')):raise SystemExit('Existing account domain required')
Path('wrangler.json').write_text(json.dumps(dict(name=name,main='worker.js',compatibility_date='2025-06-01',workers_dev=False,preview_urls=False,routes=[dict(pattern=host,custom_domain=True)],triggers=dict(crons=['*/15 * * * *']),d1_databases=[dict(binding='DB',database_name='atlas-members',database_id=db)])))
