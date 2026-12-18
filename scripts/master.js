;(()=>{
'use strict';
const E=x=>esc(String(x??'—')),btn=(t,k)=>'<button data-pick="'+E(k)+'">'+E(t)+'</button>',src=(s,t='Source ↗')=>/^https:\/\//i.test(s||'')?'<a href="'+E(s)+'" target="_blank" rel="noopener noreferrer">'+E(t)+'</a>':'';
let dataset,promise;
function read(){return promise??=fetch('./data/master.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>dataset=d).catch(e=>{promise=null;throw e})}
const style=document.createElement('style');style.textContent=`
#mx .mxgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:14px}
#mx .mxchart{border:1px solid #d9e5e8;background:white;padding:15px;border-radius:14px;margin:8px 0}
#mx .mxbar{display:block;text-align:left;width:100%;padding:8px;margin:4px 0;border:0;background:linear-gradient(90deg,#ceeae7 var(--n),#f3f7fa var(--n));font-size:13px}
#mx .mxbar b{float:right}#mx .mxbar:hover{outline:2px solid #177976}
#mx .mxhot{background:#00756e;color:white}#mx svg{display:block;width:100%;max-height:440px}
#mx circle[data-pick]{cursor:pointer}#mx circle[data-pick]:hover,#mx circle:focus{stroke:#ff9744;stroke-width:2}
#mx .mxt{font-size:13px;color:#476673;margin-bottom:8px}#mx .mxline{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
#mx .mxline>*{flex:1;min-width:120px}#mx summary{overflow-wrap:anywhere}#mx .mxscroll{overflow:auto}
#mx dt{font-weight:600}#mx dd{margin:0 0 9px;white-space:pre-wrap}
`;document.head.append(style);
const routes=[
 ['Overview','Portfolio atlas','science','Stage, mechanism and study status use different evidence. Select a heatmap cell to inspect its programs.'],
 ['Pipeline','Evidence strength','science','Investigate flags include identity checks, stopped studies and older postings. A matched registry record measures identity support. A publication title is a lead only.'],
 ['Pipeline','Asset discovery','leads','Potential additions from trial intervention text and preclinical headlines. Check indication, duplicates, combination partners and control arms.'],
 ['Mechanisms','FITE shortlist','pairs','Study stops can be strategic. Rank starts at 1 for related families, adds 3 for the same target label and 1 each for different modality and mechanism text. Similarity cannot establish succession or success.'],
 ['Clinical','Outcome plots','ci','Registry estimates and two-sided 95% intervals. Each plot uses one study, endpoint, unit, metric and time point. Check contrast direction in the source. No pooling.'],
 ['Clinical','Safety by arm','safety','Affected participants / participants at risk by arm. Windows and reporting thresholds vary. Missing counts are unknown.'],
 ['Clinical','World map','sites','Each trial counts once per reported country. Company geography uses directory locations only. Points are country centers.'],
 ['Clinical','International IDs','foreign','European register search sample, secondary identifiers and supplied registry imports. Check matching IDs before counting distinct studies.'],
 ['Clinical','Catalyst planner','events','Estimated primary completion can precede a public readout. Other events require a sourced date. Month-only estimates retain their precision.'],
 ['Companies','Financial health','finance','Chart in USD millions. Record details use USD, with month estimates for runway. Select one period type. Cash runway uses cash divided by average monthly operating outflow at constant spending, where comparable recent figures exist. Company-wide figures.'],
 ['Companies','Deal economics','deals','Stated headline values in millions of dollars, including contingent or potential amounts. Select a deal type and read the original terms. Undisclosed values stay blank.'],
 ['Intelligence','News radar','news','Merged titles by date. Syndication uses company search queries and may mention other companies. Confirm attribution at source.'],
 ['Intelligence','Source checks','feeds','Rotating supplement checks. Direct retrieval, relevant headlines and supplemental feed items have distinct counts.']
];
const unique=a=>[...new Set(a.filter(x=>x!=null&&x!==''))],count=(rows,k)=>{const m=new Map();for(const r of rows)m.set(r[k],(m.get(r[k])||0)+1);return [...m].sort((a,b)=>b[1]-a[1])};
function bars(title,items){
 const max=Math.max(1,...items.map(x=>Math.abs(x[1])));
 return '<div class=mxchart><h3>'+E(title)+'</h3>'+items.map(([s,n,key])=>'<button class=mxbar style="--n:'+100*Math.abs(n)/max+'%" data-pick="'+E(key??s)+'"><b>'+E(Number(n.toFixed(2)).toLocaleString())+'</b>'+E(s)+'</button>').join('')+'</div>'
}
function heat(rows){
 const stages=unique(rows.map(x=>x.stage)).sort(),families=count(rows,'family');
 return '<div class=mxscroll><table><thead><tr><th>Mechanism</th>'+stages.map(x=>'<th>'+E(x)+'</th>').join('')+'</tr></thead><tbody>'+families.map(([f])=>'<tr><th>'+E(f)+'</th>'+stages.map(s=>{const n=rows.filter(x=>x.family===f&&x.stage===s).length;return '<td>'+(n?'<button style="background:rgba(0,145,131,'+Math.min(.65,.1+n/18)+')" data-pick="'+E(f+'|'+s)+'">'+n+'</button>':'·')+'</td>'}).join('')+'</tr>').join('')+'</tbody></table></div>'
}
function geo(rows,d){
 const c=count(rows,'country'),points=c.filter(([s])=>d.centers[s]);
 return '<div class=mxchart><svg viewBox="0 0 360 180" style="background:#eff7fa" aria-label="Country map"><path fill="#cededc" fill-rule="evenodd" d="'+E(d.land)+'"/>'+points.map(([s,n])=>{const [x,y]=d.centers[s];return '<circle role="button" tabindex="0" aria-label="'+E(s+' '+n)+'" data-pick="'+E(s)+'" cx="'+x+'" cy="'+y+'" r="'+(1+6*Math.sqrt(n/points[0][1]))+'" fill="#087d78" fill-opacity=".75" stroke="white" stroke-width=".4"><title>'+E(s)+' · '+n+'</title></circle>'}).join('')+'</svg><small>Natural Earth land • '+points.length+' mapped countries • '+(rows.length-points.reduce((s,x)=>s+x[1],0))+' records without a mapped center</small></div>'+bars('Reported countries',c.filter(x=>x[0]&&x[0]!=='Not verified').slice(0,10))
}
function forest(rows){
 if(!rows.length)return '';
 const ref=/ratio/i.test(rows[0].metric)?1:0,min=Math.min(ref,...rows.map(r=>r.ci[0])),max=Math.max(ref,...rows.map(r=>r.ci[2])),x=v=>5+90*(v-min)/(max-min||1);
 return '<div class=mxchart><h3>'+E(rows[0].title)+'</h3><p>'+E(rows[0].metric)+' · '+E(rows[0].unit)+' · '+E(rows[0].time)+'</p>'+rows.map(r=>'<div class=mxline><div>'+E(r.arms.join(' / '))+'</div><svg viewBox="0 0 100 12"><path d="M'+x(ref)+' 0v12" stroke="#8295a5" stroke-dasharray="1 1" stroke-width=".45"/><path d="M'+x(r.ci[0])+' 6H'+x(r.ci[2])+'" stroke="#087976" stroke-width="1"/><circle cx="'+x(r.ci[1])+'" cy="6" r="1.65" fill="#173e53"/></svg><div>'+r.ci[1]+' ['+r.ci[0]+', '+r.ci[2]+']</div></div>').join('')+'<small>Reference line at '+ref+' · '+src(rows[0].source)+'</small></div>'
}
function record(r){
 const money=v=>v==null?'—':'$'+(v/1e6).toLocaleString(undefined,{maximumFractionDigits:2})+'M';
 const detail=r.period&&'rd' in r?'<div class=mxgrid>'+[['Cash',money(r.cash)],['R&D',money(r.rd)],['Net financing',money(r.financing)],['Net operating cash flow',money(r.operating)],['Monthly operating burn',money(r.scenario?.burn)],['Cash scenario',r.scenario?r.scenario.months+' months':'—']].map(([k,v])=>'<div class=axbox>'+E(k)+'<h3>'+E(v)+'</h3></div>').join('')+'</div>':r.buyer?'<div class=mxgrid>'+[['Upfront / initial terms',r.upfront],['Contingent',r.contingent],['Headline',r.total]].map(([k,v])=>'<div class=axbox>'+E(k)+'<h3>'+E(v)+'</h3></div>').join('')+'</div>':'';
 const head=r.asset||r.title||r.name||r.arm||r.company||r.feed||r.trial||r.nct_id;
 const keys=['date','alternative','company','stage','priority','trial','id','channel','status','period','kind','evidence','seller','buyer','country','registry','items'];
 const sub=unique(keys.map(k=>r[k]).filter(v=>v!==head)).join(' · ');
 const links=unique([r.source,...(r.studyLinks||[]),...(r.links||[])]);
 const body=Object.entries(r).filter(([k,v])=>!['source','studyLinks','links','publications','asset_mentions'].includes(k)&&v!=null&&v!==''&&(!Array.isArray(v)||v.length)).map(([k,v])=>'<dt>'+E(k)+'</dt><dd>'+E(typeof v==='object'?JSON.stringify(v,null,2):v)+'</dd>').join('');
 return '<details><summary>'+E(head)+'<small>'+E(sub)+'</small></summary>'+detail+links.map((u,i)=>src(u,'Source '+(i+1)+' ↗')).join(' · ')+'<dl>'+body+'</dl>'+(r.asset_mentions||[]).map(a=>'<p>Possible mention · '+E(a.date)+' · '+src(a.source,a.title)+'</p>').join('')+(r.publications||[]).map(a=>'<p>'+src(a.source,a.title)+'</p>').join('')+'</details>'
}
function draw(d,name,key){
 const box=$('mx'),q=$('mxq'),sel=$('mxsel'),alt=$('mxalt'),chart=$('mxchart'),list=$('mxlist');
 let rows=d[key],limit=20,selected='',result=[],column=({pairs:'family',leads:'kind',science:'evidence',events:'kind',deals:'kind',news:'channel',finance:'period',foreign:'registry',safety:'trial',sites:'country',feeds:'status'})[key];
 if(key==='ci'){column='contrast';rows=rows.map(r=>({...r,contrast:[r.trial,r.endpoint,r.time,r.metric,r.unit,r.title].join(' · ')}))}
 function options(){sel.innerHTML=(key==='ci'?'':'<option value="">All groups</option>')+unique(rows.map(r=>r[column])).sort().map(t=>'<option value="'+E(t)+'">'+E(t)+'</option>').join('')}
 options();
 const second={sites:['Trial countries','Company countries'],finance:['cash','rd','operating','financing','scenario'],science:['All programs','Baseline','Ongoing links','Stopped study','Phase 3'],events:['All dates','Next 30 days','Next 90 days','Next 365 days'],deals:['All stages',...unique(d.deals.map(r=>r.stage))]}[key]||[];
 alt.hidden=!second.length;alt.innerHTML=second.map(s=>'<option>'+E(s)+'</option>').join('');
 if(key==='finance')sel.value='quarter';if(key==='safety'&&sel.options.length>1)sel.selectedIndex=1;
 function refresh(){
 const word=q.value.trim().toLowerCase();
 result=rows.filter(r=>(!sel.value||r[column]===sel.value)&&(!word||JSON.stringify(r).toLowerCase().includes(word)));
 if(key==='science')result=result.filter(r=>[true,r.baseline,d.active.includes(r.id),r.assessment.includes('Stopped'),/^Phase 3\b/i.test(r.stage)][alt.selectedIndex]);
 if(key==='events'&&alt.selectedIndex){const end=new Date(d.updated);end.setUTCDate(end.getUTCDate()+parseInt(alt.value.slice(5)));result=result.filter(r=>r.date<=end.toISOString().slice(0,10))}
 if(key==='deals'&&alt.selectedIndex)result=result.filter(r=>r.stage===alt.value);
 if(selected)result=result.filter(r=>[r.stage,r.family,r.company,r.country,r.asset,r.date?.slice(0,7),r.family+'|'+r.stage].includes(selected));
 let visual='';
 if(key==='science')visual='<div class=mxgrid>'+bars('Programs by stage',count(result,'stage'))+bars('Mechanism families',count(result,'family'))+'</div>'+ (name==='Portfolio atlas'?heat(result):'');
 if(key==='sites')visual=geo(result,d);
 if(key==='pairs')visual=bars('Candidate pairs by mechanism',count(result,'family'));
 if(key==='events')visual=bars('Events by month',count(result.map(r=>({month:r.date.slice(0,7)})),'month').sort().slice(0,12));
 if(key==='events'){
  const leads=d.windows.filter(r=>JSON.stringify(r).toLowerCase().includes(word));
  visual+='<details><summary>'+leads.length+' timing leads • verify guidance and whether still current</summary><p>Matched wording from announcements or filings. Dates below are source dates. These leads are excluded from the event count and date filters.</p>'+leads.map(r=>'<p><b>'+E(r.window)+' · '+E(r.company)+'</b> · '+E(r.date)+'<br>'+src(r.source,r.title)+'</p>').join('')+'</details>'
 }
 if(key==='ci')visual=forest(result);
 if(key==='safety')visual='<div class=mxchart><h3>Participants with serious events</h3>'+result.slice(0,16).map(r=>{const [n,t]=r.serious;return '<p>'+E(r.trial)+' · '+E(r.arm)+' · '+(n!=null&&t?n+' / '+t+' ('+(100*n/t).toFixed(1)+'%)<span class=axbar style="display:block"><i style="display:block;width:'+Math.min(100,100*n/t)+'%"></i></span>':'Unavailable')+'</p>'}).join('')+'</div>';
 if(key==='deals')visual=bars('Headline amounts • $M',result.filter(r=>r.stated_millions!=null).map(r=>[r.asset,r.stated_millions]));
 if(key==='finance'){
 const metric=alt.value,values=result.map(r=>[r.company+' · '+r.date,metric==='scenario'?r.scenario?.months:r[metric],r.company]).filter(x=>x[1]!=null);
 visual=bars(metric==='scenario'?'Cash runway • months':metric+' • USD millions, bar length shows magnitude',values.slice(0,16).map(([n,v,k])=>[n,metric==='scenario'?v:v/1e6,k]));
 }
 if(key==='feeds')visual='<div class=mxchart>'+d.coverage.retrieved+' / '+d.coverage.total+' direct sources · '+d.coverage.relevant+' with relevant items · '+d.changes.length+' registry changes in latest run<details><summary>Registry changes</summary>'+d.changes.slice(0,100).map(record).join('')+'</details></div>';
 chart.innerHTML=visual;
 list.innerHTML='<p>'+result.length+' records '+(selected?' · '+E(selected):'')+'</p>'+result.slice(0,limit).map(record).join('')+(result.length>limit?'<button id=mxmore>Show more</button>':'');
 if($('mxmore'))$('mxmore').onclick=()=>{limit+=25;refresh()}
 }
 function reset(){selected='';limit=20;refresh()}
 q.oninput=sel.onchange=reset;alt.onchange=()=>{if(key==='sites'){rows=alt.selectedIndex?d.companies:d.sites;options()}reset()};
 chart.onclick=e=>{const t=e.target.closest('[data-pick]');if(t){selected=t.dataset.pick;refresh()}};
 chart.onkeydown=e=>{if(e.key==='Enter'&&e.target.matches('circle')){selected=e.target.dataset.pick;refresh()}};
 $('mxreset').onclick=()=>drawReset();
 function drawReset(){q.value='';alt.selectedIndex=0;if(key==='sites'){rows=d.sites;options()}sel.selectedIndex=0;reset()}
 $('mxsave').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));a.download=key+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)};
 refresh()
}
for(const [group,name,key,help] of routes){
 groups[group].push(name);tabs.push(name);
 v5routes[name]=async()=>{
 $('view').innerHTML='<section class=apx id=mx><h2>'+E(name)+'</h2><p>'+E(help)+'</p><div class=axrow><input id=mxq type=search placeholder="Search these records" aria-label="Search records"><select id=mxsel aria-label="Record group" style="max-width:42vw"></select><select id=mxalt aria-label="Display"></select><button id=mxreset>Reset</button><button id=mxsave>Export JSON</button></div><div id=mxchart></div><div id=mxlist>Loading…</div></section>';
 try{const d=await read();if(tab===name)draw(d,name,key)}catch(err){console.error(err);if(tab===name)$('mxlist').textContent='View unavailable. Check master.json.'}
 }
}
const prior=overview;
overview=function(){
 prior();const h=document.querySelector('#dh-root .dh-kpis');if(!h)return;
 read().then(d=>{
 if(!h.isConnected)return;
 const m=d.metrics;
 h.style.gridTemplateColumns='repeat(auto-fit,minmax(min(210px,100%),1fr))';
 h.innerHTML=[['programs','Curated programs','Portfolio atlas'],['ongoing','Ongoing trial links • programs','Evidence strength'],['preclinical','Preclinical watch','Preclinical'],['phase3','Phase 3 • incl. historical','Evidence strength'],['organizations','Directory organizations','Global company coverage'],['reviewed','FITE • curated + approved','FITE review'],['trials','Published trials','Trial monitor'],['events','Upcoming milestones','Catalyst planner']].map(([k,t,n])=>'<button class="dh-kpi" data-master="'+E(n)+'" data-metric="'+k+'"><strong>'+m[k].toLocaleString()+'</strong><span>'+E(t)+'</span></button>').join('');
 h.onclick=e=>{const t=e.target.closest('[data-master]');if(!t)return;go(t.dataset.master);if(['phase3','ongoing'].includes(t.dataset.metric))setTimeout(()=>{if($('mxalt')){$('mxalt').value=t.dataset.metric==='phase3'?'Phase 3':'Ongoing links';$('mxalt').onchange()}},50)}
 }).catch(()=>{})
};
const old=v5routes['User Guide'];
v5routes['User Guide']=()=>{old();const s=document.createElement('section');s.className='apx';s.innerHTML='<h3>Explore the evidence</h3>'+routes.map(([,n,,t])=>'<p>'+btn(n,n)+' '+E(t)+'</p>').join('');s.onclick=e=>{if(e.target.dataset.pick)go(e.target.dataset.pick)};$('view').append(s)};
const index=pfIndex;
pfIndex=function(){const rows=index(),seen=new Set(rows.map(x=>pfNorm(x.title.split(' - ')[0])+'|'+String(x.stamp||'').slice(0,10)));for(const x of dataset?.news||[]){const key=pfNorm(x.title.split(' - ')[0])+'|'+(x.date||'');if(x.channel==='Newsroom'||!key||seen.has(key)||!/^https:\/\//.test(x.source))continue;seen.add(key);rows.push({type:'Intelligence',id:x.source,title:x.title,sub:x.company+' · '+x.date+' · '+x.channel,text:x.company,url:x.source,route:'News radar',when:adSortDate(x.date),stamp:x.date})}return rows};
})();
