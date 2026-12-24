"""Supplemental feeds. Keep disclosures, syndicated leads and direct newsroom counts separate."""
import json,re,html,time,os
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime
from ad_common import DATA,NOW,norm
EU='https://www.clinicaltrialsregister.eu/ctr-search/search?query=Alzheimer'
def get(url):
    with urlopen(Request(url,headers={'User-Agent':'ADTracker/1.0 public research'}),timeout=10) as f:
        data=f.read(4000001)
        if len(data)>4000000:raise ValueError('Oversize feed')
        return data.decode('utf-8','replace')
def europe(text):
    for block in text.split('EudraCT Number:</span>')[1:]:
        link=re.search(r'href="(/ctr-search/trial/([0-9-]+)/[A-Z]+)"',block)
        title=re.search(r'Full Title:</span>(.*?)</td>',block,re.S)
        if link and title:
            yield dict(registry='EudraCT',id=link[2],title=' '.join(html.unescape(re.sub('<[^>]+>',' ',title[1])).split()),source='https://www.clinicaltrialsregister.eu'+link[1],checked=NOW[:10])
def headlines(raw,company):
    if '<!ENTITY' in raw:raise ValueError('Invalid RSS')
    root=ET.fromstring(raw)
    if root.find('channel') is None:raise ValueError('RSS channel unavailable')
    for item in root.findall('./channel/item'):
        title=item.findtext('title') or ''
        link=item.findtext('link') or ''
        if not link.startswith('https://') or not re.search(r'alzheimer|dementia|amyloid|\btau\b',title,re.I):continue
        try:dt=parsedate_to_datetime(item.findtext('pubDate')).date()
        except Exception:continue
        if dt>date.today():continue
        yield dict(company='',query_company=company,title=title,date=str(dt),source=link,channel='Syndicated search • verify attribution',checked=NOW[:10])
def main():
    path=DATA/'master_feeds.json'
    old=json.loads(path.read_text()) if path.exists() else {}
    eu={x['id']:x for x in old.get('eu',[])}
    news={x['source']:x for x in old.get('news',[])}
    health=[]
    def run(label,func,target,key):
        try:
            rows=list(func())
            if label=='EU' and not rows:raise ValueError('No registry rows')
            target.update({x[key]:x for x in rows})
            health.append(dict(feed=label,items=len(rows),status='Checked'))
        except Exception as exc:
            health.append(dict(feed=label,status='Unavailable • '+str(exc)[:100]))
            print('::warning::Optional feed unavailable',label)
    run('EU',lambda:europe(get(EU)),eu,'id')
    gaps=json.loads((DATA/'evidence_center.json').read_text())['gaps']
    names=sorted({r['company'] for r in gaps})
    cursor=old.get('cursor',0)%max(1,len(names))
    batch=(names[cursor:]+names[:cursor])[:int(os.getenv('AD_FEED_LIMIT','36'))]
    for name in batch:
        url='https://news.google.com/rss/search?'+urlencode({'q':f'"{name}" (Alzheimer OR dementia OR amyloid OR tau) when:90d','hl':'en-US','gl':'US','ceid':'US:en'})
        run(name,lambda:headlines(get(url),name),news,'source')
        time.sleep(1)
    # Independent, rotating literature fallback for missed company feeds.
    # Match sponsor name in title/abstract and retain attribution as a lead.
    for name in batch[:8]:
        if not re.fullmatch(r"[\w .&'-]{3,80}",name):continue
        def literature():
            term='TITLE_ABS:"'+name+'" AND (TITLE_ABS:Alzheimer* OR TITLE_ABS:dementia) AND FIRST_PDATE:['+str(date.today()-__import__('datetime').timedelta(days=90))+' TO '+str(date.today())+']'
            raw=json.loads(get('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urlencode(dict(query=term,format='json',pageSize=10))))
            for hit in raw['resultList']['result']:
                if not str(hit.get('pmid','')).isdigit() or not hit.get('title'):continue
                day=date.fromisoformat(hit['firstPublicationDate'])
                if day<=date.today():
                    yield dict(company=name,title=hit['title'],source='https://pubmed.ncbi.nlm.nih.gov/'+str(hit['pmid'])+'/',date=str(day),checked=NOW[:10],channel='Publication • verify company mention')
        run('Literature / '+name,literature,news,'source')
        time.sleep(1)
    payload=dict(updated=NOW,cursor=cursor+len(batch),eu=list(eu.values()),news=sorted(news.values(),key=lambda x:x['date'],reverse=True)[:1500],health=health)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(payload));tmp.replace(path)
if __name__=='__main__':main()
