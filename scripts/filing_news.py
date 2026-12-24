"""Supplement direct newsroom coverage with independently labelled EDGAR evidence."""
from ad_common import DATA, NOW, read, drugs, mentions, ncts, uid, write
from urllib.request import Request,urlopen
from urllib.parse import urljoin
from pathlib import Path
import time,os,re,json,html
from datetime import date
from html.parser import HTMLParser

class Text(HTMLParser):
    def __init__(self,b):
        super().__init__();self.blocks=[];self.links=[];self.hide=0;self.feed(b.decode('utf-8','replace'))
    def handle_starttag(self,t,a):
        if t in ('script','style','ix:hidden','ix:header'):self.hide+=1
        if t=='a':self.links.append(dict(a).get('href') or '')
    def handle_endtag(self,t):
        if t in ('script','style','ix:hidden','ix:header'):self.hide=max(0,self.hide-1)
    def handle_data(self,s):
        if not self.hide and s.strip():self.blocks.append(' '.join(s.split()))

def exhibit(doc,url):
    for u in doc.links:
        if re.fullmatch(r'[a-z0-9_.-]*99[_.dz-]?1[a-z0-9_.-]*\.html?',u,re.I):
            return urljoin(url,u)

def get(url):
    if not re.fullmatch(r'https://www.sec.gov/Archives/edgar/data/[0-9]+/[0-9]+/[a-zA-Z0-9_.-]+',url):raise ValueError('Invalid SEC URL')
    time.sleep(.45)
    with urlopen(Request(url,headers={'User-Agent':'ADIntelligenceResearch '+os.environ['SEC_EMAIL']}),timeout=10) as r:
        b=r.read(4000001)
        if len(b)>4000000:raise ValueError('Large filing')
        return b

def screening_excerpt(body,pos,before=100,after=240):
    """Context only, not a headline. Never split a word at either edge."""
    if pos<0:return ''
    start=max(0,pos-before);end=min(len(body),pos+after)
    if start and not body[start-1].isspace() and not body[start].isspace():
        while start<pos and not body[start].isspace():start+=1
    if end<len(body) and not body[end].isspace() and not body[end-1].isspace():
        while end>pos and not body[end-1].isspace():end-=1
    return ('… ' if start else '')+body[start:end].strip()+(' …' if end<len(body) else '')

def main(reader=get):
    old=read('filing_evidence.json');cached={r['accession']:r for r in old}
    news=json.loads((DATA/'company_news.json').read_text())
    gaps={r['company'] for r in news['source_status'] if not r['items_retrieved']}
    keys=['Alzheimer','Alzheimer’s','Alzheimer\'s','VY7523','VY1706','lecanemab','donanemab','gantenerumab','aducanumab','solanezumab','amyloid beta','tau PET']
    keys+=[x['Candidate / asset'] for x in drugs() if re.fullmatch('[A-Za-z]{2,8}[- ]?[0-9]{3,8}',x['Candidate / asset'])]
    eligible=[];fail=[];budget=42;start=time.monotonic()
    for r in read('company_financials.json'):
        if r.get('source_status')!='retrieved' or r.get('checked_at','')[:10]!=NOW[:10]:continue
        forms=[f for f in r.get('current_reports',[]) if f['form']=='6-K' or any(i in f['items'] for i in ('8.01','7.01','2.02','1.01','2.01','2.05','2.03','3.01','3.02','5.02'))]
        for i,f in enumerate(forms):eligible.append((r['company'] not in gaps,i,f['date'],r['company'],f))
    for _,_,_,name,f in sorted(eligible,key=lambda x:(x[0],x[1],-int(x[2].replace('-','')))):
        if budget<=0 or time.monotonic()-start>300:break
        acc=f['accession']
        if acc in cached and cached[acc].get('extraction_version') in (2,3):continue
        try:
            budget-=1
            doc=Text(reader(f['source']));link=exhibit(doc,f['source']);source=f['source']
            if link and budget>0:
                budget-=1
                doc=Text(reader(link));source=link
            body=' '.join(doc.blocks)
            if len(body)<180:raise ValueError('No filing text')
            hit=next((k for k in keys if mentions(body,k)),None)
            pos=body.lower().find(hit.lower()) if hit else 0
            headline=next((b for b in doc.blocks[:60] if 40<=len(b)<=240 and re.search(r'announces|reports|provides|release|results|agreement|initiates|completes',b,re.I) and not re.search(r'forward.looking|press release dated|exhibit 99',b,re.I)), '') if source!=f['source'] else ''
            cached[acc]=dict(f,extraction_version=3,headline=headline,company=name,link=source,match=hit,excerpt=screening_excerpt(body,pos) if hit else '',checked=NOW,kind='Exhibit 99.1' if link and source==link else 'Filing text',date_basis='SEC filing date',review_status='Screening only')
        except Exception as e:
            fail.append(dict(company=name,accession=acc,error=str(e)[:130]))
            if getattr(e,'code',0) in (403,429):break
    rows=sorted(cached.values(),key=lambda r:r['date'],reverse=True)
    write('filing_evidence.json',rows,errors=fail,note='Issuer filings separate from direct news. AD terms are screening signals only.')
    print('SEC documents',len(rows),'AD keyword hits',sum(bool(x['match']) for x in rows),'errors',len(fail))
if __name__=='__main__':main()
