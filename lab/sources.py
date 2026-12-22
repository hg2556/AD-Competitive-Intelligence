"""Bounded Europe PMC screening. Store identifiers and topic labels, no article text."""
import datetime as dt,json,time,urllib.parse,urllib.request,re,xml.etree.ElementTree as ET
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
API='https://www.ebi.ac.uk/europepmc/webservices/rest/'
def request(path,limit=2500000):
    with urllib.request.urlopen(API+path,timeout=6) as resp:
        raw=resp.read(limit+1)
        if len(raw)>limit:raise ValueError('Size')
        return raw
def terms(asset):
    names=[asset.split(' (')[0]]+re.findall(r'\(([A-Za-z0-9-]{4,40})\)',asset)
    return [n for n in names if 4<=len(n)<=80 and re.fullmatch(r'[\w -]+',n) and n.lower() not in ('polypill','insulin','placebo','combination','unknown','undisclosed')]
def matches(name,text):
    return bool(re.search(r'(?<!\w)'+re.escape(name).replace(r'\-',r'[- ]?')+r'(?!\w)',text,re.I))
def tags(text):
    return [k for k,p in {'Target engagement':'target engagement|receptor occupancy','Biomarker':'biomarker|amyloid PET|tau PET|cerebrospinal','Clinical outcome':'CDR.SB|iADRS|cognitive decline|ADAS.cog','Safety':'adverse events?|safety|tolerability','Negative language':'did not meet|no significant|failed to|lack of efficacy|no benefit','Correction notice':'retraction|retracted|erratum|corrigendum'}.items() if re.search(p,text,re.I)]
def lookup(item):
    rid,names=item
    query='('+' OR '.join('TITLE_ABS:"'+n+'"' for n in names)+') AND TITLE_ABS:Alzheimer* AND SRC:MED'
    path='search?'+urllib.parse.urlencode(dict(query=query,format='json',resultType='core',pageSize=5,sort='FIRST_PDATE_D desc'))
    for attempt in range(2):
        try:
            papers=json.loads(request(path))['resultList']['result']
            break
        except Exception:
            if attempt:return rid,None
            time.sleep(1)
    results={}
    for p in papers:
        pmid=str(p.get('pmid',''))
        title=p.get('title') or ''
        abstract=p.get('abstractText') or ''
        if not pmid.isdigit() or not any(matches(n,title+' '+abstract) for n in names):continue
        text=title+' '+abstract
        mode='Abstract' if abstract else 'Title'
        pmc=p.get('pmcid') or ''
        if p.get('isOpenAccess')=='Y' and re.fullmatch('PMC[0-9]+',pmc) and not results:
            try:
                xml=ET.fromstring(request(pmc+'/fullTextXML',4000000))
                paragraphs=[' '.join(el.itertext()) for el in xml.findall('.//body//p')]
                selected=[z for z in paragraphs if any(matches(n,z) for n in names)]
                if selected:text+=' '+' '.join(selected);mode='Open text'
            except Exception:mode+=' · XML unavailable'
        results[pmid]=dict(title=title[:250],date=p.get('firstPublicationDate'),source='https://pubmed.ncbi.nlm.nih.gov/'+pmid+'/',mode=mode,tags=tags(text))
    return rid,results
def collect(rows,day,offline):
    path=Path('data/atlas-literature-cache.json')
    db=json.loads(path.read_text()) if path.exists() else {}
    queue=[]
    for x in rows:
        n=terms(x['asset'])
        if not n:continue
        old=db.get(x['id'],{})
        if old.get('names')!=n:db.pop(x['id'],None);old={}
        if old.get('day')!=str(day):queue.append((old.get('attempt',''),x['id'],n))
    queue=sorted(queue)
    failed=[]
    if not offline:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for rid,found in pool.map(lookup,[(i,n) for _,i,n in queue[:36]]):
                if found is None:
                    failed.append(rid)
                    db.setdefault(rid,dict(names=terms(next(x for x in rows if x['id']==rid)['asset']),papers={}))['attempt']=str(day)
                    continue
                prev=db.get(rid,{}).get('papers',{})
                papers={**prev,**found}
                ids=sorted(papers,key=lambda k:papers[k]['date'] or '',reverse=True)[:15]
                db[rid]=dict(names=terms(next(x for x in rows if x['id']==rid)['asset']),day=str(day),attempt=str(day),papers={k:papers[k] for k in ids})
        path.write_text(json.dumps(db,ensure_ascii=False))
    return db,failed
