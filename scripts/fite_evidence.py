"""Bounded claim-level literature screening in the existing evidence verification service.
No article text stored; no automatic causal interpretation, clinical ranking or expert approval.
"""
import hashlib, html, json, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

API='https://www.ebi.ac.uk/europepmc/webservices/rest/'
FIELDS={'observed':'historical observation','hypothesis':'proposed explanation','difference':'design difference','later_result':'later result','uncertainty':'uncertainty'}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def load(path):
    if not path.exists():return {'schema':1,'records':{}}
    x=json.loads(path.read_text())
    if x.get('schema')!=1 or not isinstance(x.get('records'),dict):raise ValueError('Invalid FITE evidence snapshot')
    return x
def identifier(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme!='https':return None
    if p.netloc=='pubmed.ncbi.nlm.nih.gov' and re.fullmatch(r'/\d+/?',p.path):return 'PMID',p.path.strip('/')
    if p.netloc=='pmc.ncbi.nlm.nih.gov' and re.fullmatch(r'/articles/PMC\d+/?',p.path):return 'PMCID',p.path.strip('/').split('/')[-1]
    if p.netloc in ('doi.org','link.springer.com') and re.fullmatch(r'/(?:article/)?10\.\d{4,9}/[A-Za-z0-9._;/()-]+',p.path):return 'DOI',p.path.removeprefix('/article/').lstrip('/')
    return None
def fetch(url,limit=7000000):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'NeuroDrugAtlas scientific evidence screening'}),timeout=12) as r:
        if urllib.parse.urlsplit(r.geturl()).netloc!=urllib.parse.urlsplit(url).netloc:raise ValueError('Unexpected response location')
        raw=r.read(limit+1)
        if len(raw)>limit:raise ValueError('Response exceeds size limit')
        return raw
def normalized(s):return ' '.join(re.findall(r'[\w]+(?:[.−-]\d+)?',str(s).casefold()))
def open_xml(pmc):
    # Only after explicit OA confirmation. Keep the same article ID and XML validation.
    urls=[API+pmc+'/fullTextXML',
          'https://www.ebi.ac.uk/europepmc/webservices/rest/'+pmc+'/fullTextXML?format=xml',
          'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id='+pmc[3:]+'&retmode=xml']
    for i,u in enumerate(urls):
        try:
            if i==2:
                import time
                with _pace:
                    time.sleep(.4)
                    raw=fetch(u)
            else:raw=fetch(u)
            if b'<!ENTITY' in raw.upper():raise ValueError('XML entity rejected')
            root=ET.fromstring(raw)
            if root.tag=='pmc-articleset' and len(root.findall('article'))==1:root=root.find('article')
            if root.tag!='article':raise ValueError('Invalid document')
            return root
        except Exception as exc:
            if i==2 or getattr(exc,'code',0) in (401,403,429):raise
import threading
_pace=threading.Lock()
def document(url):
    id=identifier(url)
    if not id:return {'url':url,'status':'not a supported literature identifier'},[]
    kind,val=id
    q={'PMID':'EXT_ID:'+val+' AND SRC:MED','PMCID':'PMCID:'+val,'DOI':'DOI:"'+val+'"'}[kind]
    try:
        result=json.loads(fetch(API+'search?'+urllib.parse.urlencode(dict(query=q,format='json',resultType='core',pageSize=5))))
        rows=result['resultList']['result']
        matches=[r for r in rows if (str(r.get('pmid') or r.get('id'))==val and r.get('source')=='MED' if kind=='PMID' else str(r.get('pmcid'))==val if kind=='PMCID' else str(r.get('doi','')).casefold()==val.casefold())]
        if len(matches)!=1:return {'url':url,'status':'identifier unresolved or ambiguous'},[]
        r=matches[0];pmc=r.get('pmcid','')
        if str(r.get('isRetracted','')).upper()=='Y' or 'retract' in str(r.get('pubTypeList','')).lower():return {'url':url,'status':'retraction flagged'},[]
        if r.get('isOpenAccess')!='Y' or not re.fullmatch(r'PMC\d+',pmc):return {'url':url,'status':'open full text unavailable'},[]
        root=open_xml(pmc)
        ids=[(''.join(e.itertext())).strip() for e in root.findall('./front/article-meta/article-id') if e.get('pub-id-type') in ('pmc','pmcid','pmcaid')]
        if not any(x.removeprefix('PMC')==pmc[3:] for x in ids):raise ValueError('Article identifier mismatch')
        for tag in root.findall('./front/article-meta/article-id'):
            key=tag.get('pub-id-type')
            expected=r.get(key) if key in ('pmid','doi') else None
            if expected and str(expected).casefold()!=str(tag.text or '').strip().casefold():
                raise ValueError('Article metadata conflict')
        if root.get('article-type') in ('retraction','correction','expression-of-concern'):
            return {'url':url,'status':'correction or retraction review'},[]
        body=root.find('body')
        if body is None:raise ValueError('No article body')
        paragraphs=[]
        for i,sec in enumerate(body.iter('sec'),1):
            title=sec.find('title')
            label=' '.join(title.itertext()).strip() if title is not None else 'Section '+str(i)
            # Only direct paragraphs: never count references or nested sections twice.
            for j,p in enumerate(sec.findall('p'),1):
                content=' '.join(''.join(p.itertext()).split())
                if content:paragraphs.append((label[:100],p.get('id') or sec.get('id') or 'section '+str(i)+', paragraph '+str(j),content))
        if not paragraphs:raise ValueError('No extractable body paragraphs')
        return {'url':url,'status':'retrieved','pmcid':pmc,'open_text':'https://pmc.ncbi.nlm.nih.gov/articles/'+pmc+'/', 'body_sha256':digest(paragraphs),'paragraphs':len(paragraphs)},paragraphs
    except Exception as e:
        return {'url':url,'status':'retrieval failed','error':type(e).__name__+(' HTTP '+str(e.code) if getattr(e,'code',None) else '')},[]
STOP=set('the a an of to in for was were is are on by with from and or not also only no at as that this it be has have its their may could can did study trial patients participants'.split())
def matches(claim,docs,field):
    result=[]
    # Complete nontrivial sentences only; no broad keyword-based verification.
    for n,sentence in enumerate(re.split(r'(?<=[.!?])\s+(?=[A-Z])',claim),1):
        target=normalized(sentence);words=set(target.split())-STOP
        if len(words)<4:continue
        numbers=re.findall(r'(?<!\w)[−-]?\d+(?:\.\d+)?%?',sentence)
        for meta,paras in docs:
            if meta['status']!='retrieved':continue
            for section,locator,para in paras:
                sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z])',para)
                exact=any(' '.join(sentence.casefold().split()).rstrip('.')==' '.join(s.casefold().split()).rstrip('.') for s in sentences)
                overlap=len(words & set(normalized(para).split()))/len(words)
                # Numeric signs/values must agree for a candidate. Candidate is never verified.
                if exact or (len(words)>=5 and overlap>=.80 and all(re.search(r'(?<![\w.])'+re.escape(x)+r'(?![\w.])',para) for x in numbers)):
                    result.append(dict(field=field,sentence=n,status='exact sentence match' if exact else 'candidate passage (not verified)',source=meta['url'],section=section,locator=locator,passage_sha256=digest(para)))
                    break
    return result
def record(config,docs,previous):
    sources=[config.get(k) for k in ('earlier_source','later_source','extra_source') if config.get(k)]
    docs=[docs[u] for u in dict.fromkeys(sources)]
    claim_set={k:config.get(k,'') for k in FIELDS}
    outcomes=[]
    for field,claim in claim_set.items():
        # Historical + later results restricted to their cited primary source.
        selected=docs[:1] if field=='observed' else [d for d in docs if d[0]['url']==config.get('later_source')] if field=='later_result' else docs
        hits=matches(claim,selected,field)
        outcomes.extend(hits or [dict(field=field,status='no matching passage' if any(m['status']=='retrieved' for m,_ in selected) else 'full text unavailable')])
    metadata=[d[0] for d in docs]
    claim_hash=digest(claim_set)
    signature=digest([claim_hash,metadata,outcomes])
    changes=[]
    if previous:
        if previous.get('claim_sha256')!=claim_hash:changes.append('Recorded comparison wording changed; re-evaluate the interpretation.')
        old={m['url']:m for m in previous.get('sources',[])}
        for m in metadata:
            before=old.get(m['url'],{})
            if before.get('body_sha256') and m.get('body_sha256') and before['body_sha256']!=m['body_sha256']:changes.append('Source body changed: '+m['url'])
            elif before.get('status')!=m['status']:changes.append('Source access/check status changed: '+m['url'])
        if previous.get('claims')!=outcomes:changes.append('Claim-level passage screening changed; scientific direction not established.')
    return dict(claim_sha256=claim_hash,signature=signature,sources=metadata,claims=outcomes,changes=changes,initial=not bool(previous))
def public_record(snapshot,config,cid):
    if not config:return {'state':'comparison not in proposed review cohort'}
    r=snapshot.get('records',{}).get(cid)
    if not r or r.get('claim_sha256')!=digest({k:config.get(k,'') for k in FIELDS}):return {'state':'claim screening pending collection'}
    expected=list(dict.fromkeys(config[k] for k in ('earlier_source','later_source','extra_source') if config.get(k)))
    if [m['url'] for m in r.get('sources',[])]!=expected:return {'state':'source mapping changed; screening pending'}
    return dict(r,state='automated passage screening only',checked=snapshot.get('checked'))
def render(r):
    esc=lambda x:html.escape(str(x))
    rows=[]
    for c in r.get('claims',[]):
        rows.append('<li>'+esc(FIELDS.get(c['field'],c['field']))+' — '+esc(c['status'])+(' · '+esc(c.get('section',''))+' / '+esc(c.get('locator','')) if c.get('locator') else '')+'</li>')
    sources=[]
    for m in r.get('sources',[]):
        u=m.get('open_text',m['url'])
        sources.append('<li>'+('<a href="'+esc(u)+'">Source</a>' if u.startswith('https://') else 'Source')+' — '+esc(m['status'])+'</li>')
    leads=''.join('<li><a href="'+esc(x['source'])+'">'+esc(x['title'])+'</a> · '+esc(x.get('date',''))+' · '+esc(x.get('screening',{}).get('status','pending'))+'</li>' for x in r.get('literature_leads',[]))
    history=''.join('<li>'+esc(x['checked'])+' · '+esc('; '.join(x['changes']))+'</li>' for x in r.get('history',[]))
    extra=('<details><summary>Related literature leads (not verified)</summary><ul>'+leads+'</ul></details>' if leads else '')+('<details><summary>Evidence change history</summary><ul>'+history+'</ul></details>' if history else '')
    return '<h3>Full-text claim screening and evidence monitoring</h3><p>'+esc(r.get('state','Not collected'))+' · '+esc(r.get('checked','No collection date'))+'</p><ul>'+''.join(sources)+'</ul><ul>'+''.join(rows)+'</ul><p>'+esc('; '.join(r.get('changes',[])) or ('Initial observation; no previous comparison' if r.get('initial') else 'No detected change or no prior observations'))+'</p><p>Passage matches are not independent scientific verification or causal endorsement. Unavailable sources and claims remain unresolved.</p>'+extra
def literature_leads(config,feed):
    terms=[str(config.get(k,'')).split(';')[0].strip() for k in ('earlier','later')]
    terms=[t for t in terms if len(t)>=5 and not t.lower().startswith('no confirmed')]
    rows=[]
    for article in feed.get('articles',[]):
        title=str(article.get('title',''));pmid=str(article.get('pmid',''))
        if not pmid.isdigit() or not re.search(r'alzheimer|dementia',title,re.I):continue
        if not any(re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)',title,re.I) for t in terms):continue
        rows.append(dict(pmid=pmid,date=article.get('date'),source='https://pubmed.ncbi.nlm.nih.gov/'+pmid+'/',title=title))
    return sorted({r['pmid']:r for r in rows}.values(),key=lambda r:(str(r['date']),r['pmid']),reverse=True)[:30]
def import_observation():
    # Dated installation observation. Ignore if an operator collected newer or divergent history.
    dest=Path('data/fite_evidence.json')
    old=load(dest)
    snap=load(Path('config/fite_observation.json'))
    if not snap['records'] or snap['checked']<=old.get('checked',''):return
    cfg=json.loads(Path('config/therapy_comparisons.json').read_text())['records']
    if set(snap['records'])!={c['id'] for c in cfg} or set(old['records'])-set(snap['records']):return
    for c in cfg:
        k=c['id']
        if public_record(snap,c,k).get('state')!='automated passage screening only':return
        hist=snap['records'][k]['history']
        if any(v not in hist for v in old['records'].get(k,{}).get('history',[])):return
    temp=dest.with_suffix('.tmp')
    temp.write_text(json.dumps(snap,ensure_ascii=False,indent=2))
    temp.replace(dest)
    print('Loaded source-linked FITE observation',snap['checked'])
def main():
    path=Path('data/fite_evidence.json');prior=load(path)
    config=json.loads(Path('config/therapy_comparisons.json').read_text())['records']
    urls=list(dict.fromkeys(r[k] for r in config for k in ('earlier_source','later_source','extra_source') if r.get(k)))
    with ThreadPoolExecutor(max_workers=4) as pool:docs=dict(zip(urls,pool.map(document,urls)))
    records={r['id']:record(r,docs,prior['records'].get(r['id'])) for r in config}
    feed_path=Path('data/pubmed.json')
    feed=json.loads(feed_path.read_text()) if feed_path.exists() else {}
    more=list(dict.fromkeys(x['source'] for cfg in config for x in literature_leads(cfg,feed)[:2] if x['source'] not in docs))[:12]
    for u in more:docs[u]=document(u)
    for cfg in config:
        cid=cfg['id'];r=records[cid];old=prior['records'].get(cid,{})
        leads=literature_leads(cfg,feed)
        previous={v['pmid'] for v in old.get('literature_leads',[])}
        for lead in leads:
            if lead['source'] in docs:lead['screening']=docs[lead['source']][0]
        r['literature_leads']=leads
        if old and any(v['pmid'] not in previous for v in leads):
            r['changes'].append('New exact-name Alzheimer literature lead(s); review before changing scientific interpretation.')
        event=dict(checked=datetime.now(timezone.utc).isoformat(),changes=r['changes'])
        r['history']=(old.get('history',[])+([event] if r['changes'] else []))[-30:]

    # Do not overwrite a previous successful full-text source with a transient failure:
    # retain the last observation separately, but never count it as freshly retrieved.
    for cid,r in records.items():
        old=prior['records'].get(cid,{})
        last=dict(old.get('last_successful_sources',{}))
        for m in old.get('sources',[])+r['sources']:
            if m.get('status')=='retrieved':last[m['url']]=m
        r['last_successful_sources']={u:m for u,m in last.items() if any(s['url']==u for s in r['sources'])}
    docs={u:docs[u] for u in urls}
    stats={'related_leads_screened':len(more),'comparisons':len(records),'retrieved_articles':sum(m[0]['status']=='retrieved' for m in docs.values()),'retrieval_failures':sum(m[0]['status']=='retrieval failed' for m in docs.values()),'unsupported_or_unavailable':sum(m[0]['status'] not in ('retrieved','retrieval failed') for m in docs.values())}
    snapshot=dict(schema=1,checked=datetime.now(timezone.utc).isoformat(),records=records,health=stats)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(snapshot,indent=2,ensure_ascii=False)+'\n');tmp.replace(path)
    print('FITE full-text collection:',json.dumps(stats))
    if stats['retrieval_failures']:print('::warning::Some open-text requests failed; missing evidence is not verification. See FITE evidence source status.')
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write('\n### FITE full-text collection (not expert approval)\n\n'+ '\n'.join('- '+k.replace('_',' ')+': '+str(v) for k,v in stats.items())+'\n')
if __name__=='__main__':main()
