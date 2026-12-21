'use strict';
const $=s=>document.getElementById(s), E=x=>String(x??'—').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),
 link=(u,t='Source ↗')=>/^https:\/\/[^\s]+$/i.test(u)?`<a href="${E(u)}" target="_blank" rel="noopener noreferrer">${E(t)}</a>`:'Source unavailable',
 opt=(v,t)=>`<option value="${E(v)}">${E(t)}</option>`,unique=x=>[...new Set(x.filter(Boolean))],
 box=(t,b)=>`<article><h3>${E(t)}</h3>${b}</article>`,fold=(t,b)=>`<details><summary>${E(t)}</summary>${b}</details>`,
 list=(xs,fn,empty='No linked records')=>xs.length?xs.map(fn).join(''):'<p>'+E(empty)+'</p>',
 show=x=>Array.isArray(x)?x.join(' · '):x&&typeof x==='object'?JSON.stringify(x):x||'Unknown',
 entry=x=>`<p>${E(x.date)} · ${E(x.title)} ${link(x.source)}</p>`,
 names=['Failure analysis','Family tree','Evidence','Trial design','Challenge','History','Market','Connections','Contribute','Weekly brief'],
 pathNames={tau:'Tau',amyloid:'Amyloid β',immune:'Neuroinflammation',apoe:'APOE',synapse:'Synaptic function',mitochondria:'Mitochondria',proteostasis:'Proteostasis',bbb:'Blood–brain barrier',insulin:'Insulin',neurons:'Neurodegeneration'},
 query=new URLSearchParams(location.search)
let d,r,others,notes,view=Number(query.get('view'))||0,archive
function jump(x,t=x.asset){return '<a href="?id='+encodeURIComponent(x.id)+'&view='+view+'">'+E(t)+'</a>'}
function annotation(x){return box(x.axis+' · '+x.stance,E(x.claim)+' '+link(x.reference)+'<br><small>'+E([x.date,x.author,'Reviewed by '+x.reviewer,'Disclosure '+x.conflict].join(' · '))+'</small>')}
function matrix(axes){return '<div class="grid">'+axes.map(a=>box(a,list(notes.filter(x=>x.axis===a),annotation,'Awaiting assessment')+candidate(a))).join('')+'</div>'}
function study(n){
 const t=d.trials[n]
 return box(n,link('https://clinicaltrials.gov/study/'+n,t.title||n)+['sponsor','status','reason','phase','actual_start','enrollment','endpoints','primary_completion','results'].map(k=>'<p><b>'+E(k.replaceAll('_',' '))+'</b>　'+E(show(k==='sponsor'?t.sponsor||t.company:t[k]))+'</p>').join(''))
}
function cases(){
 const hits=d.cases.filter(x=>r.paths.some(k=>x.groups.includes(k)))
 return fold('FITE in related mechanisms · '+hits.length,'Mechanism-level context. These cases may involve other drugs.'+list(hits,x=>box(x.earlier+' → '+x.alternative,
 '<b>Observation</b> '+E(x.observation)+'<p><b>Hypothesis</b> '+E(x.hypothesis)+'</p><p>'+E(x.difference)+'</p><p>Residual risk · '+E(x.risk)+'</p>'+link(x.old,'Earlier evidence')+' · '+link(x.new,'Alternative evidence'))))
}
function candidate(axis){
 const pattern=[/genetic|genom|variant|gwas/i,/patholog|autopsy|postmortem|post-mortem/i,/mice|mouse|rat model|preclinical/i,/penetrat|exposure|brain delivery|pharmacokinet/i,/engagement|occupancy/i,/biomarker|pet imaging|plasma|cerebrospinal/i,/efficacy|cognit|clinical outcome/i,/safety|adverse|tolerability/i,/inclusion|enrichment|eligibility/i,/presymptomatic|early stage|prodromal/i,/strategic|financing|sponsor decision/i][d.axes.indexOf(axis)]
 const xs=[...r.publications,...r.asset_mentions,...r.ids.map(n=>({date:d.trials[n].last_update,source:'https://clinicaltrials.gov/study/'+n,title:[d.trials[n].title,...(d.trials[n].endpoints||[]),d.trials[n].reason].join(' ')}))].filter(x=>pattern&&pattern.test(x.title))
 return xs.length?fold(xs.length+' keyword leads · ungraded',list(xs,entry)):''
}
const views=[
()=>{
 const stop=r.ids.filter(n=>/TERMINATED|WITHDRAWN|SUSPENDED/.test(d.trials[n].status))
 return box(r.assessment||'No classification',E(r.context)+' '+link(r.source)+'<p class="flag">A stopped trial alone cannot establish biological failure or discontinuation of an entire program.</p>')+
 cases()+fold('Stopped or suspended trials · '+stop.length,list(stop,study))+
 list(d.fite.filter(x=>[x.from,x.to].includes(r.asset)),x=>box(x.from+' → '+x.to+' · '+x.decision,E(x.difference)+' '+E(x.uncertainty)+' '+link(x.evidence)),'No matching supplemental FITE case')+
 fold('Candidate comparisons · unreviewed',list(d.pairs.filter(x=>[x.asset,x.alternative].includes(r.asset)),x=>box(x.asset+' / '+x.alternative,E(x.reason)+' '+link(x.source))))+
 '<button id="compare">Compare study designs</button>'+matrix(d.axes.slice(3,11))
},
()=>{
 const branches=d.rows.filter(x=>x.paths.includes($('path').value))
 const events=d.events[$('path').value]||[]
 return '<p>Branches group shared approaches. Dates refer to linked events. Only editorial records can establish lineage.</p>'+ 
 unique(branches.map(x=>x.modality)).sort().map(k=>'<div class="branch">'+fold(k,branches.filter(x=>x.modality===k).map(x=>'<p>'+jump(x)+' · '+E(x.moa)+' · '+E(x.stage)+'</p>'+list(d.reviews.filter(y=>y.id===x.id&&y.axis==='Lineage'&&y.stance==='Supports'),y=>jump(d.rows.find(z=>z.id===y.peer),'Predecessor')+annotation(y),'')).join(''))+'</div>').join('')+
 '<h3>Recorded milestones</h3>'+list([...events].sort((a,b)=>a[0]-b[0]),x=>box(x[0]+' · '+x[1],E(x[2])+' · '+E(x[5])+' '+link(x[6])))
},
()=>'<p>Editorial assessments require a reference and disclosure. Empty categories represent missing review. No inferred efficacy score.</p>'+matrix(d.axes.slice(0,8))+fold('Linked publications',list(r.publications||[],entry)),
()=>{
 const candidates=others.filter(x=>x.ids.length)
 return '<p>Compare linked studies directly. Multiple interventions may share one protocol. Verify populations, doses and endpoints before interpreting differences.</p><label>Comparator<select id="peer">'+candidates.map(x=>opt(x.id,x.asset+' · '+x.stage)).join('')+'</select></label><div id="design"></div>'
},
()=>{
 const leads=[...r.publications,...r.asset_mentions,...r.ids.map(n=>({title:[d.trials[n].title,d.trials[n].reason,d.trials[n].status].join(' '),source:'https://clinicaltrials.gov/study/'+n,date:d.trials[n].last_update}))]
 return cases()+'<div class="grid">'+['Supports','Challenges','Unresolved'].map(k=>box(k,list(notes.filter(x=>x.stance===k),annotation,'No editorial assessment'))).join('')+'</div>'+
 box('Potential counterevidence', 'Keyword screen of linked titles and registry text. Check full results for relevance and direction.'+list(leads.filter(x=>/negative|failed|lack of|no effect|not meet|futil|terminat|withdraw|suspend|retract|correction|adverse|no significant/i.test(x.title)),entry,'No keyword hits. Evidence may still conflict.'))+
 link('https://pubmed.ncbi.nlm.nih.gov/?term='+encodeURIComponent('"'+r.asset+'" AND (negative OR failed OR retraction OR correction OR safety)'),'Search PubMed for contrary findings')
},
()=>'<p>Snapshots begin at installation. Dates use UTC. Only observed changes are archived. Earlier entries retain the assessments available at capture.</p><input aria-label="As of date" type="date" id="asof" value="'+E(d.updated.slice(0,10))+'"><div id="past">Loading snapshots…</div>',
()=>{
 const inputs=['Eligible patients','Penetration %','Annual net price USD','Capacity in patients','Retained economics %','Share from existing therapies %','Annual other revenue USD','Cash USD','Monthly burn USD']
 return '<p>Illustrative annual scenario for '+E(r.company)+'. Replace every assumption with your estimates. Zero financial inputs mean unspecified. No probability weighting.</p>'+inputs.map((t,i)=>'<label>'+t+'<input type="number" id="v'+i+'" min="0" '+(t.includes('%')?'max="100"':'')+' value="'+[100000,10,20000,50000,80,50,0,0,0][i]+'"></label>').join('')+
 '<div id="math"></div>'+box('Potential competitors by shared mechanism',unique(others.filter(x=>x.paths.some(k=>r.paths.includes(k))&&x.company!==r.company).map(x=>x.company)).map(E).join(' · ')||'None identified')+
 fold('Company financial references',list(d.finance.filter(x=>x.company===r.company),x=>'<p>'+E(x.date)+' · '+E(x.ticker)+' '+link(x.source)+'</p>'))+
 fold('Transactions',list(d.deals.filter(x=>[x.buyer,x.seller].includes(r.company)),x=>entry({...x,title:[x.kind,x.asset,x.buyer,x.seller].join(' · ')})))
},
()=>{
 const related=(key,title)=>fold(title+' · '+show(r[key]),list(others.filter(x=>r[key]&&x[key]===r[key]),x=>'<p>'+jump(x)+' · '+E(x.company)+'</p>'))
 return '<p>Follow a connection to recenter the graph. Links reflect database associations only.</p>'+box(r.asset,['target','company','family','modality'].map(k=>'<div class="branch">'+related(k,k)+'</div>').join('')+r.paths.map(k=>'<div class="branch"><a href="/#atlas/therapies?path='+encodeURIComponent(k)+'">'+E(pathNames[k]||k)+'</a></div>').join('')+fold('Trials',list(r.ids,study))+fold('Publications',list(r.publications,entry))+fold('Company sources',list(r.asset_mentions,entry)))
},
()=>`<p>Send an evidence proposal for editorial review. ORCID links are self-reported until checked. Include only public information. Your email app will open for confirmation.</p><form id="submitNote"><label>Category<select name="axis">${d.axes.map(x=>opt(x,x)).join('')}</select></label><label>Direction<select name="stance"><option>Unresolved</option><option>Challenges</option><option>Supports</option></select></label><label>Predecessor for lineage<select name="peer">${opt('','None')+others.map(x=>opt(x.id,x.asset)).join('')}</select></label>${['author','ORCID','reference','conflict'].map(k=>'<label>'+k+'<input maxlength="160" name="'+k+'" '+(k==='ORCID'?'placeholder="Optional ORCID URL"':'required')+(k==='reference'?' type="url" pattern="https://.+"':'')+'></label>').join('')}<textarea name="claim" aria-label="Proposed interpretation" placeholder="Observation, limitations and proposed correction" required maxlength="600"></textarea><button>Prepare submission</button></form><div id="proposal"></div>`+fold('Editorial contributors',list(d.reviews,annotation)),
()=>'<p>Seven days through '+E(d.updated.slice(0,10))+'. Includes topics followed on the homepage. You can narrow the brief here without changing subscription settings.</p><label>Focus<select id="focus"><option value="selected">Selected program and company</option><option value="topics">Followed mechanisms</option><option value="all">All updates</option></select></label><button id="print">Print or save PDF</button><div id="brief"></div>'
]
function render(){
 if(!views[view])view=0
 const pairs=d.pairs.filter(x=>[x.asset,x.alternative].includes(r.asset)).flatMap(x=>[x.asset,x.alternative])
 const rank=x=>pairs.includes(x.asset)?0:x.family===r.family?1:2
 others=d.rows.filter(x=>x!==r).sort((a,b)=>rank(a)-rank(b))
 notes=d.reviews.filter(x=>x.id===r.id)
 history.replaceState(null,'','?id='+r.id+'&view='+view)
 $('menu').innerHTML=names.map((n,i)=>'<button aria-current="'+(i===view)+'">'+n+'</button>').join('')
 Array.from($('menu').children).forEach((b,i)=>b.onclick=()=>{view=i;render()})
 $('panel').innerHTML='<small>'+E(r.company)+'　/　'+E(r.stage)+'　·　'+link(r.source,'Check source')+'</small><h2>'+E(r.asset)+'</h2>'+E(r.moa)+'<p><a href="/drugs/'+encodeURIComponent(r.id)+'/">Program profile ↗</a></p>'
 if(view===1){
 $('panel').insertAdjacentHTML('beforeend','<label>Mechanism<select id="path">'+unique([...r.paths,...Object.keys(d.events)]).map(k=>opt(k,pathNames[k]||k)).join('')+'</select></label><div id="tree"></div>')
 $('path').onchange=()=>$('tree').innerHTML=views[1]();$('path').onchange();return
 }
 $('panel').insertAdjacentHTML('beforeend',views[view]())
 if(view===0)$('compare').onclick=()=>{view=3;render()}
 if(view===3){
 $('peer').onchange=()=>{
 const b=others.find(x=>x.id===$('peer').value)
 const ids=x=>x.ids.map(n=>opt(n,n)).join('')
 $('design').innerHTML='<div class="grid">'+[r,b].filter(Boolean).map((x,i)=>'<div><h3>'+E(x.asset)+'</h3><select aria-label="Study '+i+'" id="s'+i+'">'+ids(x)+'</select><div id="t'+i+'"></div></div>').join('')+'</div><p id="diff"></p>'
 function update(){
 const ns=[$('s0').value,$('s1')?.value]
 ns.forEach((n,i)=>{if($('t'+i))$('t'+i).innerHTML=n?study(n):'No linked trial'})
 if(ns.every(Boolean)){
 const [a,b]=ns.map(n=>d.trials[n])
 $('diff').textContent=ns[0]===ns[1]?'Same protocol on both sides.':'Differences where both fields are populated — '+(['phase','status','enrollment','endpoints','sponsor'].filter(k=>a[k]&&b[k]&&show(a[k])!==show(b[k])).join(', ')||'None detected')
 }}
 $('s0').onchange=update;if($('s1'))$('s1').onchange=update;update()
 };$('peer').onchange()
 }
 if(view===5)past()
 if(view===6)market()
 if(view===8)$('submitNote').onsubmit=e=>{
 e.preventDefault();const x=Object.fromEntries(new FormData(e.target));x.id=r.id
 const body=JSON.stringify(x,null,2)
 $('proposal').innerHTML='<pre>'+E(body)+'</pre><a href="mailto:research@neurodrugatlas.com?subject=Evidence%20'+encodeURIComponent(r.id)+'&body='+encodeURIComponent(body)+'">Open email draft</a>'
 }
 if(view===9){$('focus').onchange=brief;$('print').onclick=()=>window.print();brief()}
}
async function past(){
 try{archive??=await fetch('history.json',{cache:'no-store'}).then(x=>x.json())}catch{if($('past'))$('past').textContent='Archive unavailable';return}
 if(!$('asof'))return
 $('asof').onchange=()=>{
 const stamps=Object.keys(archive).sort().filter(t=>t.slice(0,10)<=$('asof').value&&Object.hasOwn(archive[t],r.id)).reverse()
 $('past').innerHTML=list(stamps,t=>{
 const x=archive[t][r.id]
 return x?box(t.slice(0,19)+' UTC',E([x.stage,x.status,x.assessment].join(' · '))+' '+link(x.source)+'<p>'+E(x.context)+'</p>'+E(show(x.studies))+x.guidance.map(y=>entry(y)+'<small>Extracted window · '+E(y.window)+'</small>').join('')+x.reviews.map(annotation).join('')):box(t,'Removed from snapshot')
 },'No captured record by this date.')
 };$('asof').onchange()
}
function market(){
 const fields=Array.from($('panel').querySelectorAll('input'))
 const usd=x=>x.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0})
 function update(){
 if(fields.some(x=>!x.value||!x.validity.valid)){$('math').textContent='Enter nonnegative numbers and percentages up to 100.';return}
 const [p,s,c,cap,k,h,o,cash,burn]=fields.map(x=>+x.value)
 $('math').innerHTML='<div class="grid">'+[.5,1,1.5].map((f,i)=>{
 const patients=Math.min(cap,Math.round(p*Math.min(100,s*f)/100)),net=patients*c*k/100
 return box(['Half uptake','Base','1.5× uptake'][i],patients.toLocaleString()+' treated · '+(p?100*patients/p:0).toFixed(2)+'% realized share<meter max="'+Math.max(1,p)+'" value="'+patients+'"></meter><p>Annual sales '+usd(patients*c)+'</p>Retained '+usd(net)+'<p>Displaced patients '+Math.round(patients*h/100)+'</p>'+(o?'Combined '+usd(net+o)+' · '+(100*net/(net+o)).toFixed(1)+'% from product':''))
 }).join('')+'</div>Failure scenario assumes zero product sales. '+(cash&&burn?'Simple runway '+(cash/burn).toFixed(1)+' months at unchanged burn.':'Runway requires cash and monthly burn.')
 }
 fields.forEach(x=>x.oninput=update);update()
}
async function brief(){
 let follow=[]
 try{follow=JSON.parse(localStorage.getItem('nda.discovery.1')).follow||[]}catch{}
 const focus=$('focus').value
 const subset=focus==='all'?d.rows:focus==='topics'?d.rows.filter(x=>x.paths.some(k=>follow.includes(k))):[r]
 const terms=unique(subset.flatMap(x=>[x.asset,x.company,...x.ids])).filter(t=>t.length>=3).map(t=>t.toLowerCase())
 const seen=new Set()
 const items=d.feed.filter(x=>{
 const days=(Date.parse(d.updated.slice(0,10))-Date.parse(x.date))/86400000
 return days>=0&&days<7&&(focus==='all'||terms.some(t=>(x.title+' '+x.extra).toLowerCase().includes(t)))
 }).sort((a,b)=>b.date.localeCompare(a.date)).filter(x=>{const k=x.source||x.title;if(seen.has(k))return false;seen.add(k);return true})
 $('brief').innerHTML='<div id="changes"></div><p>'+items.length+' source matches · Text matches may include related programs.</p>'+list(items,x=>box(x.kind,entry(x)+(x.kind==='Registry update'?'Check protocol status and endpoint changes before inferring clinical results.':x.kind==='Deal'?'Check how rights and retained economics changed.':'Check the original report against earlier guidance.')),'No matching records. Check topic settings and coverage.')+fold('Guidance to check',list(d.windows.filter(x=>subset.some(y=>y.company===x.company)),entry))+fold('Source gaps',list(d.gaps.filter(x=>subset.some(y=>y.company===x.company)),x=>'<p>'+E(x.company)+' · '+E(x.status)+'</p>'))
 const host=$('changes')
 try{
 archive??=await fetch('history.json',{cache:'no-store'}).then(x=>x.json())
 const active=new Set(subset.map(x=>x.id)),last={},changes=[]
 for(const t of Object.keys(archive).sort()){
 for(const [id,x] of Object.entries(archive[t])){
 if(!active.has(id))continue
 const old=last[id];last[id]=x
 if(!old||!x||Date.parse(d.updated)-Date.parse(t)>=7*86400000)continue
 for(const k of ['stage','status','assessment','reviews','studies']){
 if(JSON.stringify(old[k])===JSON.stringify(x[k]))continue
 changes.push({t,x,k,old})
 }}}
 host.innerHTML=fold('Observed changes this week · '+changes.length,list(changes.reverse(),({t,x,k,old})=>box(x.asset+' · '+k+' · '+t.slice(0,10),k==='reviews'?'Editorial assessment revised. Compare the History snapshots.':E(show(old[k]))+' → '+E(show(x[k]))+' '+link(x.source)),'No changes between available snapshots. First observations are excluded.'))
 }catch{host.textContent='Archive unavailable'}
}
fetch('model.json',{cache:'no-store'}).then(x=>x.json()).then(x=>{
 d=x;$('stamp').textContent=d.updated.slice(0,10)+' UTC'
 r=d.rows.find(x=>x.id===query.get('id'))||d.rows[0]
 $('find').oninput=()=>{
 const match=d.rows.filter(x=>[x.asset,x.target,x.company,x.id].join(' ').toLowerCase().includes($('find').value.toLowerCase()))
 $('drug').innerHTML=opt('','Select from '+match.length+' matches')+match.map(x=>opt(x.id,x.asset+' · '+x.company)).join('')
 $('drug').value=r.id
 }
 $('drug').onchange=()=>{if($('drug').value){r=d.rows.find(x=>x.id===$('drug').value);render()}}
 $('find').oninput();render()
}).catch(e=>{$('panel').textContent='Research data unavailable. Return home or retry later.';console.error(e)})
