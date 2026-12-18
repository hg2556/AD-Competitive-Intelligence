from ad_common import *
from html.parser import HTMLParser
class Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self,t,a):
        if t in ('script','style'): self.skip+=1
    def handle_endtag(self,t):
        if t in ('script','style') and self.skip: self.skip-=1
    def handle_data(self,d):
        if not self.skip and d.strip(): self.parts.append(' '.join(d.split()))
old={r['id']:r for r in read('company_pipeline_monitor.json')}; rows=[]; errors=[]
for c in (read('source_directory.json',required=True) if (DATA/'source_directory.json').exists() else config('company_sources.json',[])):
    name=c['company']; url=c.get('pipeline_url'); key=uid(name,url); prev=old.get(key,{})
    if not url:
        rows.append(dict(id=key,company=name,source=None,status='Verified pipeline URL needed')); continue
    try:
        parser=Text(); parser.feed(fetch(url).decode('utf-8',errors='replace')); txt='\n'.join(parser.parts)
        if len(txt)<200: raise ValueError('Insufficient page text; JavaScript or access restriction possible')
        digest=uid(txt); terms=c.get('keywords',[]) or ['Alzheimer']; hits=[line[:400] for line in parser.parts if any(mentions(line,k) for k in terms)][:30]
        rows.append(dict(id=key,company=name,source=url,status='Page checked; manual interpretation required',checked_at=NOW,content_hash=digest,changed_since_previous=bool(prev.get('content_hash') and prev['content_hash']!=digest),keyword_excerpts=hits)); time.sleep(.5)
    except Exception as e:
        errors.append(dict(company=name,error=str(e))); rows.append(dict(prev,id=key,company=name,source=url,status='Fetch failed; prior data retained',attempted_at=NOW))
write('company_pipeline_monitor.json',rows,errors=errors,note='Only explicitly configured official pipeline_url fields are fetched; page changes may be unrelated to AD')
