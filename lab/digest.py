"""Public feed adapter. Existing subscriber settings control delivery."""
import datetime as dt,urllib.parse,json
from pathlib import Path
def append(ledger,day,cards,pairs):
    file=Path('site/data/briefing.json')
    feed=json.loads(file.read_text())
    seen={x['source'] for x in feed['records']}
    extra=[]
    for run in reversed(ledger['runs']):
        if (day-dt.date.fromisoformat(run['stamp'][:10])).days>8:break
        for delta in run['changes']:
            x=delta.get('new')
            if not x:continue
            kind=x['kind']
            if kind not in ['Comparison','Literature','Results','Editorial','Interpretation']:continue
            if kind=='Interpretation' and not delta.get('old'):continue
            if kind=='Comparison':
                if not any(x['links'][:2]==[p['before']['source'],p['after']['source']] for p in pairs.values()):continue
                label='Computational comparison'
                q={'fite':'1','pair':x['title']}
            else:
                ids=[k for k,c in cards.items() if c['asset']==x['title']]
                if len(ids)!=1:continue
                label={'Literature':'Newly indexed paper','Results':'Registry statistics','Editorial':'Editorial record','Interpretation':'Revised screening signal'}[kind]
                q={'id':ids[0]}
            title=label+' · '+x['title']+' · '+x['value'][:145]
            source='https://neurodrugatlas.com/lab/today.html?'+urllib.parse.urlencode(dict(q,day=run['stamp'][:10]))
            if source in seen:continue
            seen.add(source)
            extra.append(dict(date=run['stamp'][:10],title=title,kind={'Comparison':'FITE review','Results':'Registry update','Literature':'Publication'}.get(kind,'Research update'),source=source,extra=x['title'],types=['Drug'],families=[],stages=[],states=[],listings=[],labDaily=True))
    feed['records'].extend(extra)
    file.write_text(json.dumps(feed,ensure_ascii=False))
    return len(extra)
