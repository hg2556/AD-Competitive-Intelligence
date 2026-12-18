(()=>{
const E=v=>esc(String(v??'—')), link=(u,label='Source')=>/^https:\/\//i.test(u||'')?'<a target="_blank" rel="noopener" href="'+E(u)+'">'+E(label)+' ↗</a>':'', card=(a,b,s)=>'<details><summary>'+E(a)+'<small>'+E(b)+'</small></summary>'+s+'</details>',tag=s=>'<span class=axpill>'+E(s)+'</span>';
let cache6;
async function data(){if(!cache6)cache6=fetch('./data/evidence_center.json',{cache:'no-store'}).then(x=>{if(!x.ok)throw Error(x.status);return x.json()}).catch(e=>{cache6=null;throw e});return cache6}
function study(t){
 if(!t?.nct_id)return '<p>Registry unavailable</p>';
 return '<div class=axbox>'+link(t.source,t.nct_id)+' · '+E(t.status)+' · '+E(t.phase)+' · '+E(t.posted)+'<p>'+E(t.title)+'</p>'+E(t.sponsor)+' · '+E(t.interventions)+(t.reason?'<div class=axwarn>'+E(t.reason)+'</div>':'')+(t.error?'<p>Direct check failed. Inspect source.</p>':'')+'<p>Primary measures · '+E(t.endpoints)+'</p></div>'
}
function show(rows,render,filters={}){
 const el=$('e6rows');el.innerHTML='<div class=axrow><input type=search id=e6q placeholder="Filter records" aria-label="Filter records"><select id=e6f aria-label="Evidence type"><option>All</option>'+Object.keys(filters).map(v=>'<option>'+E(v)+'</option>').join('')+'</select><button id=e6save>Export JSON</button></div><div id=e6list></div>';
 let filtered,limit=25;
 function draw(){const word=$('e6q').value.trim().toLowerCase(),fn=filters[$('e6f').value];filtered=rows.filter(r=>(!fn||fn(r))&&(!word||JSON.stringify(r).toLowerCase().includes(word)));$('e6list').innerHTML='<p>'+filtered.length+' records</p>'+filtered.slice(0,limit).map(render).join('')+(limit<filtered.length?'<button id=e6more>More results</button>':'');if($('e6more'))$('e6more').onclick=()=>{limit+=25;draw()}}
 $('e6q').oninput=$('e6f').onchange=()=>{limit=25;draw()};$('e6save').onclick=()=>pfDownload('evidence.json',new Blob([JSON.stringify(filtered,null,2)],{type:'application/json'}));draw()
}
const routes=[
['Pipeline','Scientific checks','Program decisions require separate review. A trial can remain open for follow-up after drug development stops.',d=>{
 show(d.science,r=>card(r.asset+' · '+r.company,r.priority+' • '+r.assessment,tag(r.stage)+' '+E(r.original_status)+'<p>'+E(r.flags)+'</p>'+link(r.curated_evidence,'Original evidence')+'<p>'+E(r.supplement)+' '+link(r.source)+'</p>'+r.trials.split(', ').map(n=>study(d.studies[n])).join('')+'<p>Candidate links · '+E(r.potential_links||'None')+'</p>'),{'Baseline only':r=>r.baseline,'Priority decisions':r=>r.priority.startsWith('1'),'Ongoing study linked':r=>d.metrics.confirmed_registry_links.includes(r.program),'Identity check':r=>r.flags.includes('identity')})
}],
['Pipeline','Trial associations','Possible links selected by asset name or code. Verify indication, sponsor and cohort before adding a study.',d=>show(d.links,r=>card(r.asset+' · '+r.trial,r.company+' · '+r.status+' · '+r.match,study(d.studies[r.trial])),{'Recruiting':r=>r.status==='RECRUITING','Completed':r=>r.status==='COMPLETED','Stopped':r=>['TERMINATED','WITHDRAWN'].includes(r.status)})],
['Mechanisms','FITE review','Parallel strategies are comparisons. These data do not establish that one developer solved a previous failure.',d=>{
 const m=d.metrics;$('e6summary').innerHTML='<div class=axbox>'+m.curated+' curated · '+m.pending+' proposed · '+m.approved+' newly reviewed · '+m.current_leads+' current screening rows · '+m.with_peer+' stored rows with a possible partner</div>';
 show(d.fite.filter(x=>x.decision!=='rejected'),r=>card(r.from+' → '+r.to,r.id+' · '+r.decision,link(r.evidence,'Original failure source')+'<p>'+E(r.difference)+'</p><div class=axwarn>'+E(r.uncertainty)+'</div>'+study(r.comparison)))
}],
['Companies','International reports','Annual 20-F and 40-F facts as filed. Currencies and reporting periods differ. No currency conversion or quarterly extrapolation.',d=>show([...d.annual].sort((a,b)=>b.end.localeCompare(a.end)),r=>card(r.company+' · '+r.end,r.currency+' · '+r.taxonomy+' · filed '+r.filed,link(r.url,r.form)+'<dl>'+Object.entries(r.metrics).map(([k,v])=>'<dt>'+E(k)+'</dt><dd>'+E(v.value.toLocaleString())+' '+E(r.currency)+' · '+E(v.start||'Period end')+'</dd>').join('')+'</dl>'))],
['Companies','Acquisition tracking','Completion evidence and later registry postings. A posting may concern an older study or use a product as a comparator.',d=>show(d.deals,r=>card(r.buyer+' · '+r.seller,r.kind+' · '+r.date+' · '+r.asset+' · '+r.stage,link(r.source,'Original deal')+'<p>Upfront or equity · '+E(r.upfront)+'<br>Contingent · '+E(r.contingent)+'<br>Announced ceiling · '+E(r.total)+'</p>'+(r.completion?link(r.completion.source,'Completion announcement '+r.completion.date):'No separate completion record')+'<h3>Later trial postings</h3>'+(r.updates.map(t=>'<p>'+link(t.source,t.id)+' '+E(t.date)+' · '+E(t.sponsor)+' · '+E(t.status)+'</p>').join('')||'No coded match')),{'Completion evidence':r=>r.completion,'With trial postings':r=>r.updates.length})],
['Intelligence','Issuer disclosures','SEC filing dates are separate from publication dates. Search matches can be incidental and do not count toward news retrieval.',d=>{
 const hits=new Map(d.filings.map(x=>[x.accession,x]));
 show(d.reports.map(r=>({...r,analysis:hits.get(r.accession)})),r=>card(r.company+' · '+r.form,r.date+' · '+(r.analysis?.match|| (r.analysis?'No selected term':'Link only')),link(r.source,r.accession)+'<p>'+E(r.analysis?.excerpt||'')+'</p>'+link(r.analysis?.link,r.analysis?.kind)),{'AD term detected':r=>r.analysis?.match,'6-K':r=>r.form==='6-K','8-K':r=>r.form==='8-K'})
}],
['Intelligence','Coverage history','Direct retrieval, relevant items and configuration measure different things. Alerts fire on three fewer successful sources or a drop in configured sources.',d=>{
 $('e6summary').innerHTML=d.history.slice().reverse().map(r=>'<div class=axbox><b>'+E(r.time.slice(0,16).replace('T',' '))+' UTC</b> · '+r.retrieved+' / '+r.total+' retrieved · '+r.relevant+' with keyword matches · '+r.configured+' configured<div class=axbar><i style="width:'+100*r.retrieved/r.total+'%"></i></div>'+(r.regression?'<div class=axwarn>Coverage declined · '+E(r.delta)+' net</div>':'')+'<p>Lost · '+E(r.lost?.join(', ')||'—')+'<br>Gained · '+E(r.gained?.join(', ')||'—')+'</p></div>').join('');
 show(d.gaps,r=>card(r.company,r.status+' · last success '+(r.last_success||'unavailable'),E(r.errors)+' '+link(r.source)),{'Recently lost':r=>r.recently_lost})
}]
];
for(const [group,name,help,fn] of routes){
 groups[group].push(name);tabs.push(name);v5routes[name]=async()=>{
 $('view').innerHTML='<section class=apx><h2>'+E(name)+'</h2><p>'+E(help)+'</p><div id=e6summary></div><div id=e6rows>Checking evidence…</div></section>';
 try{const d=await data();if(tab===name)fn(d)}catch(e){if(tab===name)$('e6rows').textContent='Source unavailable. Check the latest workflow.'}
 }
}
const prev=overview;
overview=function(){
 prev();const home=document.querySelector('#dh-root .dh-kpis');if(!home)return;
 data().then(d=>{
 if(!home.isConnected||$('e6strip'))return;
 const m=d.metrics,strip=document.createElement('div');strip.id='e6strip';strip.className='apx';
 strip.innerHTML='<div class=axrow>'+[['Scientific checks',m.confirmed_registry_links.length+' programs with ongoing trial links'],['Scientific checks',m.baseline+' baseline reviews'],['FITE review',m.pending+' proposed FITE pairs · '+m.approved+' approved additions'],['Coverage history',d.history.at(-1).retrieved+' news sources responding']].map(([route,t])=>'<button data-dest="'+route+'">'+E(t)+'</button>').join('')+'</div><p>Registry links include follow-up. Curated counts change after review. '+m.trials.toLocaleString()+' hosted studies, plus any browser-only records.</p>';
 strip.querySelectorAll('button').forEach(b=>b.onclick=()=>go(b.dataset.dest));home.after(strip)
 }).catch(()=>{})
};
const oldGuide=v5routes['User Guide'];
v5routes['User Guide']=()=>{oldGuide();const p=document.createElement('section');p.className='apx';p.innerHTML='<h3>Evidence review and source history</h3>'+routes.map(([,n,t])=>'<p><button data-dest="'+n+'">'+n+'</button> '+E(t)+'</p>').join('');p.querySelectorAll('button').forEach(b=>b.onclick=()=>go(b.dataset.dest));$('ug-root')?.append(p)};
})();
