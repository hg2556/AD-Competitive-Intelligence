// Progressive enhancement for the generated Pages site. The original routing layer stays intact.
;(()=>{
const E=x=>esc(String(x??'')), by=id=>document.getElementById(id), one=s=>document.querySelector(s);
const main=by('view').parentNode, head=one('.ndaBrand'), legacyNav=by('pf-navigation');
// Order matters: old #atlas/ addresses depend on these positions.
const pages=['Home','Drug Pipeline','Companies','Therapeutic comparisons','Intelligence','User guide','Therapeutic Atlas','Research tools','Intelligence trends','Personal research feed','Drug comparison','Mechanism explorer'];
const sections=['home','programs','developers','evolution','brief','guide','therapies','research-tools','trends','workspace','compare','mechanisms'];
// The same six sections as scripts/shell.py uses on every other page.
const tabs=[0,6,1,2,4,-2];
const navigation=()=>pageLink(0)+pageLink(6)+pageLink(1)+pageLink(2)+'<a href="intelligence/">Intelligence</a><a href="library/">Research</a>';
// Pages that replaced a tab of this application.
const replaced={evolution:()=>'evolution/',brief:p=>'intelligence/'+({Milestones:'#calendar',Deals:'?kind=Deal',Filings:'?kind=Financial',Literature:'?kind=Publication'}[p.get('group')]||'')};
const pageLink=(i,label=pages[i],args='')=>'<a href="'+(replaced[sections[i]]?replaced[sections[i]](new URLSearchParams(args)):'#atlas/'+sections[i]+args)+'">'+E(label)+'</a>';
const action=(key,label,style='')=>'<button type="button" class="'+style+'" data-ed="'+E(key)+'">'+E(label)+'</button>';
const tool=(name,label=name)=>action('tool:'+name,label);
const ref=(s,l='Source →')=>/^https?:\/\//i.test(s||'')?'<a href="'+E(s)+'" target="_blank" rel="noopener noreferrer">'+E(l)+'</a>':'';
const site=document.createElement('main'),top=document.createElement('header'),drawer=document.createElement('dialog');
site.id='folio';site.setAttribute('aria-label','Atlas research');top.id='mast';drawer.id='edDrawer';drawer.setAttribute('aria-label','Atlas tools and details');
head.before(top);main.before(site);document.body.append(drawer);
top.innerHTML='<div class="edWrap"><div class="edBar"><a class="edLogo" href="#atlas/home"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="40" height="40" aria-hidden="true" style="display:block;max-height:40px" fill="none"><path fill="#103f39" d="M46 13C43 2 25 3 22 15C12 15 5 24 8 35C0 40 0 55 8 61C5 73 14 82 24 81C28 94 46 93 46 81Z"/><g stroke="#faf9f4" stroke-width="4.5" stroke-linecap="round"><path d="M20 12Q18 29 33 30M8 35Q23 33 23 48Q23 54 16 57M46 42Q33 42 33 55M22 82Q20 67 34 67M32 20L32 30"/></g><path fill="#087667" d="M50 6A42 42 0 0 1 50 90Z"/><g stroke="#faf9f4" stroke-width="4" stroke-linecap="round"><path d="M52 7C76 22 76 74 52 89M50 48H93M50 28Q71 28 84 21M50 68Q71 68 84 75"/></g><g transform="rotate(-42 63 67)"><rect x="29" y="53" width="68" height="28" rx="14" fill="#faf9f4" stroke="#faf9f4" stroke-width="12"/><rect x="29" y="53" width="68" height="28" rx="14" stroke="#a54121" stroke-width="5"/><path d="M63 53H83A14 14 0 0 1 83 81H63Z" fill="#a54121"/></g></svg>NeuroDrug <em>Atlas</em></a><div id="edActions">'+action('search','Search')+action('space','Workspace')+action('tools','All tools')+action('menu','Menu ☰','edMobile')+'</div></div><nav aria-label="Atlas sections" id="edTabs">'+navigation()+'</nav></div>';

const tray=document.createElement('div');tray.className='ndaSelectionTray';top.querySelector('.edWrap').append(tray);
function pickButton(id){return '<button type="button" data-ed="pick:'+E(id)+'" data-selection-id="'+E(id)+'" aria-pressed="'+String(selected.has(id))+'">'+(selected.has(id)?'Selected':'Select')+'</button>'}
function phaseBand(stage){
 const r=stageRank(stage);
 return r===2?'Phase 1':r===3||r===4?'Phase 2':r===5||r===6?'Phase 3':stage||'Unknown'
}
function refreshTray(){
 if(!data)return;
 selected=new Set((window.AtlasSelection?.read()||[...selected]).filter(id=>data.science.some(x=>x.id===id)));
 tray.hidden=!selected.size;tray.innerHTML=action('compare','Compare selected ('+selected.size+'/4)')+(selected.size?action('clear-picks','Clear selection'):'');
 document.querySelectorAll('[data-selection-id]').forEach(b=>{const on=selected.has(b.dataset.selectionId);b.setAttribute('aria-pressed',String(on));b.textContent=on?'Selected':'Select'});
 site.querySelectorAll('[data-pick]').forEach(b=>b.checked=selected.has(b.dataset.pick));
 const button=site.querySelector('[data-ed="compare"]');if(button)button.textContent='Compare ('+selected.size+'/4)';
}
window.addEventListener('nda-selection',refreshTray);
function togglePick(id,on){if(!data.science.some(x=>x.id===id))return; if(window.AtlasSelection){if(!window.AtlasSelection.toggle(id,on))pfToast('Choose up to four. Remove one first.')}else{if(on??!selected.has(id)){if(selected.size<4)selected.add(id);else pfToast('Choose up to four. Remove one first.')}else selected.delete(id)}refreshTray()}
function openSelected(ids){const cleanIds=[...new Set(ids)].filter(id=>data.science.some(x=>x.id===id)).slice(0,4);if(cleanIds.length<2)return pfToast('Choose two to four programs.');return ensureFeed().then(()=>prepare(()=>{pfCompareIds=cleanIds;go('Compare drugs')})).catch(()=>pfToast('Comparison data unavailable; retry.'))}
const back=document.createElement('div');back.id='edBack';main.before(back);
const tools=Object.values(groups).flat();
const oldGo=go,oldRestore=pfRestore,oldSync=pfSyncURL;
let data=null,updates=null,mode=-1,last='#atlas/home',returnY=0,pageSize=32,filtered=[],selected=new Set(window.AtlasSelection?.read()||[]);
function activate(i){
 document.body.classList.toggle("hybrid",i===0);
 document.body.classList.toggle('toolsView',i>=7);
 mode=i;main.hidden=i>=0;back.hidden=i>=0;site.hidden=i<0;
 Array.from(by('edTabs').children).forEach((a,j)=>tabs[j]===({7:-2,8:4,10:1,11:6}[i]??i)?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
}
function close(){drawer.close();pfClose();by('atlasMember')?.close()}
// Detailed tools and profiles use the larger data files, which load on first use.
let toolsReady=!window.ndaTools;
function prepare(then){
 if(toolsReady)return then?.();
 return window.ndaTools().then(()=>new Promise(done=>setTimeout(done,60))).then(()=>{toolsReady=true;then?.()})
}
function classic(name){
 if(!updates)ensureFeed().then(()=>{if(mode<0)render()}).catch(()=>{});
 if(!toolsReady)prepare(()=>{if(mode<0)render()});
 if(mode>=0){returnY=scrollY;if(!location.hash||location.hash.startsWith('#atlas/'))history.pushState(null,'','#tool')}
 activate(-1);
 back.innerHTML='<div class="edWrap edLine">'+action('return','← Return to '+pages[Math.max(0,sections.indexOf(last.split('/')[1]?.split('?')[0]))])+'<b>'+E(name)+'</b>'+action('tools','All tools')+action('share','Copy view link')+'</div>';
}
go=function(name,...args){close();classic(name);oldGo(name,...args);if(name==='Overview')history.replaceState(null,'','#overview');window.scrollTo(0,0)};
pfRestore=function(s){classic(s.tab);oldRestore(s)};
pfSyncURL=function(){if(mode<0)oldSync()};
const sheet=(label,body)=>{drawer.innerHTML='<div class="edLine">'+action('close','Close ×')+'<small>NEURODRUG ATLAS</small></div><h2>'+E(label)+'</h2>'+body;if(!drawer.open)drawer.showModal();drawer.scrollTop=0};
function directory(){
 sheet('All tools','<input id="edFind" type="search" placeholder="Find a report, calendar or dataset" aria-label="Filter tools"><div id="edList"></div>');
 const draw=()=>{const q=by('edFind').value.toLowerCase();by('edList').innerHTML='<div class="edLine">'+action('library','Explore profiles')+'<a href="library/">Research library</a>'+action('share','Copy view link')+'<a href="#atlas/research-tools">Field notes & scientific tools</a><a href="#atlas/trends">Intelligence trends</a><a href="#atlas/workspace">Personal feed & history</a><a href="#atlas/compare">Compare two drugs</a><a href="#atlas/mechanisms">Mechanism explorer</a></div>'+Object.entries(groups).map(([g,arr])=>{
 const list=arr.filter(t=>!/source health|validation|coverage audit|scientific review|failure screening|fite shortlist|data quality|evidence review/i.test(t)&&(g+' '+t).toLowerCase().includes(q));return list.length?'<h3>'+E(g)+'</h3><div class="edLine">'+list.map(t=>tool(t,t==='Overview'?'Detailed overview':t)).join('')+'</div>':''}).join('')};
 by('edFind').oninput=draw;draw();by('edFind').focus()
}
function count(rows,fn){const m=new Map;for(const x of rows){const k=fn(x)||'Unknown';m.set(k,(m.get(k)||0)+1)}return [...m]}
const dates=(a,b)=>String(b.date||'').localeCompare(String(a.date||''));
const clean=s=>String(s||'').toLowerCase().trim(),num=x=>Number(x).toLocaleString('en-US');
const money=x=>x==null?'Undisclosed':'$'+(x/1e6).toLocaleString('en-US',{maximumFractionDigits:1})+'m';

const opt=(name,values,v)=>'<select aria-label="'+name+'" id="edGroup"><option value="">'+name+'</option>'+values.map(k=>'<option '+(k===v?'selected':'')+'>'+E(k)+'</option>').join('')+'</select>';
const field=(label,v)=>'<input type="search" aria-label="'+label+'" id="edQuery" placeholder="'+label+'" value="'+E(v)+'">';
const line=(title,body)=>'<div class="edSection"><h2>'+title+'</h2><div class="edLine">'+body+'</div></div>';
let noteIndex=-1,notePaused=matchMedia('(prefers-reduced-motion: reduce)').matches,noteTimer;
let library=[],editionNotes=[];
function buildNotes(){
 const list=[],day=data.updated.slice(0,10),epoch=Date.parse(day)/86400000;
 const programs=data.science;
 const link=x=>[x.source,...(Array.isArray(x.studyLinks)?x.studyLinks:[])].find(u=>typeof u==='string'&&/^https?:\/\//i.test(u));
 function add(section,title,rows,field,unit,context,cta=pageLink(4,'Intelligence'),group=x=>x[field]){
  if(!rows.length)return;
  const bins=new Map;
  for(const x of rows){
   const label=String(group(x)||'Unspecified').trim()||'Unspecified';
   if(!bins.has(label))bins.set(label,[]);
   bins.get(label).push(x);
  }
  const parts=[...bins].sort((a,b)=>b[1].length-a[1].length||a[0].localeCompare(b[0]));
  const [label,leaders]=parts[0],n=rows.filter(x=>x.baseline===true).length;
  const body=(label.length>48?label.slice(0,45)+'…':label)+' · '+leaders.length+' of '+rows.length+' '+unit+'. '+(n?n+' flagged for recheck.':context);
  list.push({section,title,rows,parts,body,unit,context,cta,n});
 }
 const dimension=[
 ['stage','Development stage','Which stages account for the most programs?'],
 ['modality','Treatment approach','Which treatment approaches appear most often?'],
 ['target','Targets','Which targets recur across programs?'],
 ['company','Developers','Which developer labels appear most often?'],
 ['status','Program status','What status is recorded for these programs?'],
 ['evidence','Evidence','How does the Atlas classify the evidence?'],
 ['links','Trial coverage','How many trials are linked per program?',x=>String(x.studyLinks?.length||0)+' linked trials']
 ];
 const view=(topic,rows,url,fields)=>{
  for(const [field,section,q,group] of fields)add(section,topic+' · '+q,rows,field,'programs','Atlas labels include historical records. Stage alone does not establish ongoing development.',pageLink(1,'Explore programs',url),group)
 };
 for(const family of [...new Set(programs.map(x=>x.family).filter(Boolean))].sort())
  view(family,programs.filter(x=>x.family===family),'?group='+encodeURIComponent(family),dimension);
 for(const stage of ['Preclinical','Phase 1','Phase 2','Phase 3','Approved for AD'])
  view(stage,programs.filter(x=>phaseBand(x.stage)===stage),'?phase='+encodeURIComponent(stage),[['family','Mechanisms','Which mechanisms are represented?'],...dimension.slice(1)]);
 const deals=data.deals||[];
 for(const [k,q] of [['buyer','Who is buying or licensing assets?'],['kind','Which transaction types appear most often?'],['stage','At what stage are deals announced?'],['year','When were deals announced?']])
  add('Deals',q,deals,k,'deal records','Announcements can precede closing.',pageLink(4,'Intelligence'),x=>k==='year'?x.date?.slice(0,4):x[k]);
 const events=(data.events||[]).filter(x=>x.date>=day.slice(0,7)).sort((a,b)=>a.date.localeCompare(b.date));
 for(const [k,q] of [['date','When are primary completions expected?'],['phase','Which phases have upcoming milestones?'],['company','Which sponsors have upcoming milestones?'],['status','What is the status of upcoming studies?']])
  add('Milestones',q,events,k,'milestones','Completion dates are estimates, not results.',tool('Trial monitor'),x=>Array.isArray(x[k])?x[k].join(' / '):x[k]);
 const finance=(data.finance||[]).filter(x=>x.date&&x.date<=day).sort(dates);
 const latest=[...new Map([...finance].reverse().map(x=>[x.company,x])).values()].sort(dates);
 for(const [k,q] of [['cash','Cash'],['rd','R&D spending'],['operating','Operating cash flow'],['financing','Financing cash flow']])
  add('Financial coverage',q+' · How complete is the latest record?',latest,k,'company records','Missing fields do not imply zero.', '<a href="research/">Equity research</a>',x=>x[k]==null?'Missing':'Value available');
 for(const [k,q] of [['company','Which companies appear in recent news?'],['channel','Where did recent headlines come from?']])
  add('News',q,feed().filter(x=>x.type==='News'&&epoch-Date.parse(x.date.slice(0,10))/86400000<30&&link(x)),k,'news items','Last 30 days. Verify syndicated reports.');
 add('Registries','Which international registries are covered?',data.foreign||[],'registry','records','One trial may have several registrations.',tool('Trial monitor'));
 add('Geography','Where are study sites recorded?',data.sites||[],'country','site records','One trial can have several sites.',tool('Trial monitor'));
 return list
}
function openNote(n){
 const item=library[n];if(!item)return;
 const {rows,parts,n:baseline,context,unit}=item;
 sheet(item.title,'<div id="nf"><small>'+E(item.section)+' · '+E(data.updated.slice(0,10))+' UTC</small><p>'+E(context)+' '+(baseline?baseline+' of '+rows.length+' records are baseline only. Check the linked evidence before drawing conclusions.':'')+'</p><div class="edLine">'+action('catalog','All notes')+'<button id="nfPct">Show percentages</button><a href="evidence/" id="nfReview">Evidence directory ↗</a></div><p>Select a bar to filter the records below.</p><div id="nfGraph" style="max-height:32vh;overflow:auto"></div><p><button id="nfReset">All records</button> <strong id="nfLabel" aria-live="polite"></strong></p><div id="nfRows"></div><button id="nfMore">Show more</button><p><a href="data/master.json" target="_blank" rel="noopener">Atlas dataset ↗</a></p></div>');
 let selected=-1,pct=false,limit=15;
 const graph=by('nfGraph');
 function draw(){
  graph.innerHTML=parts.map(([k,a],i)=>'<button type="button" aria-pressed="'+(i===selected)+'" style="display:block;white-space:normal;overflow-wrap:anywhere;width:100%;text-align:left;padding:9px;margin:0 0 4px;border:1px solid '+(i===selected?'#007565':'#dae5e3')+';color:#103d36;background:linear-gradient(90deg,#d4f2e7 '+100*a.length/rows.length+'%,#f6faf9 0)" data-bin="'+i+'"><b style="float:right;margin-left:8px">'+(pct?(100*a.length/rows.length).toFixed(1)+'%':a.length)+'</b>'+E(k)+'</button>').join('');
 }
 function records(){
  const a=selected<0?rows:parts[selected][1];
  by('nfLabel').textContent=a.length+' '+unit+(selected<0?'':' · '+parts[selected][0]);
  by('nfRows').innerHTML=a.slice(0,limit).map(x=>{
   const title=x.title||x.name||x.asset||x.ticker||x.id||x.company||x.buyer;
   const desc=[x.id||x.trial,x.company||x.buyer,x.date,x.stage,x.status,x.baseline?'Not yet confirmed':''].filter(v=>v&&v!==title).join(' · ');
   const links=[...new Set([x.source,...(Array.isArray(x.studyLinks)?x.studyLinks:[])].filter(u=>typeof u==='string'&&/^https?:\/\//i.test(u)))];
   return '<div style="overflow-wrap:anywhere;padding:12px 0;border-bottom:1px solid #dae5e3"><b>'+E(title)+'</b><br>'+E(desc)+'<br>'+(links.map((url,i)=>ref(url,'Source '+(i+1)+' ↗')).join(' · ')||'No external link supplied')+'</div>'
  }).join('');
  by('nfMore').hidden=limit>=a.length
 }
 graph.onclick=e=>{const b=e.target.closest('[data-bin]');if(!b)return;selected=+b.dataset.bin;limit=15;draw();records();graph.children[selected].focus({preventScroll:true})};
 by('nfMore').onclick=()=>{limit+=15;records()};
 by('nfReset').onclick=()=>{selected=-1;limit=15;draw();records()};
 by('nfPct').onclick=e=>{pct=!pct;e.target.textContent=pct?'Show counts':'Show percentages';draw()};
 by('nfReview').onclick=()=>drawer.close();
 draw();records()
}
function catalog(){
 sheet('All field notes','<input id="nfSearch" type="search" aria-label="Search field notes" placeholder="Search by topic or question" style="width:100%;padding:12px"><p id="nfCount"></p><div id="nfList"></div>');
 const search=by('nfSearch');
 function update(){
  const indexes=library.map((x,i)=>i).filter(i=>clean(library[i].section+' '+library[i].title).includes(clean(search.value)));
  by('nfCount').textContent=indexes.length+' notes · '+data.updated.slice(0,10)+' UTC';
  by('nfList').innerHTML=indexes.map(i=>'<p><small>'+E(library[i].section)+'</small><br>'+action('figure:'+i,library[i].title)+'</p>').join('')
 }
 search.oninput=update;update();search.focus()
}
function feature(){
 library=buildNotes();
 if(!library.length)return '<p>Field notes are awaiting data.</p>';
 const day=Math.floor(Date.parse(data.updated)/86400000)||0;
 const groups=new Map;
 library.forEach((x,i)=>{if(!groups.has(x.section))groups.set(x.section,[]);groups.get(x.section).push(i)});
 const pools=[...groups.values()];
 editionNotes=[];
 for(let round=0;round<library.length&&editionNotes.length<12;round++)
 for(let i=0;i<pools.length&&editionNotes.length<12;i++){
  const pool=pools[(i+day)%pools.length];
  if(round<pool.length)editionNotes.push(pool[(day+round)%pool.length])
 }
 const cards=editionNotes.map(i=>{
  const x=library[i];
  return '<article class="hStory"><h2>'+E(x.title)+'</h2><p>'+E(x.body)+'</p><div class="edLine">'+x.cta+action('figure:'+i,'View figure & sources')+'</div></article>'
 });
 if(noteIndex>=cards.length)noteIndex=0;
 if(noteIndex<0){
  noteIndex=Math.floor(Date.parse(data.updated)/86400000)%cards.length||0;
  try{const last=localStorage.getItem('nda-note');if(last!==null&&/^\d+$/.test(last))noteIndex=(Number(last)+(notePaused||localStorage.getItem('nda-paused')==='yes'?0:1))%cards.length||0;notePaused=notePaused||localStorage.getItem('nda-paused')==='yes'}catch{}
 }
 return '<section class="hCard" id="ndaNotes" aria-label="Field notes" aria-roledescription="carousel"><div class="hLine"><small>Field notes</small><div id="noteKeys"><button id="notePlay">Pause</button><button id="notePrev" aria-label="Previous field note">←</button><span id="noteCount"></span><button id="noteNext" aria-label="Next field note">→</button></div></div><button style="margin:6px 0;padding:4px 10px;font-size:13px" data-ed="catalog">Browse all '+library.length+' notes ↗</button><div class="hSlides">'+cards.join('')+'</div></section>' 
}
function wireNotes(){
 clearInterval(noteTimer);
 const el=by('ndaNotes');if(!el)return;
 const cards=[...el.querySelectorAll('.hStory')];
 function show(delta){
  noteIndex=(noteIndex+delta+cards.length)%cards.length;
  cards.forEach((c,i)=>{c.inert=i!==noteIndex;c.setAttribute('aria-hidden',String(c.inert))});
  by('noteCount').textContent=(noteIndex+1)+' / '+cards.length;
  by('notePlay').textContent=notePaused?'Play':'Pause';
  try{localStorage.setItem('nda-note',String(noteIndex))}catch{}
 }
 function pause(v){notePaused=v;try{localStorage.setItem('nda-paused',v?'yes':'no')}catch{}show(0)}
 by('noteNext').onclick=()=>{pause(true);show(1)};
 by('notePrev').onclick=()=>{pause(true);show(-1)};
 by('notePlay').onclick=()=>pause(!notePaused);
 el.addEventListener('focusin',e=>{if(e.target.closest('article'))pause(true)});
 show(0);
 noteTimer=setInterval(()=>{
  if(!el.isConnected){clearInterval(noteTimer);return}
  if(!notePaused&&!document.hidden&&mode===0&&!el.matches(':hover')&&!one('dialog[open]')&&el.getBoundingClientRect().bottom>0&&el.getBoundingClientRect().top<innerHeight)show(1)
 },15000)
}
/*HOME_MODULE*/
function homeTools(view){
 const m=data.metrics,q=data.quality.verification;
 const lead='<strong>'+num(m.programs)+' programs · '+num(m.verified||0)+' expert-verified · '+num(q.registry_confirmed||0)+' confirmed by an active trial record · '+num(q.registry_stopped||0)+' with stopped trials</strong>';
 const stamp=new Date(data.updated);
 const valid=Number.isFinite(stamp.getTime())&&String(data.updated).includes('T');
 const fmt=utc=>stamp.toLocaleString('en-US',{month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit',second:'2-digit',timeZoneName:'short',...(utc?{timeZone:'UTC'}:{})});
 const clock=valid?'<time id="ndaTime" datetime="'+E(stamp.toISOString())+'">'+E(fmt(false))+'</time> <button style="background:transparent;border:none;color:#096859;text-decoration:underline;cursor:pointer;padding:6px" id="ndaZone">Show UTC</button>':E(data.updated||'Unavailable');
 const dateLine='<div class="edLine edDate"><span>Alzheimer’s disease research</span><span>Dataset updated '+clock+(valid&&Date.now()-stamp>48*3600000?' <strong style="color:#99422b">Snapshot over 48 hours old</strong>':'')+'</span></div>';

 const latest=feed().filter(x=>x.date&&x.type!=='Milestones'&&x.title&&/^https?:\/\//i.test(x.source)&&
   x.relevant&&x.tier!=='secondary').slice(0,4);
 const companies=orgs.filter(x=>x.drugs.length&&data.finance.some(y=>clean(canon(y.company))===clean(x.company)));
 const focus=companies[Math.floor(stamp.getTime()/86400000)%companies.length]||orgs.find(x=>x.drugs.length);
 const focusBody=focus?'<h2>'+E(focus.company)+'</h2><p>'+focus.drugs.length+' linked program'+(focus.drugs.length===1?'':'s')+' · '+E([...new Set(focus.drugs.map(x=>x.family))].slice(0,3).join(' / '))+'</p><div class="edLine">'+action('spotlight','Company profile →')+'<a href="research/?company='+encodeURIComponent(focus.company)+'">Equity research ↗</a></div>':pageLink(2,'Browse companies →');
 const mainStages=['Preclinical','Phase 1','Phase 2','Phase 3'];
 const groups=mainStages.map(k=>[k,data.science.filter(x=>phaseBand(x.stage)===k).length]);
 const others=count(data.science.filter(x=>!mainStages.includes(phaseBand(x.stage))),x=>x.stage);
 const totalOther=others.reduce((t,p)=>t+p[1],0);
 const maxCount=Math.max(1,totalOther,...groups.map(x=>x[1]));
 function bar(k,n){return '<span>'+E(k)+'</span><i><u style="width:'+100*n/maxCount+'%"></u></i><b>'+num(n)+'</b>'}
 const chart=groups.map(([k,n])=>'<a class="hBar" href="#atlas/programs?phase='+encodeURIComponent(k)+'">'+bar(k,n)+'</a>').join('')+
 (totalOther?'<details class="hOther"><summary class="hBar">'+bar('Other stages ▾',totalOther)+'</summary>'+others.map(([k,n])=>pageLink(1,k+' · '+n,'?phase='+encodeURIComponent(k))).join('')+'</details>':'');
 site.innerHTML=`
 <div class="hWrap toolsIntro"><h1>${E(pages[mode])}</h1><p><a href="#atlas/home">← Home</a> · <a href="#atlas/research-tools">Research tools</a> · <a href="#atlas/trends">Intelligence trends</a> · <a href="#atlas/workspace">Personal feed</a> · <a href="#atlas/compare">Compare drugs</a> · <a href="#atlas/mechanisms">Mechanism explorer</a></p></div>
 <div id="ndaDiscover"></div>
 <div class="hWrap" id="archiveTools">
 <div class="hGrid" data-tool-view="research" style="margin-bottom:20px">
 <section class="hCard hStage"><small>Compared approaches　 /　 Amyloid</small><h2>From soluble amyloid to protofibrils</h2><p>Compare solanezumab and lecanemab. Which changes in binding and patient selection matter for interpreting the results?</p><div class="edLine"><a href="failures/M01/">Read the comparison →</a>${pageLink(3,'All comparisons ↗')}</div></section>
 <section class="hCard"><small>Trial design</small><h2>Which risks remain?</h2><p>Explore twelve questions about exposure, patient selection, safety and other risks for each program.</p><div class="edLine"><a href="scorecards/">Design assessments →</a><a href="readouts/">Readout ledger ↗</a></div></section>
 </div>
 <div class="hGrid" data-tool-view="research compare">
 <section class="hCard hStage" data-tool-view="compare"><div class="hLine"><small>Pipeline overview</small>${pageLink(1,'View all ↗')}</div><h2>Recorded stages</h2><p>Includes historical programs. ${num(data.science.length-(q.registry_confirmed||0)-(m.verified||0))} records lack a current registry confirmation.</p>${chart}
 <div class="hLine hMinor">${tool('Preclinical',num(m.preclinical)+' preclinical records')}${action('families','By mechanism →')}</div></section>
 <div data-tool-view="research">${feature()}</div></div>
 <a href="releases/" data-tool-view="research" class="hFite"><div><small>Data library　 /　 Quarterly editions</small><h2>Download the evidence report and datasets</h2></div><span>↗</span></a>
 <div class="hGrid hLower" data-tool-view="trends research workspace"><section class="hLatest" data-tool-view="trends"><div class="hLine"><h2>Latest intelligence</h2>${pageLink(4,'All updates →')}</div>
 ${latest.map(newsRow).join('')||'<p>No dated updates in this snapshot.</p>'}
 <div class="edLine">${pageLink(4,'Trial milestones →','?group=Milestones')}${tool('Weekly digest report','Weekly report')}</div></section>
 <div class="hStack" data-tool-view="research workspace"><section class="hCard" data-tool-view="research"><small>Company spotlight</small>${focusBody}</section>
 <section class="hCard hBrief" data-tool-view="workspace"><small>Weekly newsletter</small><h2>Follow the research that matters to you.</h2><p>Choose topics or companies in your account’s email settings. Select weekly delivery and save your preferences.</p><div class="edLine">${action('space','Saved searches & workspace')}${action('account','Account & alerts →')}${tool('Weekly digest report','Read the report')}</div></section></div></div>
 <div class="hTools" data-tool-view="research">${line('Research tools','<a href="research/">Equity research ↗</a>'+tool('Financial health')+tool('Compare issuers')+tool('Deal economics')+action('tools','All tools'))}</div>
 ${dateLine}</div>`;
 try{startDiscovery(view)}catch(error){console.error(error);by('ndaDiscover').innerHTML='<a href="#atlas/therapies">Explore mechanisms →</a>'}
 const spot=site.querySelector('[data-ed=spotlight]');
 if(spot)spot.onclick=()=>company(focus);
 const mechanisms=site.querySelector('[data-ed=families]');
 if(mechanisms)mechanisms.onclick=()=>sheet('Programs by mechanism',bars(data.science,'family',true));
 let utc=false;
 if(valid)by('ndaZone').onclick=()=>{utc=!utc;by('ndaTime').textContent=fmt(utc);by('ndaZone').textContent=utc?'Show local':'Show UTC'};
 site.querySelectorAll('[data-tool-view]').forEach(el=>el.hidden=!el.dataset.toolView.split(' ').includes(view));
 if(view==='research')wireNotes();else clearInterval(noteTimer)
}
function home(){
 const m=data.metrics,q=data.quality.verification,b=discovery.briefing||{},sr=data.scientific_review;
 const day=data.updated.slice(0,10),epoch=Date.parse(day)/86400000;
 const choice=(id,items,label)=>'<label class="homeSelect">'+label+' <select id="'+id+'">'+items.map(x=>'<option>'+E(x)+'</option>').join('')+'</select></label>';
 const paths=discovery.paths.map(p=>({key:p.key,name:p.name,count:discovery.programs.filter(x=>x.groups[p.key]).length}));
 const questions=[['Why did an approach fail?','evolution/'],['Which targets are being developed?','#atlas/mechanisms'],['Which companies are closest to a readout?','intelligence/#calendar'],['How does a drug’s design differ from its peers?','#atlas/compare'],['How exposed is a company to Alzheimer’s?','equity/'],['What evidence changed between releases?','lab/today.html']];
 site.innerHTML=`
 <section class="hHero conciseHero"><div class="hWrap"><h1>Alzheimer’s drug development</h1><p>See why treatments failed, compare the next generation of drugs and explore which companies have the most at stake.</p><form id="homeSearchForm" role="search"><label for="homeSearch" class="homeSearchLabel">Search drugs, companies, targets, trials or evidence</label><div class="homeSearchRow"><input id="homeSearch" type="search" autocomplete="off" placeholder="e.g. amyloid, Acumen, NCT06335173"><button type="submit">Search all</button></div><div id="homeSuggestions" aria-live="polite"></div></form><div class="researchPaths" role="group" aria-label="Research shortcuts"><a href="#atlas/therapies">Therapeutic Atlas</a><a href="#atlas/compare">Compare drugs</a><a href="equity/">Company research</a></div><p class="homeQuick"><a href="#atlas/programs">Drug pipeline</a> · <a href="#atlas/guide">User guide</a></p></div></section>
 <div class="hWrap homeLanding">
 <section class="homeBlock"><div class="homeHeading"><div><h2>What matters now</h2><p>Evidence-linked developments · snapshot ${E(b.asof||day)}</p></div><a href="intelligence/">All intelligence →</a></div><div class="homeControls">${choice('homeTopic',['All','Clinical','Scientific','Commercial'],'Topic')}${choice('homePeriod',['Latest day','Last 7 days','Last 30 days'],'Period')}</div><div id="homeNews" aria-live="polite"></div><p class="homeNote"><a href="lab/today.html">What changed between collection runs →</a> · Publication dates are not detection times. Screening context is not independently verified.</p><div class="homeSplit"><article class="briefCard"><h3>Upcoming catalysts</h3><div class="homeControls">${choice('homeHorizon',['30','60','90'],'Days')}${choice('homeCatalyst',['All','Clinical completion','Company guidance'],'Type')}</div><div id="homeTimeline" aria-live="polite"></div><a href="intelligence/#calendar">Full catalyst calendar →</a></article><article class="briefCard"><h3>Scientific discovery</h3><div class="homeControls">${choice('homeInsightType',['FITE comparison','Field note'],'View')}<button id="homeNextInsight">Next</button></div><div id="homeInsight" aria-live="polite"></div></article></div></section>
 <section class="homeBlock"><div class="homeHeading"><div><h2>Explore therapeutic evolution</h2><p>Ten mechanism groups, linked to the recorded programs and evidence.</p></div><a href="#atlas/therapies">Therapeutic Atlas →</a></div><div class="homeMechanismMap"><div class="mechanismGrid">${paths.map(p=>'<button type="button" data-mechanism="'+E(p.key)+'" aria-pressed="false"><span>'+E(p.name)+'</span><b style="border-bottom:3px solid #168572;padding-inline-end:'+Math.round(68*p.count/Math.max(1,...paths.map(z=>z.count)))+'px">'+p.count+'</b></button>').join('')}</div></div><div id="homeMechanism" aria-live="polite"></div><p class="homeNote">Programs may map to several mechanisms. Historical and unverified entries are included.</p><details class="pipelineOverview" open><summary>Explore the drug pipeline</summary><div class="homeControls">${choice('homeDimension',['Stage','Mechanism','Modality','Status','Company type'],'Group by')}</div><div id="homeBars" class="overviewBars" aria-live="polite"></div><p class="homeNote">Phase totals include subphases and historical records, including stopped programs. Use Status for program status. Trial recruitment and clinical outcomes are separate.</p></details></section>
 <section class="homeBlock"><div class="homeHeading"><div><h2>Company intelligence</h2><p>Explore developers by dated market capitalization.</p></div><a href="equity/">Company research →</a></div><form action="/equity/" class="homeControls"><label>Company <input name="company" required placeholder="Exact company name"></label><button>Open profile</button></form><button id="homeCapLoad">Explore market caps</button><div id="homeCaps" aria-live="polite"></div><p class="homeNote">Unknown values remain unknown; no live prices implied.</p></section>
 <section class="homeBlock"><div class="homeHeading"><div><h2>Continue exploring</h2><p id="homeQuestion"></p></div><button id="homeNextQuestion">Next question</button></div><div id="homePersonal" aria-live="polite"></div><p><a href="#atlas/guide">Examples and user journeys →</a> · <a href="#atlas/workspace">Personal research feed →</a> · ${action('space','Workspace')} · ${action('account','Sign in · Alerts')}</p><details class="valueExplain"><summary>How is this different from a clinical trial registry?</summary><p>The Atlas connects trial records with drug histories, mechanisms, scientific setbacks, company finances and source-linked intelligence. It complements primary registries and publications, and distinguishes recorded facts from interpretation and unresolved evidence.</p></details></section>
 <section class="homeBlock coverageBlock"><div class="homeHeading"><div><h2>Coverage & evidence</h2></div><a href="quality/">Verification details →</a></div><div class="coverageGrid"><div><b>${num(m.programs)}</b><span>Drug programs</span></div><div><b>${paths.length}</b><span>Mechanisms</span></div><div><b>${num(q.registry_confirmed||0)}</b><span>Active registry-confirmed records</span></div><div><b>${sr?num(sr.baseline_with_checked_trial_facts):'—'}</b><span>Baseline programs with checked trial facts</span></div></div><p class="homeNote">US-approved treatment records: ${Object.entries(data.approved_treatment_types||{}).map(([k,v])=>E(k)+': '+num(v)).join(' · ')||'Not reported'}. <a href="library/">Drug profiles</a>.</p><p class="homeNote">${sr?num(sr.baseline_cohort)+' historical baseline records; '+num(sr.baseline_no_qualifying_trial_facts)+' lack qualifying trial facts. '+num(sr.proposed_machine_reviewed)+'/'+num(sr.proposed_comparisons)+' proposed FITE comparisons rule-reviewed. ':''}Registry facts are not proof of efficacy or expert approval. Expert-verified programs: ${num(m.verified||0)} (historical authorized reviews only). <a href="quality/#autonomous-scientific-review">Verification details</a> · <a href="evolution/methods/">Evidence labels</a></p></section>
 <div class="homeFooter"><a href="#atlas/research-tools">Field notes & research tools</a><a href="#atlas/trends">Intelligence trends</a><span>Snapshot: ${E(data.updated)}${String(data.updated).includes('T')?'':' UTC'}</span></div></div>`;
 const selectedTopic=()=>by('homeTopic').value, period=()=>({'Latest day':0,'Last 7 days':6,'Last 30 days':29})[by('homePeriod').value];
 const drawNews=()=>{
  const rows=(b.developments||[]).filter(r=>(selectedTopic()==='All'||r.topic===selectedTopic())&&epoch-Date.parse(r.date)/86400000>=0&&epoch-Date.parse(r.date)/86400000<=period()).sort((a,b)=>Number(a.tier==='secondary')-Number(b.tier==='secondary')||b.date.localeCompare(a.date));
  const brief=r=>{
   const headline=r.title.replace(/^[“"][^”"]{10,120}[”"]\s*(?:…|\.{3})\s*(?=.{32,})/,'');

   const split=r.category==='Scientific publication'?headline.match(/^(.{36,115}): (.{24,})$/):null;
   const context=split?'Study details · '+split[2]:r.tier==='secondary'?'Secondary report. Confirm the original announcement before relying on it.':r.why;
   return '<h3>'+E(split?split[1]:headline)+'</h3><p class="eventContext">'+E(context)+'</p>';
  };
  by('homeNews').innerHTML=rows.length?rows.slice(0,4).map(r=>'<article class="homeEvent"><div class="briefmeta">'+E(r.date+' · '+r.category+' · '+r.tier)+'</div>'+brief(r)+'<details><summary>Context and limitations</summary><p>'+E(r.tier==='secondary'||r.category==='Scientific publication'?r.why+' ':'')+'<b>Next:</b> '+E(r.next)+'</p></details>'+ref(r.source,/^https?:\/\/news\.google\.com\//i.test(r.source)?'Secondary report via Google News':r.tier==='primary'?'Primary source':'Read report')+(r.company?' · <a href="equity/?company='+encodeURIComponent(r.company)+'">'+E(r.company)+'</a>':'')+'</article>').join('')+'<p class="homeNote">Showing '+Math.min(rows.length,4)+' of '+rows.length+' developments · Original sources first.</p>':'<p>No eligible source-dated developments in this window. Try a longer period or open the full feed.</p>';
 };
 if(!(b.developments||[]).some(r=>r.date===day)){by('homePeriod').value='Last 7 days';if(!(b.developments||[]).some(r=>epoch-Date.parse(r.date)/86400000<=6))by('homePeriod').value='Last 30 days'}
 by('homeTopic').onchange=by('homePeriod').onchange=drawNews;drawNews();
 const drawTimeline=()=>{
  const end=epoch+Number(by('homeHorizon').value),kind=by('homeCatalyst').value;
  const rows=(b.timeline||[]).filter(r=>(kind==='All'||r.kind===kind)&&Date.parse(r.earliest)/86400000<=end&&Date.parse(r.latest)/86400000>=epoch).sort((a,b)=>a.latest.localeCompare(b.latest));
  by('homeTimeline').innerHTML=rows.length?'<ol class="homeTimeline">'+rows.slice(0,3).map(r=>'<li><small>'+E(r.date)+' · '+E(r.precision==='month'?'Month-only estimate':r.precision==='window'?'Guidance window; may extend beyond filter':'Estimated date')+'</small><strong>'+E(r.title)+'</strong><span>'+E(r.basis)+' · '+ref(r.source,'Source')+'</span></li>').join('')+'</ol><small>Showing '+Math.min(rows.length,3)+' of '+rows.length+' overlapping milestones.</small>':'<p>No eligible sourced milestone in this window.</p>';
 };
 by('homeHorizon').onchange=by('homeCatalyst').onchange=drawTimeline;drawTimeline();
 let insightOffset=0;library=buildNotes();
 const drawInsight=()=>{const notes=by('homeInsightType').value==='Field note', pool=notes?library:discovery.cases.filter(x=>!x.pending),r=pool[(epoch+insightOffset)%Math.max(1,pool.length)];by('homeInsight').innerHTML=!r?'<p>No eligible item in this snapshot.</p>':notes?'<h4>'+E(r.title)+'</h4><p>'+E(r.body)+'</p>'+action('home-note:'+library.indexOf(r),'Interactive figure & sources'):'<h4>'+E(r.earlier.split(';')[0])+' → '+E(r.alternative.split(';')[0])+'</h4><p>'+E(r.observation)+'</p><p>Association and design differences do not establish causation.</p><a href="failures/'+E(r.id)+'/">Comparison, hypothesis & evidence →</a>'};
 by('homeNextInsight').onclick=()=>{insightOffset++;drawInsight()};by('homeInsightType').onchange=()=>{insightOffset=0;drawInsight();if(!updates&&by('homeInsightType').value==='Field note')ensureFeed().then(()=>{if(mode===0&&by('homeInsightType')?.value==='Field note'){library=buildNotes();drawInsight()}}).catch(()=>{})};drawInsight();
 function mechanism(key){const p=discovery.paths.find(x=>x.key===key);if(!p)return;site.querySelectorAll('[data-mechanism]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.mechanism===key)));const rows=discovery.programs.filter(x=>x.groups[key]);by('homeMechanism').innerHTML='<h3>'+E(p.name)+'</h3><p>'+E(p.q)+'</p><p>'+E(p.latest)+'</p><div class="edLine"><a href="#atlas/therapies?path='+encodeURIComponent(key)+'">Biology, evolution and FITE →</a>'+rows.slice(0,3).map(x=>'<a href="drugs/'+E(x.id)+'/">'+E(x.asset)+'</a> '+pickButton(x.id)).join('')+'</div>'}
 site.querySelectorAll('[data-mechanism]').forEach(el=>el.onclick=()=>mechanism(el.dataset.mechanism));if(paths.length)mechanism(paths[0].key);
 const dims={'Stage':['phase',x=>phaseBand(x.stage)],'Mechanism':['group',x=>x.family],'Modality':['modality',x=>x.modality],'Status':['status',x=>x.status],'Company type':['sponsorType',sponsorType]};
 const drawBars=()=>{const [key,fn]=dims[by('homeDimension').value],rows=count(data.science,x=>fn(x)||'Unknown').sort((a,b)=>key==='phase'?stageRank(a[0])-stageRank(b[0])||a[0].localeCompare(b[0]):b[1]-a[1]),max=Math.max(1,...rows.map(x=>x[1]));by('homeBars').innerHTML=rows.map(([label,n])=>'<a href="#atlas/programs?'+key+'='+encodeURIComponent(label)+'"><span>'+E(label)+'</span><i><u style="width:'+Math.round(100*n/max)+'%"></u></i><b>'+n+'</b></a>').join('')};by('homeDimension').onchange=drawBars;drawBars();
 by('homeCapLoad').onclick=()=>{capState==='error'&&(capState='idle');drawHomeCaps();loadCaps()};if(capState==='ready')drawHomeCaps();
 let questionOffset=0;const drawQuestion=()=>{const [label,href]=questions[(epoch+questionOffset)%questions.length];by('homeQuestion').innerHTML='<a href="'+href+'">'+E(label)+' →</a>'};drawQuestion();by('homeNextQuestion').onclick=()=>{questionOffset++;drawQuestion()};
 const personal=()=>{if(mode!==0||!by('homePersonal'))return;const following=discovery.paths.filter(p=>preferences.follow.includes(p.key)),recent=preferences.remember?preferences.recent.map(id=>discovery.programs.find(x=>x.id===id)).filter(Boolean):[];by('homePersonal').innerHTML=(following.length?'<p><b>Followed mechanisms:</b> '+following.map(p=>'<a href="#atlas/therapies?path='+encodeURIComponent(p.key)+'">'+E(p.name)+'</a>').join(' · ')+'</p>':'')+(recent.length?'<p><b>Recently viewed:</b> '+recent.map(p=>'<a href="drugs/'+E(p.id)+'/">'+E(p.asset)+'</a>').join(' · ')+'</p>':'')+(!following.length&&!recent.length?'<p>Choose topics to follow and optionally enable recent history in your personal feed.</p>':'')+'<p class="homeNote">'+(cloud?'Using account-synced preferences.':'Using browser preferences; history is opt-in.')+'</p>'};personal();drawHome=personal;
 const search=by('homeSearch'),suggest=by('homeSuggestions');let searchTimer;const drawSearch=()=>{const term=clean(search.value);if(term.length<2){suggest.innerHTML='';return}const hit=x=>term.split(/\s+/).every(t=>clean(x).includes(t));const drugs=data.science.filter(x=>hit([x.asset,x.target,x.company,x.id,x.moa,...(x.studyLinks||[])].join(' '))).slice(0,5),companies=orgs.filter(x=>hit([x.company,x.ticker].join(' '))).slice(0,4),mechanisms=paths.filter(x=>hit(x.name)).slice(0,3);
 const group=(name,items)=>items.length?'<h4>'+name+'</h4>'+items.join(''):'';
 suggest.innerHTML=group('Drugs / targets / trials',drugs.map(x=>'<div><a href="drugs/'+E(x.id)+'/">'+E(x.asset)+' · '+E(x.stage)+'</a> '+pickButton(x.id)+'</div>'))+group('Companies',companies.map(x=>'<div><a href="equity/?company='+encodeURIComponent(x.company)+'">'+E(x.company)+'</a></div>'))+group('Mechanisms',mechanisms.map(x=>'<div><a href="#atlas/therapies?path='+encodeURIComponent(x.key)+'">'+E(x.name)+'</a></div>'))+group('Evidence & developments',(updates?.records||[]).filter(x=>hit([x.title,x.company,x.kind,x.date].join(' '))).slice(0,5).map(x=>'<div>'+ref((x.sources||[])[0]?.url,x.title)+' <small>'+E(x.date||'Undated')+'</small></div>'))+'<p>Search all includes the full indexed literature, news and filing records.</p>'};
 search.oninput=()=>{drawSearch();clearTimeout(searchTimer);if(search.value.trim().length>=2&&!updates)searchTimer=setTimeout(()=>ensureFeed().then(()=>{if(search.isConnected)drawSearch()}).catch(()=>{if(search.isConnected)suggest.insertAdjacentText('beforeend',' Evidence feed unavailable; try Search all later.')}),250)};
 by('homeSearchForm').onsubmit=e=>{e.preventDefault();command('search:'+search.value.trim())};
 clearInterval(noteTimer)
}
function sponsorType(x){
 const types=orgs.filter(o=>o.drugs.some(d=>d.id===x.id)).map(o=>o.classification||'Unknown');
 const unique=[...new Set(types)];return unique.length>1?'Mixed / multiple':unique[0]||'Unknown'
}
function drawHomeCaps(){
 const el=by('homeCaps');if(!el)return;
 if(capState!=='ready'){el.textContent=capState==='error'?'Market-cap data unavailable. Click to retry.':'Loading dated estimates…';return}
 el.innerHTML='<div class="overviewBars">'+capBands.map(([key,label])=>{const n=orgs.filter(o=>capBand(capFor(o))===key).length;return '<a href="#atlas/developers?cap='+encodeURIComponent(key)+'"><span>'+E(label)+'</span><i><u style="width:'+Math.round(100*n/Math.max(1,orgs.length))+'%"></u></i><b>'+n+'</b></a>'}).join('')+'</div><p class="homeNote">Click a band to filter the company directory. '+orgs.filter(o=>validCap(capFor(o))).length+' of '+orgs.length+' organizations have a dated estimate.</p>'
}
function bars(rows,k,jump=false){
 const a=count(rows,x=>x[k]).sort((x,y)=>k==='stage'?stageRank(x[0])-stageRank(y[0]):y[1]-x[1]);
 return a.map(([label,n])=>'<button class="edBarRow" data-ed="'+(jump?'jump:':k==='stage'?'phase:':'group:')+E(label)+'"><span>'+E(label)+'</span><i><u style="width:'+100*n/Math.max(...a.map(x=>x[1]))+'%"></u></i><b>'+n+'</b></button>').join('')
}
// data/feed.json is the only source of updates: deduplicated and dated by scripts/unified_db.py.
const feedTypes={Company:'News',Financial:'Filings',Publication:'Literature','Clinical trial':'Registry',Deal:'Deals'};
let stream,feedPending;
function ensureFeed(){
 if(updates)return Promise.resolve(updates);
 if(!feedPending)feedPending=fetch('data/feed.json',{signal:AbortSignal.timeout(15000)}).then(r=>{if(!r.ok)throw Error('Feed unavailable');return r.json()}).then(f=>{if(!Array.isArray(f.records))throw Error('Invalid feed');updates=f;window.ndaCanonicalFeed=f;return f}).catch(e=>{feedPending=null;throw e});
 return feedPending;
}

function feed(){
 if(!updates)return [];
 return stream??=updates.records.map(({kind,...x})=>({...x,type:feedTypes[kind]||kind,source:x.sources[0].url,alert:x.flagged}))
}
function newsRow(x){x={...x,title:briefTitle(x)};return '<article class="edNews"><small>'+E(x.date||'Undated')+' · '+E(x.channel||x.type)+(x.alert?' · Unconfirmed lead':'')+'</small><h3>'+ (ref(x.source,x.title+' →')||E(x.title))+'</h3>'+(x.summary?'<p>'+E(x.summary)+'</p>':'')+(x.implication?'<p><strong>Equity research:</strong> '+E(x.implication)+'</p>':'')+(x.sources.length>1?'<small>'+x.sources.slice(1).map(s=>ref(s.url,'Additional source ↗')).join(' · ')+'</small>':'')+'</article>'}
const canon=name=>data.canonical[name]||name;
function organizations(){
 const known=v=>v&&!/not verified|unknown/i.test(v)?v:'';
 // Registry labels, legal forms and divisions of one company share one entry.
 const map=new Map;
 for(const c of data.companies){const name=canon(c.company),k=clean(name),old=map.get(k);map.set(k,{...c,...old,company:name,country:known(old?.country)||known(c.country),drugs:[]})}
 for(const r of D['Company Index'].rows){const name=canon(r[0]),k=clean(name);map.set(k,{...(map.get(k)||{company:name,drugs:[]}),listing:r[11],ticker:r[7]})}
 for(const x of data.science)for(const name of x.company.split(' / ')){const label=canon(name.trim()),k=clean(label);if(!map.has(k))map.set(k,{company:label,drugs:[]});const c=map.get(k);if(!c.drugs.includes(x))c.drugs.push(x)}
 for(const c of map.values()){
  const record=data.organizationMeta?.[c.company]||{};
  c.classification=record.classification||'Classification unreported';c.classificationStatus=record.classification_status;
  c.registryCount=record.trial_count;c.sources=record.source||{};
  c.country=known(record.country)||c.country;c.ticker=record.ticker||c.ticker;c.listing=known(record.listing)||c.listing;
 }
 return [...map.values()].sort((x,y)=>y.drugs.length-x.drugs.length||x.company.localeCompare(y.company))
}
function profile(type,id){
 if(!toolsReady)pfToast('Loading the evidence record…');
 prepare(()=>{pfOpenProfile(type,id);const d=by('pf-dialog');d.classList.add('edProfile');d.addEventListener('close',()=>d.classList.remove('edProfile'),{once:true})});
}
function company(x){
 if(!updates)return ensureFeed().then(()=>company(x)).catch(()=>pfToast("Company updates temporarily unavailable; retry."));
 const k=clean(x.company),same=v=>clean(canon(v||''))===k,latest=data.finance.filter(y=>same(y.company)).sort(dates)[0];
 const years=[...new Map(data.finance.filter(y=>same(y.company)&&y.cash!=null).sort(dates).map(y=>[y.date,y])).values()].slice(0,5);
 const chart=years.length>1?'<h3>Cash at period end</h3>'+years.map(y=>'<div class="edMoney"><span>'+E(y.date)+'</span><i style="width:'+100*y.cash/Math.max(1,...years.map(z=>z.cash))+'%"></i><span>'+money(y.cash)+'</span></div>').join('')+'<p>Cash only. Marketable securities may be separate.</p>':'';
 const stories=feed().filter(y=>y.companies.some(same)).slice(0,4);
 const deals=data.deals.filter(y=>[y.buyer,y.seller].some(same));
 sheet(x.company,'<p>'+E([x.country,x.listing,latest?.ticker||x.ticker].filter(v=>v&&!/unknown|not verified/i.test(v)).join(' · ')||'Directory record')+'</p><p>'+E(x.classification||'Classification unreported')+' · '+E(x.classificationStatus||'Classification not independently verified')+'</p><div class="edLine">'+'<a href="equity/?company='+encodeURIComponent(x.company)+'">Open company page →</a><a href="research/?company='+encodeURIComponent(x.company)+'">Valuation worksheet</a>'+action('full:'+x.company,'Full profile & follow')+action('related:'+x.company,'Find related records')+'</div><h3>Programs · '+x.drugs.length+'</h3>'+x.drugs.map(r=>'<div class="edLine">'+action('drug:'+r.id,r.asset)+' <a href="drugs/'+encodeURIComponent(r.id)+'/">Evidence ↗</a>'+' '+E(r.stage)+' · '+E(r.family)+' '+pickButton(r.id)+'</div>').join('')+
 '<p>Includes known aliases and divisions of this company.</p><h3>Reported financials</h3>'+(latest?'<p>'+E(latest.date)+' · Cash '+money(latest.cash)+' · R&D '+money(latest.rd)+' ('+E(latest.period)+')</p>'+ref(latest.source,'Filing data →'):'No matched financial record.')+
 chart+'<details><summary>Transactions ('+deals.length+')</summary>'+deals.map(y=>'<p>'+E([y.kind,y.date,y.asset,y.total].join(' · '))+' '+ref(y.source)+'</p>').join('')+'</details><h3>Latest coverage</h3>'+(stories.map(newsRow).join('')||'No exact matches.'))
}
let params,orgs;
const capBands=[['Nano','Nano · under $50m'],['Micro','Micro · $50m–under $250m'],['Small','Small · $250m–under $2bn'],['Mid','Mid · $2bn–under $10bn'],['Large','Large · $10bn–under $200bn'],['Mega','Mega · $200bn and above'],['Unknown','Unknown / not reported']];
const validCap=c=>Number.isFinite(c?.cap)&&c.cap>0&&/^\d{4}-\d{2}-\d{2}$/.test(c.date||'');
const capBand=c=>!validCap(c)?'Unknown':c.cap<50?'Nano':c.cap<250?'Micro':c.cap<2000?'Small':c.cap<10000?'Mid':c.cap<200000?'Large':'Mega';
let capState='idle',capByName=new Map();
const capFor=x=>capByName.get(x.company);
function capControls(){
 const disabled=capState==='ready'?'':' disabled';
 const select=(id,label,key,options)=>'<select id="'+id+'" aria-label="'+label+'"'+disabled+'><option value="">'+label+'</option>'+options.map(([v,n])=>'<option value="'+E(v)+'" '+(params.get(key)===v?'selected':'')+'>'+E(n)+'</option>').join('')+'</select>';
 return select('edCap','All market caps','cap',capBands)+select('edCapSort','Default order','capSort',[['desc','Largest market cap first'],['asc','Smallest market cap first']]);
}
function loadCaps(){
 if(capState!=='idle')return;
 capState='loading';
 fetch('data/release-quality.json',{signal:AbortSignal.timeout(12000)}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{
 if(!d.organizations||typeof d.organizations!=='object')throw Error();
 capByName=new Map(Object.values(d.organizations).filter(x=>x.name&&validCap(x.cap)).map(x=>[x.name,x.cap]));
 capState='ready';
 }).catch(()=>{capState='error'}).finally(()=>{if(mode===2)catalogPage();if(mode===0)drawHomeCaps()});
}
function capLabel(x){
 if(capState!=='ready')return '';
 const c=capFor(x);if(!validCap(c))return '<br><small>Cap: not reported</small>';
 const value=c.cap>=1000?'$'+(c.cap/1000).toLocaleString('en-US',{maximumFractionDigits:2})+'bn':'$'+c.cap.toLocaleString('en-US',{maximumFractionDigits:1})+'m';
 return '<br><small>'+E(capBand(c)+' · '+value+' · '+c.date)+'</small>';
}
function put(key,v){if(v)params.set(key,v);else params.delete(key);last='#atlas/'+sections[mode]+(params.size?'?'+params:'');history.replaceState(null,'',last);pageSize=32}
function catalogPage(){
 const i=mode,g=params.get('group')||'',ph=params.get('phase')||'';
 if(i===2)loadCaps();
 const configs={
 1:['Drug pipeline','Explore candidates across development stages, including historical programs.',[...new Set(data.science.map(x=>x.family))].sort(),'All mechanisms','<a href="evidence/">Evidence directory</a><a href="readouts/">Readout ledger</a><a href="#atlas/compare">Compare two drugs</a>'+tool('Trial monitor')+tool('Outcome plots')+tool('World map')+tool('Preclinical','Preclinical watch')+action('fulltable','Advanced table & saving')],
 2:['Companies','Explore organizations and their linked programs. Open Company research for the full analyst page, or use Quick overview for a compact summary.',[...new Set(orgs.map(x=>x.country).filter(Boolean))].sort(),'All countries','<a href="equity/">Company research →</a><a href="research/">Valuation worksheet</a>'+tool('Financial health')+tool('Compare issuers')+tool('Deal economics')+tool('Companies','Company index')+tool('Business development & licensing','Licensing')]
 };
 const [name,note,choices,label,links]=configs[i];
 const drugFilters=i===1?opt('All modalities',[...new Set(data.science.map(x=>x.modality||'Unknown'))].sort(),params.get('modality')).replace('edGroup','edModality')+opt('All company types',[...new Set(data.science.map(sponsorType))].sort(),params.get('sponsorType')).replace('edGroup','edSponsorType'):'';
 const orgFilters=i===2?opt('All organization roles',[...new Set(orgs.map(x=>x.classification))].sort(),params.get('role')).replace('edGroup','edRole')+opt('All source coverage',['Linked programs','Collected newsroom','Matched filing','Official pipeline'],params.get('coverage')).replace('edGroup','edCoverage'):'';
 const grades=i===1?'<select id="evGrade" aria-label="Evidence status"><option value="">All evidence states</option>'+[...new Set(Object.values(data.evidenceMarks).map(x=>x.label))].sort().map(t=>'<option '+(params.get('grade')===t?'selected':'')+'>'+t+'</option>').join('')+'</select>':'';
 site.innerHTML='<div class="edIntro"><small>NEURODRUG ATLAS &nbsp; / &nbsp; '+name.toUpperCase()+'</small><h1>'+name+'</h1><p>'+note+'</p><div class="edLine">'+links+'</div></div><div class="edFilters">'+field(['','Drug, developer or target','Name, ticker or drug'][i],params.get('q')||'')+opt(label,choices,g)+(i===1?opt('All stages',[...new Set(data.science.flatMap(x=>[x.stage,phaseBand(x.stage)]))].sort((a,b)=>stageRank(a)-stageRank(b)),ph).replace('edGroup','edPhase')+opt('All statuses',[...new Set(data.science.map(x=>x.status))].sort(),params.get('status')).replace('edGroup','edStatus'):'')+grades+drugFilters+orgFilters+(i===2?capControls():'')+action('reset','Clear')+'</div>'+(i===2?'<p class="edCapNote">'+(capState==='ready'?'Market caps are dated USD estimates or authorized quotes, not live prices. Unknown values are never treated as zero. '+orgs.filter(x=>validCap(capFor(x))).length+' of '+orgs.length+' directory organizations have a dated cap.':capState==='error'?'Market-cap data unavailable; reload to retry. Other filters remain available.':'Loading dated market-cap data…')+'</p>':'')+'<div id="edResult"></div>';
 for(const [id,k] of [['evGrade','grade'],['edQuery','q'],['edGroup','group'],['edPhase','phase'],['edStatus','status'],['edModality','modality'],['edSponsorType','sponsorType'],['edRole','role'],['edCoverage','coverage'],['edCap','cap'],['edCapSort','capSort']])if(by(id))by(id).oninput=e=>{put(k,e.target.value);results()};
 results()
}
function results(){
 const i=mode,g=params.get('group'),f=params.get('phase'),s=params.get('status'),q=clean(params.get('q')).split(/\s+/);
 const sources=[null,data.science,orgs];
 filtered=sources[i].filter(x=>{
 if(g&&g!==[null,x.family,x.country][i])return false;
 if(i===1&&params.get("grade")&&data.evidenceMarks?.[x.id]?.label!==params.get("grade"))return false;
 if(i===1&&(f&&x.stage!==f&&phaseBand(x.stage)!==f||s&&x.status!==s||params.get('modality')&&(x.modality||'Unknown')!==params.get('modality')||params.get('sponsorType')&&sponsorType(x)!==params.get('sponsorType')))return false;
 if(i===2){
  if(capState==='ready'&&params.get('cap')&&capBand(capFor(x))!==params.get('cap'))return false;
  if(params.get('role')&&x.classification!==params.get('role'))return false;
  const key=params.get('coverage');
  if(key&&!({'Linked programs':x.drugs.length,'Collected newsroom':x.sources.news,'Matched filing':x.sources.filings,'Official pipeline':x.sources.pipeline})[key])return false;
 }
 const text=clean(i===1?[x.asset,...(x.aliases||[]),x.company,x.target,x.moa,x.family,x.id].join(' '):[x.company,x.ticker,x.country,...x.drugs.map(y=>y.asset)].join(' '));
 return q.every(w=>text.includes(w))
 });
 if(i===2&&capState==='ready'&&['asc','desc'].includes(params.get('capSort'))){
 const direction=params.get('capSort')==='asc'?1:-1;
 filtered.sort((a,b)=>{const x=capFor(a),y=capFor(b);return Number(validCap(y))-Number(validCap(x))||(validCap(x)&&validCap(y)?direction*(x.cap-y.cap):0)||a.company.localeCompare(b.company)});
 }
 if(i===1)filtered.sort((a,b)=>stageRank(a.stage)-stageRank(b.stage)||a.asset.localeCompare(b.asset));
 const n=filtered.length,chart=params.get('chart');
 by('edResult').innerHTML='<div class="edLine edCount"><b role="status">'+num(n)+' '+['','programs','organizations'][i]+'</b>'+(i===1?action('chart',chart?'List view':'Chart by stage')+action('compare','Compare ('+selected.size+'/4)'):'')+action('share','Copy link')+'</div>'+
 (!n?'<p>No records match these filters. Try clearing one.</p>':chart&&i===1?bars(filtered,'stage'):filtered.slice(0,pageSize).map((x,j)=>{
 if(i===2)return '<div class="edRecord">'+'<div><a class="edTitle" href="equity/?company='+encodeURIComponent(x.company)+'">'+E(x.company)+'</a><br>'+action('org:'+j,'Quick overview')+'</div>'+'<span>'+E(x.country||'Country unreported')+'</span><span>'+E(x.listing||'Listing unverified')+'<br><small>'+E(x.classification)+'</small>'+capLabel(x)+'</span><span>'+x.drugs.length+' linked program'+(x.drugs.length===1?'':'s')+'</span></div>';
 return '<div class="edRecord"><div>'+action('drug:'+x.id,x.asset,'edTitle')+'<br>'+E(x.company)+'<br><a href="drugs/'+encodeURIComponent(x.id)+'/">Assessment ↗</a> · '+E(data.evidenceMarks?.[x.id]?.label||'Unverified')+' '+(data.evidenceMarks?.[x.id]?.date?'· checked '+E(data.evidenceMarks[x.id].date):'')+'</div><span>'+E(x.family)+'</span><span>'+E(x.stage)+'<br><small>'+E(x.status)+'</small></span><label><input type="checkbox" data-pick="'+E(x.id)+'" '+(selected.has(x.id)?'checked':'')+'> Compare</label></div>'
 }).join('')+(pageSize<n?action('more','Show more ↓'):''))
}
function guide(){
 site.innerHTML='<div class="edIntro"><small>USER GUIDE</small><h1>What would you like to find?</h1><p>Select a starting point. All tools opens the full report directory from any page.</p></div>'+
 [['Neuroscience researchers','Trace failed approaches to original evidence, mechanistic rationale and unresolved scientific questions.','<a href="failures/M01/">FITE example</a> · <a href="#atlas/therapies">Therapeutic Atlas</a>'],['Healthcare equity analysts','Start with the full company profile, then assess financial position, catalysts and pipeline exposure.','<a href="equity/?company=Acumen%20Pharmaceuticals">Acumen research example</a> · <a href="research/">Valuation worksheet</a>'],['Biotech strategy & business development','Screen the landscape by mechanism, compare target and stage, and inspect transactions.','<a href="#atlas/programs">Pipeline</a> · <a href="#atlas/compare">Compare drugs side by side</a>'],['Explore the evidence','Select a dot row or filter by stage. Open a drug name for sources and trial links. Select two to four candidates to compare.',pageLink(1,'Browse programs →')+tool('Clinical evidence')],
 ['Research a company','Search by company or drug. Open the company name to go directly to the full Company research page; Quick overview shows a short summary.',pageLink(2,'Browse companies →')+tool('Compare issuers')],
 ['Interpret a setback','Compare the historical observation with a later design. Expand each pair for the hypothesis and remaining uncertainty.',pageLink(3,'Read comparisons →')],
 ['Track an event','Intelligence lists dated updates by source tier, with the trial calendar and weekly view. Calendar dates are registry estimates unless a company has given guidance.',pageLink(4,'See updates →')+tool('Alerts')],
 ['Save and revisit','Workspace stores items on this browser. For device sync, use your account and import your own local entries. Use Search to save a query.',action('space','Workspace')+'<a href="#atlas/workspace">Personal research feed & history</a>'+action('account','Account & alerts')],
 ['Inspect the data','Use the detailed guide for definitions, shortcuts and methodology. Scientific approvals still require authorized review.',tool('User Guide','Full guide')+tool('Sources')]].map(([h,p,b])=>'<section class="edHelp"><h3>'+h+'</h3><div><p>'+p+'</p><div class="edLine">'+b+'</div></div></section>').join('')
}
function science(){
 site.innerHTML='<p class="edLine"><a href="#atlas/mechanisms">Detailed mechanism explorer</a><a href="landscape/">Landscape</a></p><div id="atlasScience"><p>Opening the Atlas…</p></div>';
 const box=by('atlasScience'),key=params.get('path')||'amyloid';
 import('./therapies/section.js?v=SECTION_VERSION').then(mod=>{if(box.isConnected){box.textContent='';mod.mount(box,key)}}).catch(()=>{if(box.isConnected)site.innerHTML='<a href="therapies/">Open the full Atlas →</a>'})
}
function renderPage(i){
 close();activate(i);pageSize=32;params=new URLSearchParams(location.hash.split('?')[1]);last=location.hash||'#atlas/home';
 if(i===10&&params.has('ids')&&params.get('ids').split(',').filter(id=>data.science.some(x=>x.id===id)).length>=2){site.innerHTML='<p>Opening selected comparison…</p>';openSelected(params.get('ids').split(','));refreshTray();return}
 if(i===0)home();else if(i===5)guide();else if(i===6)science();
 else if(i>=7){
  const view=['research','trends','workspace','compare','mechanisms'][i-7];
  site.innerHTML='<div class="edIntro"><h1>'+E(pages[i])+'</h1><p role="status">Loading research tools…</p></div>';
  const revision=last;
  ensureFeed().then(()=>{if(mode===i&&last===revision)homeTools(view)}).catch(()=>{if(mode===i)site.innerHTML='<div class="edIntro"><h1>'+E(pages[i])+'</h1><p>Research data temporarily unavailable. <a href="#atlas/'+sections[i]+'">Retry</a> · <a href="intelligence/">Intelligence</a></p></div>'});
 }else catalogPage();
 refreshTray();window.scrollTo(0,0)
}
function route(){
 if(!data)return;
 const h=location.hash, i=sections.indexOf(h.split('?')[0].slice(7));
 if(h.startsWith('#atlas/')&&replaced[sections[i]])return location.replace(replaced[sections[i]](new URLSearchParams(h.split('?')[1])));
 if(h.startsWith('#atlas/')&&i>=0)renderPage(i);
 else if(!h||h==='#library'||h.startsWith('#follow=')){activate(0);home();refreshTray();last='#atlas/home'}
 else if(pfDecode(h)){if(mode>=0)classic(tab);}else renderPage(0)
}
function jump(i,args=''){const h='#atlas/'+sections[i]+args;if(location.hash===h)renderPage(i);else location.hash=h}
function command(k){
 const [a,...rest]=k.split(':'),v=rest.join(':');
 if(a==='spotlight'||a==='families')return;
 if(a==='close')return drawer.close();
 if(a==='home-note')return openNote(Number(v));
 if(a==='figure')return openNote(Number(v));
 if(a==='catalog')return catalog();
 if(a==='tools')return directory();
 if(a==='tool'&&tools.includes(v))return ensureFeed().then(()=>go(v)).catch(()=>pfToast('Research data unavailable; retry.'));
 if(a==='page')return jump(+v);
 if(a==='menu')return sheet('Navigate','<div class="edLine">'+navigation()+pageLink(5)+'</div>'+'<div class="edLine">'+action('tools','All tools')+action('space','Workspace')+action('library','Explore profiles')+action('account',by('atlasLogin')?.textContent||'Account')+'</div>');
 if(a==='return'){const y=returnY;location.hash=last;setTimeout(()=>scrollTo(0,y),80);return}
 if(a==='share'){drawer.close();pfCopy(location.href);return}
 if(a==='org')return company(filtered[+v]);
 drawer.close();
 if(a==='account')return by('atlasLogin')?.click();
 if(a==='library')return by('readerLibrary')?.click();
 if(a==='space')return ensureFeed().then(()=>prepare(()=>one('.pf-workspace-button').click())).catch(()=>pfToast('Research data unavailable; retry.'));
 if(a==='search'||a==='related')return ensureFeed().then(()=>prepare(()=>pfOpenSearch(v))).catch(()=>pfToast('Search data unavailable; retry.'));
 if(a==='full'||a==='drug')return profile(a==='drug'?'Drug':'Company',v);
 if(a==='jump'){drawer.close();return jump(1,'?group='+encodeURIComponent(v))}
 if(a==='fulltable'){
 const phase=params.get('phase')||'',family=params.get('group')||'',query=params.get('q')||'',state=params.get('status')||'';
 go('Drug pipeline','','',query);family&&(pfAdv.families=[family]);if(phase)pfAdv.stages=[stageGroup(phase)];if(state)pfAdv.statuses=[programGroup(state)];render();return
 }
 if(a==='reset')return jump(mode);
 if(a==='more'){pageSize+=32;return results()}
 if(a==='chart'){put('chart',params.get('chart')?'':'1');return results()}
 if(a==='phase'){put('phase',v);put('chart','');catalogPage();window.scrollTo(0,0);return}
 if(a==='pick')return togglePick(v);
 if(a==='clear-picks'){selected.clear();window.AtlasSelection?.write([]);return refreshTray()}
 if(a==='compare')return openSelected([...selected]);
}
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-ed]');if(b)command(b.dataset.ed);
 const l=e.target.closest?.('a[href^="#atlas/"]');if(l&&drawer.open)drawer.close();if(l&&location.hash===l.hash){e.preventDefault();route()}
});
site.onchange=e=>{const id=e.target.dataset.pick;if(id)togglePick(id,e.target.checked)};
window.addEventListener('hashchange',route);
top.hidden=site.hidden=back.hidden=true;
fetch('data/home.json',{signal:AbortSignal.timeout(9500)}).then(r=>{if(!r.ok)throw Error('Home data unavailable');return r.json()}).then(d=>{
 if(!d)throw Error('Data files unavailable');
 data=d;orgs=organizations();if(by('atlasLogin'))by('edActions').append(by('atlasLogin'));top.hidden=false;document.body.classList.add('edition');
 const mark=top.querySelector('svg').cloneNode(true);mark.setAttribute('xmlns','http://www.w3.org/2000/svg');
 const favicon=one('link[rel=icon]');if(favicon)favicon.href='data:image/svg+xml,'+encodeURIComponent(mark.outerHTML);
 if(window.atlasJump?.startsWith('#atlas/')&&!location.hash)history.replaceState(null,'',window.atlasJump);
 route();
}).catch(err=>{console.error(err);window.ndaTools?.();document.body.classList.remove('edition','hybrid');top.hidden=site.hidden=back.hidden=true;main.hidden=false;if(by('atlasLogin'))head.append(by('atlasLogin'))}).finally(()=>document.documentElement.classList.remove('ndaStarting'));
})();
