from ad_common import *
from email.utils import parsedate_to_datetime
from datetime import timedelta
cutoff=datetime.now(timezone.utc)-timedelta(days=7)
def recent(x):
    try:
        try: d=datetime.fromisoformat(str(x).replace('Z','+00:00'))
        except ValueError: d=parsedate_to_datetime(str(x))
        if d.tzinfo is None: d=d.replace(tzinfo=timezone.utc)
        return cutoff<=d<=datetime.now(timezone.utc)
    except Exception: return False
rows=[]
for file,key,kind,fields in [('company_news.json','articles','Company announcement',['published']),('deal_intelligence.json','records','Deal lead',['first_detected','date']),('pipeline_history.json','records','Curated change',['recorded_at']),('alerts.json','records','Screened alert',['first_detected','date'])]:
    for x in read(file,key):
        if kind=='Curated change' and x.get('event')=='Baseline observed': continue
        date=next((x.get(f) for f in fields if x.get(f)),None)
        if recent(date): rows.append(dict(id=uid(file,x.get('id'),date,x.get('title')),category=kind,date=date,title=x.get('title') or x.get('candidate'),source=x.get('source'),review_status=x.get('review_status','Review required'),detail=x))
write('weekly_digest.json',rows,source_health=HEALTH,window_start=cutoff.isoformat(),note='Rolling seven days; dates may represent detection rather than event occurrence; no notification delivery')
