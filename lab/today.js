(()=>{
const $=id=>document.getElementById(id),e=s=>String(s??'Unknown').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const link=(u,t)=>/^https:\/\/[^\s]+$/.test(u)?'<a target="_blank" rel="noopener noreferrer" href="'+e(u)+'">'+e(t)+' ↗</a>':''
const refs=xs=>xs.map((x,i)=>link(x,'Source '+(i+1))).join(' ')
const card=(title,b)=>'<article><h3>'+e(title)+'</h3>'+b+'</article>'
const group=(title,b)=>'<details><summary>'+e(title)+'</summary>'+b+'</details>'
const lab=(id,v=0)=>'<a href="/lab/?id='+encodeURIComponent(id)+'&view='+v+'">Open '+(v===3?'trial design':'program')+'</a>'
const each=(xs,f)=>xs.map(f).join('')||'<p>No matching records.</p>'
const tabs=['Changes','Computational FITE','Program evidence','Stopped studies','Candidate checks','Trial statistics']
const q=new URLSearchParams(location.search)
let d,page=0,view=q.has('id')?2:q.has('fite')?1:0
function article(x){
 let stats=x.statistics.map(t=>group(t.endpoint+' · '+t.time+(t.units?' · '+t.units:'')+(t.checked?' · checked '+t.checked:''),link('https://clinicaltrials.gov/study/'+t.n+'?tab=results','Registry results')+each(t.analyses,a=>'<p>'+e(a.groupIds)+' · '+e(a.paramType)+' '+e(a.paramValue)+' · CI '+e(a.ciLowerLimit)+' to '+e(a.ciUpperLimit)+' · p '+e(a.pValue)+'</p>'))).join('')
 return card(x.asset,'<small>'+e(x.grade)+' · '+e(x.target)+'</small><p>'+e(x.status)+'</p>'+lab(x.id)+
 (x.leads?.length?group('Potential registry matches · verify before linking',each(x.leads,z=>'<p>'+link('https://clinicaltrials.gov/study/'+z.n,z.n)+' '+e(z.title)+'</p>')):'')+x.flags.map(z=>'<p class="warning">'+e(z)+'</p>').join('')+
 group('Study evidence · '+x.observations.length,each(x.observations,t=>'<p>'+link(t.source,t.id)+e(t.status)+' · '+e(t.direct?'Intervention name matched':'Linked, check identity')+'<br>'+e(t.reason||'')+'</p>'))+
 group('Literature · '+x.papers.length+' · last search '+(x.checked||'unavailable'),each(x.papers,p=>'<p>'+link(p.source,p.title)+'<br><small>'+e(p.date)+' · '+e(p.mode)+' · '+e((p.context||p.tags).join(', '))+' '+(p.pmc?link('https://pmc.ncbi.nlm.nih.gov/articles/'+p.pmc+'/',p.provider||'Open article'):'')+(p.cached?' · retained from earlier scan':'')+'</small></p>'))+stats+
 x.assessments.map(a=>'<p>'+e(a.stance)+' · '+e(a.claim)+' '+link(a.reference,'Evidence')+'</p>').join(''))
}
function contrast(x){
 const a=d.cards[x.left],b=d.cards[x.right]
 return card(a.asset+' / '+b.asset,'<small>Computational design comparison · '+e(x.targets[0])+'</small><div class="grid">'+[x.before,x.after].map((t,i)=>'<div><h3>'+e(x.modalities[i])+'</h3>'+link(x.sources[i],x.design[i])+'<p>'+link(t.source,t.id)+e(t.status)+' · started '+e(t.start)+'</p>'+lab(i?x.right:x.left,3)+'</div>').join('')+'</div><p><b>Why the earlier trial stopped</b> · '+e(x.before.category)+'</p><p>'+e(x.before.reason)+'</p><p><b>What changed</b> · '+(x.contrast==='Endpoint design'?'Same modality. Registered endpoint categories changed from '+e(x.domains[0].join(', '))+' to '+e(x.domains[1].join(', '))+'. Differences can reflect trial phase. No molecular improvement is inferred.':'The later protocol uses '+e(x.modalities[1].toLowerCase())+' instead of '+e(x.modalities[0].toLowerCase())+' at the same normalized target.')+'</p><p class="warning">Start dates can overlap. The comparison does not establish biological failure, direct succession or superior efficacy.</p>'+group('Compare registered endpoints',[x.before,x.after].map(t=>'<p>'+e(t.id)+' · '+e(t.endpoints.join(' · ')||'Unavailable')+'</p>').join('')))
}
function statistics(x){
 return card(x.title,link('https://clinicaltrials.gov/study/'+x.n+'?tab=results',x.n)+' · '+e(x.interventions)+
 each(x.measures,m=>group(m.title+' · '+(m.time||'Time unspecified'),each(m.tests,t=>'<p><b>'+e(t.groups.join(' / '))+'</b><br>'+e(t.type)+' · '+e(t.estimate)+' · outcome units '+e(m.unit)+'<br>CI '+e(t.ci)+'% ['+e(t.lo)+', '+e(t.hi)+'] · p '+e(t.p)+'</p>'))))
}
function render(){
 const run=d.runs[Number($('run').value)],term=$('find').value.trim().toLowerCase()
 $('chooser').style.display=view===0?'inline-grid':'none'
 $('tabs').innerHTML=tabs.map((t,i)=>'<button aria-current="'+(view===i)+'">'+t+'</button>').join('')
 Array.from($('tabs').children).forEach((x,i)=>x.onclick=()=>{view=i;page=0;$('find').value='';render()})
 const priority={Editorial:0,Interpretation:1,Comparison:2,Results:3,Protocol:4,Literature:5}
 const sorted=[...run.changes].sort((a,b)=>priority[(a.new||a.old).kind]-priority[(b.new||b.old).kind])
 const items=[sorted,d.comparisons,Object.values(d.cards),d.history,d.queue,d.numeric][view]
 const filtered=items.filter(x=>view===1&&q.has('pair')&&term===q.get('pair').split(' / ')[0].toLowerCase()?d.cards[x.left].asset+' / '+d.cards[x.right].asset===q.get('pair'):view===2&&/^ad-\d+$/.test(term)?x.id.toLowerCase()===term:!term||JSON.stringify(x).toLowerCase().includes(term)||(view===1&&[x.left,x.right].some(k=>d.cards[k].asset.toLowerCase().includes(term))))
 const intro=[run.baseline?'This is the initial snapshot. Existing records are excluded from new findings.':run.changes.length?'Changes since the previous recorded UTC day. An addition can be an older paper newly indexed by the Atlas. Missing records may reflect source availability.':'No tracked changes in this build.',
 'These comparisons describe protocol differences. Curated cases and computational records are counted separately.',
 'Topics are text matches. Read the linked source to confirm the direction of an effect and the population studied.',
 'Registry records in the loaded dataset. A stopped study does not imply a failed target or an abandoned drug.',
 'Disposition of each incoming hypothesis. Eligible pairs are deduplicated and subject to publication controls.','Reported registry analyses across the loaded study inventory. These are study-level records. Confirm the arm order, scale, prespecification and multiplicity before interpretation.'][view]
 const fn=[x=>{const v=x.new||x.old;return card(v.title,'<small>'+e(v.kind)+' · '+e(x.action)+'</small>'+[x.old,x.new].map((a,i)=>a?'<p><b>'+(i?'Current':'Previous')+'</b> · '+e(a.value)+'</p>'+refs(a.links):'').join(''))},contrast,article,x=>card(x.title,link(x.source,x.id)+e(x.status)+' · '+e(x.linked?'Linked':'Unlinked')+'<p>'+e(x.reason||'No reason available')+'</p>'+e(x.interventions)),x=>card(x.earlier+' / '+x.later,e(x.finding)+'<p>'+e(x.targets?.join(' / '))+' · '+e(x.relationship)+'</p>'),statistics][view]
 $('changes').innerHTML='<h2>'+tabs[view]+' · '+filtered.length+'</h2><p>'+e(intro)+'</p>'+(view===0?'<p>Search failures in this run · '+run.failed.length+'</p>'+Object.keys(priority).map(k=>'<small>'+k+' '+sorted.filter(x=>(x.new||x.old).kind===k).length+'</small>').join(' · '):'')+each(filtered.slice(page*12,page*12+12),fn)
 $('pages').innerHTML='<button id="prev" '+(page?'':'disabled')+'>Previous</button> Page '+(page+1)+' of '+Math.max(1,Math.ceil(filtered.length/12))+' <button id="next" '+((page+1)*12>=filtered.length?'disabled':'')+'>Next</button>'
 for(const [i,k] of ['prev','next'].entries())$(k).onclick=()=>{page+=i?1:-1;render();$('changes').scrollIntoView()}
}
fetch('daily.json',{cache:'no-store'}).then(r=>r.json()).then(x=>{
 d=x;const latest=d.runs.at(-1),b=d.benchmark,w=d.weekly
 $('asof').textContent='Build '+d.stamp.slice(0,16).replace('T',' ')+' UTC · '+latest.programs+' programs'
 $('counts').innerHTML=[[latest.changes.filter(x=>x.action==='Added').length,'New records'],[latest.changes.filter(x=>x.action==='Changed'&&['Editorial','Interpretation'].includes(x.new.kind)).length,'Revised interpretations'],[latest.published,'Computational pairs'],[d.curated,'Curated cases']].map(([n,t])=>'<div><b>'+n+'</b>'+t+'</div>').join('')
 $('note').textContent=(d.held?'Computational publication on hold. ':'')+'Counts reflect the most recent build. Expanded endpoint and literature screening can surface older studies. Select an earlier run to inspect its changes.'
 $('methods').innerHTML='<p>Program screening runs on every build. Each week the first build records a summary. Literature is searched in rotating batches, with cached results retained.</p><p>Weekly snapshot '+e(w.stamp.slice(0,10))+' · '+w.screened+' screened · '+w.published+' computational pairs · '+(w.new??'baseline')+' new versus previous week.</p><p>Eligibility requires a shared mapped pathway, equivalent target labels, different modalities or different registered endpoint categories, linked intervention names and distinct dated protocols. Only recorded study designs are compared.</p><p>'+e(b.n?'Reference set '+b.n+' · precision '+(b.precision??'unavailable')+' · recall '+(b.recall??'unavailable'):'Independent benchmark pending. No validated accuracy estimate.')+'</p><a href="review-sample.json">Reviewer worksheet</a>'
 $('run').innerHTML=d.runs.map((v,i)=>'<option value="'+i+'">'+e(v.stamp.slice(0,19))+' UTC</option>').reverse().join('')
 $('methods').insertAdjacentHTML('afterbegin','<p>'+d.report.full+' full-text records · '+d.report.quantitative+' programs with statistics · '+d.report.same+' same-modality contrasts · '+d.report.secondary.leads+' possible registry links. Independent registry gate '+(d.report.registryGate?'available':'unavailable')+'.</p><p>Context labels describe matching sentences, including negation and animal studies. They do not verify outcomes. <a href="retrieval.json">Retrieval report</a></p>')
 $('find').value=q.get('id')||q.get('pair')?.split(' / ')[0]||''
 $('find').oninput=$('run').onchange=()=>{page=0;render()}
 render()
}).catch(err=>{$('note').textContent='Unable to display the current evidence snapshot.';console.error(err)})
})()
