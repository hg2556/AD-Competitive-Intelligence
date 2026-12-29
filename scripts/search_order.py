"""Patch the current global search in place without replacing curated records."""
def patch(h):
    if 'function adSortDate(' in h:return h
    changes=[
    ("let rows=d[key];", "let rows=d[key].slice().sort((a,b)=>adSortDate(b.date||b.published||b.filed||b.last_update)-adSortDate(a.date||a.published||a.filed||a.last_update));"),
    ("function pfIndex(){",r"""function adSortDate(value){
 const raw=String(value||'').trim();
 if(!raw)return 0;
 const partial=/^\d{4}(?:-\d{2})?$/.test(raw);
 const iso=partial?raw+(raw.length===4?'-01-01':'-01'):/^\d{4}-\d{2}-\d{2}(?:T|$)/.test(raw)?raw.slice(0,10):'';
 if(!iso&&!/^\d{4} [A-Za-z]{3,9}(?: \d{1,2})?$/.test(raw))return 0;
 const when=Date.parse(iso?iso+'T00:00:00Z':raw+' UTC');
 if(!Number.isFinite(when)||when>Date.now()||(iso&&new Date(when).toISOString().slice(0,10)!==iso))return 0;
 return when;
}
function pfIndex(){"""),
    ('const add=(type,id,title,sub,text,url,route,kind)=>','const add=(type,id,title,sub,text,url,route,kind,stamp)=>'),
    ("text:String(text||''),url,route,kind})","text:String(text||''),url,route,kind,when:adSortDate(stamp),stamp})"),
    ("pfArr(alias?.aliases).join(' '),r[15])","pfArr(alias?.aliases).join(' '),r[15],null,null,r[12])"),
    ("+r.id,'Trial monitor');","+r.id,'Trial monitor',null,r.updated);"),
    ("r[13],'FITE');","r[13],'FITE',null,r[16]);"),
    ("r[13],'Business development & licensing'));","r[13],'Business development & licensing',null,r[0]));"),
    ("r.source,'Business development & licensing','lead');","r.source,'Business development & licensing','lead',r.date);"),
    ("r.summary].join(' '),r.source,route);","r.summary].join(' '),r.source,route,null,r.date||r.published||r.filed);"),
    ("out.push({...best,members,text:", """const dated=best.when?best:[...members].sort((a,b)=>b.when-a.when)[0];
  out.push({...best,when:dated.when,stamp:dated.stamp,members,text:"""),
    ("b.score-a.score||a.r.title.localeCompare(b.r.title)","(b.r.when||0)-(a.r.when||0)||b.score-a.score||a.r.title.localeCompare(b.r.title)"),
    ("unique matching records. Use a category to narrow results.","unique matching records. Newest first · Undated or future dates last."),
    ('<small>${esc(r.sub)}</small>${pfTag(r.type',"""<small>${r.when&&!r.sub.includes(r.stamp)?esc(r.stamp)+' · ':''}${esc(r.sub)}</small>${pfTag(r.type""")]
    for a,b in changes:
        if h.count(a)!=1:raise ValueError('Global search changed, check integration point '+a[:55])
        h=h.replace(a,b)
    return h

def program_groups(h):
    """Sort the plain status wording into the filter groups the page already has."""
    for a,b in (('/in development|recruiting/.test(x)','/in development|recruiting|trial ongoing/.test(x)'),("/planned/.test(x))return 'Planned'","/planned|not started/.test(x))return 'Planned'")):
        if b in h:continue
        if h.count(a)!=1:raise ValueError('Program groups changed, check integration point '+a[:55])
        h=h.replace(a,b)
    return h

def canonical_search(h):
    """Use the same published event IDs as the unified feed; retain unmatched legacy records."""
    start=" const groups=new Map(),out=[],relations=new Map();"
    if h.count(start)!=1:raise ValueError('Search integration changed')
    h=h.replace(start,r""" const groups=new Map(),out=[],relations=new Map();
 const events=new Map(), filings=new Map(), byAccession=new Map(), eventById=new Map();
 const secAccession=url=>{const m=String(url||'').match(/\/edgar\/data\/\d+\/(\d{18})(?:\/|$)/i);return m?m[1].slice(0,10)+'-'+m[1].slice(10,12)+'-'+m[1].slice(12):'';};
 for(const f of (window.ndaCanonicalFeed?.filings||[])){filings.set(cimCanonical(f.source),f);filings.set(cimCanonical(f.detail_source),f);if(f.accession)byAccession.set(f.accession,f);}
 const eventRoutes={'Company':'Company news','Regulatory':'Regulatory intelligence','Financial':'Corporate filings','Deal':'Company news'};
 for(const ev of (window.ndaCanonicalFeed?.records||[])){
  eventById.set(ev.id,ev);
  for(const source of (ev.sources||[]))events.set(cimCanonical(source.url),ev);
  // Published stories must be searchable even when absent from optional legacy indexes.
  if(eventRoutes[ev.kind]&&ev.sources?.[0]?.url)add('Intelligence',ev.id,ev.title,ev.company||'',[ev.title,ev.company,(ev.companies||[]).join(' ')].join(' '),ev.sources[0].url,eventRoutes[ev.kind],null,ev.date);
 }
 // One event may be found under multiple source URLs, but legacy routes and source links remain members.
 for(const r of list){
  if(r.type!=='Intelligence')continue;
  const f=filings.get(cimCanonical(r.url))||byAccession.get(secAccession(r.url));
  if(f){r.title=f.title;r.text=[f.title,f.summary,f.implication,f.accession,f.company,r.text].join(' ');r.sub=[f.company,f.form,f.date,f.accession,f.evidence_state].join(' · ');r.filing=f;}
  const ev=events.get(cimCanonical(r.url))||eventById.get(f?.event_id);
  if(ev){
    r.eventId=ev.id;r.event=ev;
    r.text=[ev.title,ev.company,(ev.companies||[]).join(' '),r.title,ev.summary,ev.implication,ev.status_signal].join(' ');
    r.sub=[r.route,ev.company||'Attribution unresolved',ev.date,ev.tier].join(' · ');
  }else if(/news\.google\.com|syndicated search/i.test(r.url+' '+r.sub)){
    r.sub=[r.route,'Attribution unresolved · syndicated lead',r.stamp||''].join(' · ');
    r.text=r.title;
  }
 }""")
    h=h.replace("const key=parent+'|'+(related?'linked-announcement':pfNorm(r.title));","const key=r.eventId||r.filing?.accession||parent+'|'+(related?'linked-announcement':pfNorm(r.title));")
    h=h.replace("const dated=best.when?best:[...members].sort((a,b)=>b.when-a.when)[0];","""const dated=best.when?best:[...members].sort((a,b)=>b.when-a.when)[0];
  const ev=members.find(m=>m.event)?.event;
  if(ev){best.event=ev;best.title=ev.title;best.sub=[ev.company||'Attribution unresolved',ev.date,ev.tier].join(' · ');best.url=ev.sources?.[0]?.url||best.url;
    for(const s of ev.sources||[])if(!members.some(m=>cimCanonical(m.url)===cimCanonical(s.url)))members.push({title:s.title||ev.title,url:s.url,route:'Company news',sub:s.label,text:'',id:ev.id});}""")
    h=h.replace("['company','form','date','source','review_status']","['company','title','form','date','accession','summary','implication','source','review_status']")
    h=h.replace("let rows=d[key].slice().sort(", "let rows=(current==='Corporate filings'&&window.ndaCanonicalFeed?.filings?window.ndaCanonicalFeed.filings:current==='Company news'&&window.ndaCanonicalFeed?.records?([...window.ndaCanonicalFeed.records.filter(r=>r.kind==='Company').map(r=>({...r,published:r.date,source:r.sources[0].url,review_status:r.evidence_state||r.tier})),...d[key].filter(r=>!window.ndaCanonicalFeed.records.some(e=>e.sources.some(s=>cimCanonical(s.url)===cimCanonical(r.source))))]):d[key]).slice().sort(",1)
    h=h.replace("<p>${esc(r.text)}</p><p>","<p>${esc(r.event?.summary||r.filing?.summary||r.text)}</p>${r.event?.implication||r.filing?.implication?'<h3>Equity analyst implications</h3><p>'+esc(r.event?.implication||r.filing.implication)+'</p>':''}${r.event?.status_signal?'<p>'+esc(r.event.status_signal)+'</p>':''}<p>",1)
    h=h.replace("if(['Drug','Company','Mechanism'].includes(r.type)){pfOpenProfile(r.type,r.id);return}","if(r.type==='Company'){location.assign('/equity/?company='+encodeURIComponent(r.id));return}if(['Drug','Mechanism'].includes(r.type)){pfOpenProfile(r.type,r.id);return}")
    return h
