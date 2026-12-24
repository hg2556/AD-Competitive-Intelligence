"""Bounded Europe PMC screening. Store identifiers and topic labels, no article text."""
import datetime as dt,json,time,urllib.parse,urllib.request,re,xml.etree.ElementTree as ET
from pathlib import Path
from research import full,contextual,fetch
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
def pubmed_fallback(names):
    """Official NCBI metadata/abstract fallback; no full-text assumption."""
    base='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
    q='('+' OR '.join('"'+n+'"[Title/Abstract]' for n in names)+') AND Alzheimer*[Title/Abstract]'
    args=dict(db='pubmed',term=q,retmode='json',retmax=5,sort='pub date',tool='NeuroDrugAtlas',email='contact@neurodrugatlas.com')
    ids=json.loads(fetch(base+'esearch.fcgi?'+urllib.parse.urlencode(args),8))['esearchresult']['idlist']
    if not ids:return []
    if not all(str(i).isdigit() for i in ids):raise ValueError('Invalid PubMed IDs')
    root=ET.fromstring(fetch(base+'efetch.fcgi?'+urllib.parse.urlencode(dict(db='pubmed',id=','.join(ids),retmode='xml',tool='NeuroDrugAtlas',email='contact@neurodrugatlas.com')),10))
    out=[]
    for r in root.findall('.//PubmedArticle'):
        m=r.find('MedlineCitation');a=m.find('Article')
        if a is None:continue
        pub=a.find('ArticleDate')
        date=None
        if pub is not None:
            try:date=dt.date(int(pub.findtext('Year')),int(pub.findtext('Month')),int(pub.findtext('Day'))).isoformat()
            except (ValueError,TypeError):pass
        title=' '.join(a.find('ArticleTitle').itertext()) if a.find('ArticleTitle') is not None else ''
        abstract=' '.join(' '.join(x.itertext()) for x in a.findall('.//AbstractText'))
        out.append(dict(pmid=m.findtext('PMID'),title=title,abstractText=abstract,firstPublicationDate=date,metadata_provider='PubMed'))
    return out

def supplement(title):
    return bool(re.match(r'\s*(?:abstract supplement|conference abstracts?|meeting abstracts?)\s*[:.]?',title or '',re.I))

def paper_record(p,names,allow_full=True):
    pmid=str(p.get('pmid') or '')
    title=p.get('title') or ''
    abstract=p.get('abstractText') or ''
    if not pmid.isdigit() or not any(matches(n,title+' '+abstract) for n in names):return None
    mode='Abstract' if abstract else 'Title'
    pmc=p.get('pmcid') or ''
    oa=p.get('isOpenAccess')=='Y' and bool(re.fullmatch('PMC[0-9]+',pmc))
    provider=None;errors=[];body=''
    if oa and allow_full and not supplement(title):
        body,provider,errors=full(pmc,names,matches)
        if body:mode='Open text'
    if supplement(title):provider='Abstract supplement — individual article not established'
    context=contextual(abstract+' '+body,names,matches)
    labelset=sorted({v.split(' · ')[0] for v in context}|set(tags(title+' '+abstract+' '+body)).intersection({'Negative language','Correction notice'}))
    return dict(title=title[:250],date=p.get('firstPublicationDate'),source='https://pubmed.ncbi.nlm.nih.gov/'+pmid+'/',mode=mode,tags=labelset,context=context,provider=provider,errors=errors,pmc=pmc if body else None,oa_candidate=pmc if oa else None,metadata_provider=p.get('metadata_provider','Europe PMC'))

def lookup(item):
    rid,names=item
    query='('+' OR '.join('TITLE_ABS:"'+n+'"' for n in names)+') AND TITLE_ABS:Alzheimer* AND SRC:MED'
    path='search?'+urllib.parse.urlencode(dict(query=query,format='json',resultType='core',pageSize=5,sort='FIRST_PDATE_D desc'))
    try:papers=json.loads(request(path))['resultList']['result']
    except Exception:
        try:papers=pubmed_fallback(names)
        except Exception:return rid,None
    results={};attempts=0
    for p in papers:
        record=paper_record(p,names,attempts<2)
        if record:
            attempts+=bool(record['oa_candidate'] and attempts<2)
            results[str(p['pmid'])]=record
    return rid,results

def repair_one(item):
    rid,pmid,names=item
    try:
        path='search?'+urllib.parse.urlencode(dict(query='EXT_ID:'+pmid+' AND SRC:MED',format='json',resultType='core',pageSize=1))
        rows=json.loads(request(path))['resultList']['result']
        hit=next((p for p in rows if str(p.get('pmid'))==pmid),None)
        return rid,pmid,paper_record(hit,names) if hit else None
    except Exception:return rid,pmid,None

def due(old,day):
    try:
        elapsed=(day-dt.date.fromisoformat(old['attempt'])).days
        return elapsed>=(2 if old.get('failed') else 7)
    except (KeyError,TypeError,ValueError):return True

def collect(rows,day,offline):
    path=Path('data/atlas-literature-cache.json')
    db=json.loads(path.read_text()) if path.exists() else {}
    queue=[];repairs=[]
    for x in rows:
        n=terms(x['asset'])
        if not n:continue
        old=db.get(x['id'],{})
        # Preserve older identity data in internal cache; never present it against a different asset.
        if old.get('names')!=n:
            queue.append(('',0,x['id'],n));continue
        if due(old,day):
            queue.append((old.get('attempt',''),not x.get('baseline',False),x['id'],n))
        for pmid,p in old.get('papers',{}).items():
            if p.get('mode')=='Open text':continue
            if p.get('provider')=='Unavailable' or (p.get('oa_candidate') and not p.get('provider')) or supplement(p.get('title')) and not p.get('supplement_rechecked'):
                try:ready=(day-dt.date.fromisoformat(p.get('repair_attempt',''))).days>=2 or supplement(p.get('title')) and not p.get('supplement_rechecked')
                except ValueError:ready=True
                if ready:repairs.append((p.get('repair_attempt',''),x['id'],pmid,n))
    failed=[]
    if not offline:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for rid,found in pool.map(lookup,[(i,n) for _,_,i,n in sorted(queue)[:36]]):
                n=terms(next(x for x in rows if x['id']==rid)['asset'])
                old=db.get(rid,{})
                if old.get('names')!=n:
                    if old:db.setdefault('_identity_archive',{}).setdefault(rid,[]).append(old)
                    old=dict(names=n,papers={})
                if found is None:
                    failed.append(rid);db[rid]=dict(old,attempt=str(day),failed=True);continue
                prev=old.get('papers',{});papers={**prev,**found}
                for k,v in prev.items():
                    if k in found and v.get('mode')=='Open text' and found[k]['mode']!='Open text':papers[k]={**v,'cached':True}
                db[rid]=dict(old,names=n,day=str(day),attempt=str(day),failed=False,papers=papers)
            for rid,pmid,record in pool.map(repair_one,[(i,p,n) for _,i,p,n in sorted(repairs,key=lambda x:(not supplement(db[x[1]]['papers'][x[2]].get('title')),x[0]))[:16]]):
                old=db.get(rid,{}).get('papers',{}).get(pmid)
                if not old:continue
                if record and (record['mode']=='Open text' or old.get('mode')!='Open text'):
                    # Never replace useful abstract/metadata with less informative retry.
                    if record['mode']=='Title' and old.get('mode')=='Abstract':record={**old,'provider':record['provider'],'errors':record['errors']}
                    old.update(record)
                if record and supplement(record.get('title')):old['supplement_rechecked']=True
                old['repair_attempt']=str(day)
                old['repair_status']='open text recovered' if old.get('mode')=='Open text' else 'not recovered'
        tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(db,ensure_ascii=False));tmp.replace(path)
    # No historical identity, future-dated item, or archive may enter current scientific display.
    visible={}
    for x in rows:
        r=db.get(x['id'],{})
        if r.get('names')!=terms(x['asset']):continue
        visible[x['id']]={**r,'papers':{k:v for k,v in r.get('papers',{}).items() if not v.get('date') or v['date']<=str(day)}}
    return visible,failed
