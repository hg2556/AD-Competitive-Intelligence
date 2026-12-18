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
