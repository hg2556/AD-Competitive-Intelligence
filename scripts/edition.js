// Progressive enhancement for the generated Pages site. The original routing layer stays intact.
;(()=>{
const E=x=>esc(String(x??'')), by=id=>document.getElementById(id), one=s=>document.querySelector(s);
const main=by('view').parentNode, head=one('.ndaBrand'), legacyNav=by('pf-navigation');
const pages=['Home','Drug Pipeline','Companies','Therapeutic Atlas','Intelligence','User Guide'];
const navigation=()=>[0,3,1,2,4].map(i=>pageLink(i)).join('')+'<a href="research/">Research</a>';
const sections=['home','programs','developers','evolution','brief','guide'];
const pageLink=(i,label=pages[i],args='')=>'<a href="#atlas/'+sections[i]+args+'">'+E(label)+'</a>';
const action=(key,label,style='')=>'<button type="button" class="'+style+'" data-ed="'+E(key)+'">'+E(label)+'</button>';
const tool=(name,label=name)=>action('tool:'+name,label);
const ref=(s,l='Source →')=>/^https?:\/\//i.test(s||'')?'<a href="'+E(s)+'" target="_blank" rel="noopener noreferrer">'+E(l)+'</a>':'';
const site=document.createElement('main'),top=document.createElement('header'),drawer=document.createElement('dialog');
site.id='folio';site.setAttribute('aria-label','Atlas research');top.id='mast';drawer.id='edDrawer';drawer.setAttribute('aria-label','Atlas tools and details');
head.before(top);main.before(site);document.body.append(drawer);
top.innerHTML='<div class="edWrap"><div class="edBar"><a class="edLogo" href="#atlas/home"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="40" height="40" aria-hidden="true" style="display:block;max-height:40px" fill="none"><path fill="#103f39" d="M46 13C43 2 25 3 22 15C12 15 5 24 8 35C0 40 0 55 8 61C5 73 14 82 24 81C28 94 46 93 46 81Z"/><g stroke="#faf9f4" stroke-width="4.5" stroke-linecap="round"><path d="M20 12Q18 29 33 30M8 35Q23 33 23 48Q23 54 16 57M46 42Q33 42 33 55M22 82Q20 67 34 67M32 20L32 30"/></g><path fill="#087667" d="M50 6A42 42 0 0 1 50 90Z"/><g stroke="#faf9f4" stroke-width="4" stroke-linecap="round"><path d="M52 7C76 22 76 74 52 89M50 48H93M50 28Q71 28 84 21M50 68Q71 68 84 75"/></g><g transform="rotate(-42 63 67)"><rect x="29" y="53" width="68" height="28" rx="14" fill="#faf9f4" stroke="#faf9f4" stroke-width="12"/><rect x="29" y="53" width="68" height="28" rx="14" stroke="#a54121" stroke-width="5"/><path d="M63 53H83A14 14 0 0 1 83 81H63Z" fill="#a54121"/></g></svg>NeuroDrug <em>Atlas</em></a><div id="edActions">'+action('search','Search')+action('space','Workspace')+action('tools','All tools')+action('menu','Menu ☰','edMobile')+'</div></div><nav aria-label="Atlas sections" id="edTabs">'+navigation()+'</nav></div>';

const back=document.createElement('div');back.id='edBack';main.before(back);
const tools=Object.values(groups).flat();
const oldGo=go,oldRestore=pfRestore,oldSync=pfSyncURL;
let data=null,extra=[],alerts=[],mode=-1,last='#atlas/home',returnY=0,pageSize=32,filtered=[],selected=new Set();
function activate(i){
 document.body.classList.toggle("hybrid",i===0);
 mode=i;main.hidden=i>=0;back.hidden=i>=0;site.hidden=i<0;
 Array.from(by('edTabs').children).forEach((a,j)=>[0,3,1,2,4,-2][j]===i?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
}
function close(){drawer.close();pfClose();by('atlasMember')?.close()}
function classic(name){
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
 const draw=()=>{const q=by('edFind').value.toLowerCase();by('edList').innerHTML='<div class="edLine">'+action('library','Explore profiles')+'<a href="library/">Research library</a>'+action('share','Copy view link')+'</div>'+Object.entries(groups).map(([g,arr])=>{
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
  view(stage,programs.filter(x=>x.stage===stage),'?phase='+encodeURIComponent(stage),[['family','Mechanisms','Which mechanisms are represented?'],...dimension.slice(1)]);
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
   const desc=[x.id||x.trial,x.company||x.buyer,x.date,x.stage,x.status,x.baseline?'Baseline only · recheck':''].filter(v=>v&&v!==title).join(' · ');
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
function home(){
 const m=data.metrics;
 const marks=data.evidenceMarks||{};
 const lead=m.verified?'<strong>'+m.verified+' verified programs · '+m.v2+' Phase 2 · '+m.v3+' Phase 3 · '+m.vpre+' preclinical</strong>':'<strong>Stage verification in progress</strong>';
 const stamp=new Date(data.updated);
 const valid=Number.isFinite(stamp.getTime())&&String(data.updated).includes('T');
 const fmt=utc=>stamp.toLocaleString('en-US',{month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit',second:'2-digit',timeZoneName:'short',...(utc?{timeZone:'UTC'}:{})});
 const clock=valid?'<time id="ndaTime" datetime="'+E(stamp.toISOString())+'">'+E(fmt(false))+'</time> <button style="background:transparent;border:none;color:#096859;text-decoration:underline;cursor:pointer;padding:6px" id="ndaZone">Show UTC</button>':E(data.updated||'Unavailable');
 const dateLine='<div class="edLine edDate"><span>Alzheimer’s disease research</span><span>Dataset updated '+clock+(valid&&Date.now()-stamp>48*3600000?' <strong style="color:#99422b">Snapshot over 48 hours old</strong>':'')+'</span></div>';

 const latest=feed().filter(x=>x.date&&x.type!=='Milestones'&&x.title&&/^https?:\/\//i.test(x.source)&&
   (x.type==='Deals'||x.type==='Filings'||/alzheimer|dementia|amyloid|tau (?:pet|protein|pathology)|neurodegenerat/i.test(x.title))).slice(0,4);
 const companies=orgs.filter(x=>x.drugs.length&&data.finance.some(y=>clean(y.company)===clean(x.company)));
 const focus=companies[Math.floor(stamp.getTime()/86400000)%companies.length]||orgs.find(x=>x.drugs.length);
 const focusBody=focus?'<h2>'+E(focus.company)+'</h2><p>'+focus.drugs.length+' linked program'+(focus.drugs.length===1?'':'s')+' · '+E([...new Set(focus.drugs.map(x=>x.family))].slice(0,3).join(' / '))+'</p><div class="edLine">'+action('spotlight','Company profile →')+'<a href="research/?company='+encodeURIComponent(focus.company)+'">Equity research ↗</a></div>':pageLink(2,'Browse companies →');
 const mainStages=['Preclinical','Phase 1','Phase 2','Phase 3'];
 const groups=mainStages.map(k=>[k,data.science.filter(x=>x.stage===k).length]);
 const others=count(data.science.filter(x=>!mainStages.includes(x.stage)),x=>x.stage);
 const totalOther=others.reduce((t,p)=>t+p[1],0);
 const maxCount=Math.max(1,totalOther,...groups.map(x=>x[1]));
 function bar(k,n){return '<span>'+E(k)+'</span><i><u style="width:'+100*n/maxCount+'%"></u></i><b>'+num(n)+'</b>'}
 const chart=groups.map(([k,n])=>'<a class="hBar" href="#atlas/programs?phase='+encodeURIComponent(k)+'">'+bar(k,n)+'</a>').join('')+
 (totalOther?'<details class="hOther"><summary class="hBar">'+bar('Other stages ▾',totalOther)+'</summary>'+others.map(([k,n])=>pageLink(1,k+' · '+n,'?phase='+encodeURIComponent(k))).join('')+'</details>':'');
 site.innerHTML=`
 <section class="hHero"><div class="hWrap"><h1>Why did Alzheimer’s<br>trials fall short?</h1>
 <p>Compare the evidence behind earlier setbacks with the design of today’s Alzheimer’s therapies.</p>
 <div class="hCtas"><a href="evolution/">Explore therapeutic evolution →</a>${pageLink(1,'Browse pipeline ↗')}</div></div></section>
 <div class="hMetrics"><div class="hWrap edLine" style="padding-block:19px">${lead} <a href="evidence/">Evidence directory ↗</a> <a href="evolution/methods/">Verification criteria ↗</a></div></div>
 <div class="hWrap">
 <div class="hGrid" style="margin-bottom:20px">
 <section class="hCard hStage"><small>FITE　 /　 Amyloid</small><h2>From soluble amyloid to protofibrils</h2><p>Compare solanezumab and lecanemab. Which changes in binding and patient selection matter for interpreting the results?</p><div class="edLine"><a href="failures/M01/">Read the comparison →</a>${pageLink(3,'All comparisons ↗')}</div></section>
 <section class="hCard"><small>Trial design</small><h2>Which risks remain?</h2><p>Explore twelve questions about exposure, patient selection, safety and other risks for each program.</p><div class="edLine"><a href="scorecards/">Design assessments →</a><a href="readouts/">Readout ledger ↗</a></div></section>
 </div>
 <div class="hGrid">
 <section class="hCard hStage"><div class="hLine"><small>Pipeline overview</small>${pageLink(1,'View all ↗')}</div><h2>Recorded stages</h2><p>Includes ${data.science.filter(x=>x.baseline).length} baseline records awaiting recheck and historical stages.</p>${chart}
 <div class="hLine hMinor">${tool('Preclinical',num(m.preclinical)+' preclinical records')}${action('families','By mechanism →')}</div></section>
 ${feature()}</div>
 <a href="releases/" class="hFite"><div><small>Data library　 /　 Quarterly editions</small><h2>Download the evidence report and datasets</h2></div><span>↗</span></a>
 <div class="hGrid hLower"><section class="hLatest"><div class="hLine"><h2>Latest intelligence</h2>${pageLink(4,'All updates →')}</div>
 ${latest.map(newsRow).join('')||'<p>No dated updates in this snapshot.</p>'}
 <div class="edLine">${pageLink(4,'Trial milestones →','?group=Milestones')}${tool('Weekly digest report','Weekly report')}</div></section>
 <div class="hStack"><section class="hCard"><small>Company spotlight</small>${focusBody}</section>
 <section class="hCard hBrief"><small>Weekly newsletter</small><h2>Follow the research that matters to you.</h2><p>Choose topics or companies in your account’s email settings. Select weekly delivery and save your preferences.</p><div class="edLine">${action('account','Account & alerts →')}${tool('Weekly digest report','Read the report')}</div></section></div></div>
 <div class="hTools">${line('Research tools','<a href="research/">Equity research ↗</a>'+tool('Financial health')+tool('Compare issuers')+tool('Deal economics')+action('tools','All tools'))}</div>
 ${dateLine}</div>`;
 const spot=site.querySelector('[data-ed=spotlight]');
 if(spot)spot.onclick=()=>company(focus);
 const mechanisms=site.querySelector('[data-ed=families]');
 mechanisms.onclick=()=>sheet('Programs by mechanism',bars(data.science,'family',true));
 let utc=false;
 if(valid)by('ndaZone').onclick=()=>{utc=!utc;by('ndaTime').textContent=fmt(utc);by('ndaZone').textContent=utc?'Show local':'Show UTC'};
 wireNotes()
}
function bars(rows,k,jump=false){
 const a=count(rows,x=>x[k]).sort((x,y)=>k==='stage'?stageRank(x[0])-stageRank(y[0]):y[1]-x[1]);
 return a.map(([label,n])=>'<button class="edBarRow" data-ed="'+(jump?'jump:':k==='stage'?'phase:':'group:')+E(label)+'"><span>'+E(label)+'</span><i><u style="width:'+100*n/Math.max(...a.map(x=>x[1]))+'%"></u></i><b>'+n+'</b></button>').join('')
}
let stream;
function feed(){
 if(stream)return stream;
 if(extra.some(x=>x.event_id)){
  const flagged=new Set(alerts.map(x=>x.source).filter(Boolean));
  const lookup=new Map(data.news.map(x=>[x.source,x]));
  const items=extra.map(x=>({...lookup.get(x.source),...x,company:x.company||lookup.get(x.source)?.company||x.extra||'',type:x.kind==='Filing'?'Filings':x.kind==='Publication'?'Literature':x.kind==='Deal'?'Deals':'News',channel:x.channel||x.kind,alert:x.alert||flagged.has(x.source)}));
  const studies=data.events.filter(x=>x.date>=data.updated.slice(0,7)).map(x=>({...x,type:'Milestones',title:x.name,channel:'Estimated primary completion'})).sort((a,b)=>-dates(a,b));
  // Keep agreement economics and undated/historical discovery accessible.
  const deals=data.deals.map(x=>({...x,type:'Deals',title:[x.kind,x.buyer,x.seller,x.asset].filter(Boolean).join(' · ')}));
  const sources=new Set(items.filter(x=>x.type==='Deals').map(x=>x.source));
  const observed=new Set(items.flatMap(x=>x.sources?.length?x.sources:[x.source]));
  const otherNews=data.news.filter(x=>!observed.has(x.source)).map(x=>({...x,type:/SEC/.test(x.channel)?'Filings':/Publication/.test(x.channel)?'Literature':'News'}));
  return stream=[...items,...deals.filter(x=>!sources.has(x.source)),...otherNews].sort(dates).concat(studies);
 }
 const recent=new Map, seen=new Set, flagged=new Set(alerts.map(x=>x.source).filter(Boolean));
 const literature=extra.filter(x=>x.kind==='Publication').map(x=>({...x,type:'Literature',channel:'Publication'}));
 const gains=alerts.filter(x=>x.date&&x.title).map(x=>({...x,type:'News',channel:x.review_status}));
 const news=data.news.map(x=>({...x,type:/SEC/.test(x.channel)?'Filings':/Publication/.test(x.channel)?'Literature':'News'}));
 const deals=data.deals.map(x=>({...x,type:'Deals',title:[x.kind,x.buyer,x.seller,x.asset].filter(Boolean).join(' · ')}));
 const studies=data.events.filter(x=>x.date>=data.updated.slice(0,7)).map(x=>({...x,type:'Milestones',title:x.name,channel:'Estimated primary completion'})).sort((a,b)=>-dates(a,b));
 stream=[...deals,...news,...literature,...gains].sort(dates).filter(x=>{
 x.alert=flagged.has(x.source);
 const day=String(x.date||'').slice(0,10),time=Date.parse(day);
 if(!x.title || !/^\d{4}-\d\d-\d\d$/.test(day)||!Number.isFinite(time)||day>data.updated.slice(0,10))return false;
 const title=clean(x.title).replace(/[^\p{L}\p{N}]/gu,'');
 const key=title+'|'+clean(String(x.company||x.buyer||''));
 let link='';
 try{
   const url=new URL(x.source);
   for(const k of [...url.searchParams.keys()])if(/^(utm_|fbclid$|gclid$)/i.test(k))url.searchParams.delete(k);
   url.searchParams.sort();url.hash='';
   if(/^https?:$/.test(url.protocol)&&url.hostname!=='data.sec.gov'&&url.pathname.split('/').filter(Boolean).length&&x.type!=='Filings')link=url.href.replace(/\/$/,'');
 }catch{}
 if((link&&seen.has(link))||(title.length>=34&&x.type==='News'&&recent.has(key)&&recent.get(key)-time<=604800000))return false;
 if(link)seen.add(link);
 if(x.type==='News')recent.set(key,time);
 return true}).concat(studies);
 return stream
}
function newsRow(x){return '<article class="edNews"><small>'+E(x.date||'Undated')+' · '+E(x.channel||x.type)+(x.alert?' · Screening alert':'')+'</small><h3>'+ (ref(x.source,x.title+' →')||E(x.title))+'</h3>'+((x.sources||[]).length>1?'<small>'+x.sources.filter(s=>s!==x.source).map(s=>ref(s,'Additional source ↗')).join(' · ')+'</small>':'')+'</article>'}
function organizations(){
 const map=new Map(data.companies.map(c=>[clean(c.company),{...c,drugs:[]}]));
 for(const r of D['Company Index'].rows){const k=clean(r[0]);map.set(k,{...(map.get(k)||{company:r[0],drugs:[]}),listing:r[11],ticker:r[7]})}
 for(const x of data.science)for(const name of x.company.split(' / ')){const c=map.get(clean(name));if(c)c.drugs.push(x)}
 return [...map.values()].sort((x,y)=>y.drugs.length-x.drugs.length||x.company.localeCompare(y.company))
}
function profile(type,id){
 pfOpenProfile(type,id);const d=by('pf-dialog');d.classList.add('edProfile');d.addEventListener('close',()=>d.classList.remove('edProfile'),{once:true});
}
function company(x){
 const k=clean(x.company),latest=data.finance.filter(y=>clean(y.company)===k).sort(dates)[0];
 const years=[...new Map(data.finance.filter(y=>clean(y.company)===k&&y.cash!=null).sort(dates).map(y=>[y.date,y])).values()].slice(0,5);
 const chart=years.length>1?'<h3>Cash at period end</h3>'+years.map(y=>'<div class="edMoney"><span>'+E(y.date)+'</span><i style="width:'+100*y.cash/Math.max(1,...years.map(z=>z.cash))+'%"></i><span>'+money(y.cash)+'</span></div>').join('')+'<p>Cash only. Marketable securities may be separate.</p>':'';
 const stories=feed().filter(y=>clean(y.company)===k&&y.type!=='Milestones').slice(0,4);
 const deals=data.deals.filter(y=>[y.buyer,y.seller].some(v=>clean(v)===k));
 sheet(x.company,'<p>'+E([x.country,x.listing,latest?.ticker||x.ticker].filter(v=>v&&!/unknown|not verified/i.test(v)).join(' · ')||'Directory record')+'</p><div class="edLine">'+'<a href="research/?company='+encodeURIComponent(x.company)+'">Equity research →</a>'+action('full:'+x.company,'Full profile & follow')+action('related:'+x.company,'Find related records')+'</div><h3>Programs · '+x.drugs.length+'</h3>'+x.drugs.map(r=>'<div class="edLine">'+action('drug:'+r.id,r.asset)+' <a href="drugs/'+encodeURIComponent(r.id)+'/">Evidence ↗</a>'+' '+E(r.stage)+' · '+E(r.family)+'</div>').join('')+
 '<p>Links here use exact names. Aliases and subsidiaries may be missing.</p><h3>Reported financials</h3>'+(latest?'<p>'+E(latest.date)+' · Cash '+money(latest.cash)+' · R&D '+money(latest.rd)+' ('+E(latest.period)+')</p>'+ref(latest.source,'Filing data →'):'No matched financial record.')+
 chart+'<details><summary>Transactions ('+deals.length+')</summary>'+deals.map(y=>'<p>'+E([y.kind,y.date,y.asset,y.total].join(' · '))+' '+ref(y.source)+'</p>').join('')+'</details><h3>Latest coverage</h3>'+(stories.map(newsRow).join('')||'No exact matches.'))
}
let params,orgs;
function put(key,v){if(v)params.set(key,v);else params.delete(key);last='#atlas/'+sections[mode]+(params.size?'?'+params:'');history.replaceState(null,'',last);pageSize=32}
function catalogPage(){
 const i=mode,g=params.get('group')||'',ph=params.get('phase')||'';
 const configs={
 1:['Drug pipeline','Explore candidates across development stages, including historical programs.',[...new Set(data.science.map(x=>x.family))].sort(),'All mechanisms',tool('Trial monitor')+tool('Outcome plots')+tool('World map')+tool('Preclinical','Preclinical watch')+action('fulltable','Advanced table & saving')],
 2:['Companies','Explore organizations and their linked programs. Select a name for financials, coverage and transactions.',[...new Set(orgs.map(x=>x.country).filter(Boolean))].sort(),'All countries','<a href="research/">Equity research →</a>'+tool('Financial health')+tool('Compare issuers')+tool('Deal economics')+tool('Companies','Company index')+tool('Business development & licensing','Licensing')],
 3:['Learning from failure','Failure-Informed Therapeutic Evolution (FITE) compares documented setbacks with alternative designs. A comparison alone cannot establish causality.',[...new Set(F.rows.concat(approvedPairs).map(r=>r[1]))],'All pathways','<a href="evolution/">Interactive trees →</a><a href="evolution/methods/">Evidence grades</a><a href="scorecards/">Risk assessments</a>'+tool('FITE','Detailed evidence')],
 4:['Intelligence','Dated announcements, disclosures and deals, newest first. Choose Milestones for estimated dates. Alerts are screening leads awaiting verification.',['Alerts',...new Set(feed().map(x=>x.type))],'All updates',tool('Weekly digest report','Weekly digest')+tool('Scientific literature')+tool('Regulatory intelligence')+tool('Catalyst planner')]
 };
 const [name,note,choices,label,links]=configs[i];
 const grades=i===1?'<select id="evGrade" aria-label="Evidence status"><option value="">All evidence states</option>'+['Verified','Baseline · recheck','Recorded · unverified','Recheck due'].map(t=>'<option '+(params.get('grade')===t?'selected':'')+'>'+t+'</option>').join('')+'</select>':'';
 site.innerHTML='<div class="edIntro"><small>NEURODRUG ATLAS &nbsp; / &nbsp; 0'+i+'</small><h1>'+name+'</h1><p>'+note+'</p><div class="edLine">'+links+'</div></div><div class="edFilters">'+field(['','Drug, developer or target','Name, ticker or drug','Candidate or developer','Headline or company'][i],params.get('q')||'')+opt(label,choices,g)+(i===1?opt('All stages',[...new Set(data.science.map(x=>x.stage))].sort((a,b)=>stageRank(a)-stageRank(b)),ph).replace('edGroup','edPhase')+opt('All statuses',[...new Set(data.science.map(x=>x.status))].sort(),params.get('status')).replace('edGroup','edStatus'):'')+grades+action('reset','Clear')+'</div><div id="edResult"></div>';
 for(const [id,k] of [['evGrade','grade'],['edQuery','q'],['edGroup','group'],['edPhase','phase'],['edStatus','status']])if(by(id))by(id).oninput=e=>{put(k,e.target.value);results()};
 results()
}
function results(){
 const i=mode,g=params.get('group'),f=params.get('phase'),s=params.get('status'),q=clean(params.get('q')).split(/\s+/);
 const sources=[null,data.science,orgs,F.rows.concat(approvedPairs),feed()];
 filtered=sources[i].filter(x=>{
 if(i===4&&!g&&x.type==='Milestones')return false;
 if(i===4&&g==='Alerts'){if(!x.alert)return false}else if(g&&g!==[null,x.family,x.country,x[1],x.type][i])return false;
 if(i===1&&params.get("grade")&&data.evidenceMarks?.[x.id]?.label!==params.get("grade"))return false;
 if(i===1&&(f&&x.stage!==f||s&&s!==x.status))return false;
 const text=clean(i===1?[x.asset,x.company,x.target,x.moa,x.family,x.id].join(' '):i===2?[x.company,x.ticker,x.country,...x.drugs.map(y=>y.asset)].join(' '):i===3?x.join(' '):[x.title,x.company,x.channel,x.id].join(' '));
 return q.every(w=>text.includes(w))
 });
 const n=filtered.length,chart=params.get('chart');
 by('edResult').innerHTML='<div class="edLine edCount"><b role="status">'+num(n)+' '+['','programs','organizations','curated comparisons',g==='Milestones'?'estimated completions':'updates'][i]+'</b>'+(i===1?action('chart',chart?'List view':'Chart by stage')+action('compare','Compare ('+selected.size+'/4)'):'')+action('share','Copy link')+'</div>'+
 (g==='Milestones'?'<p>Earliest first. Estimated primary completion is a data collection milestone. Public results may follow later.</p>':'')+
 (!n?'<p>No records match these filters. Try clearing one.</p>':chart&&i===1?bars(filtered,'stage'):filtered.slice(0,pageSize).map((x,j)=>{
 if(i===4)return newsRow(x);
 if(i===3)return '<article class="edFite">'+(/^M[0-9]+$/.test(x[0])?'<a href="failures/'+x[0]+'/">View design questions ↗</a> · ':'')+'<small>'+E(x[0])+' &nbsp; / &nbsp; '+E(x[1])+'</small><div class="edPair"><section><small>HISTORICAL SETBACK</small><h3>'+E(x[3])+'</h3><b>'+E(x[2])+' · '+E(x[4])+'</b><p>'+E(x[5])+'</p>'+ref(x[13])+'</section><section><small>DIFFERENT APPROACH</small><h3>'+E(x[8])+'</h3><b>'+E(x[7])+' · '+E(x[9])+'</b><p>'+E(x[10])+'</p>'+ref(x[14])+'</section></div><details><summary>Hypothesis, evidence and remaining risks</summary><p>'+E(x[6])+'</p><p>'+E(x[12])+'</p>'+E(x[17])+' '+ref(x[15])+'</details></article>';
 if(i===2)return '<div class="edRecord">'+action('org:'+j,x.company,'edTitle')+'<span>'+E(x.country||'Country unreported')+'</span><span>'+E(x.listing||'Listing unverified')+'</span><span>'+x.drugs.length+' exact links</span></div>';
 return '<div class="edRecord"><div>'+action('drug:'+x.id,x.asset,'edTitle')+'<br>'+E(x.company)+'<br><a href="drugs/'+encodeURIComponent(x.id)+'/">Assessment ↗</a> · '+E(data.evidenceMarks?.[x.id]?.label||'Unverified')+' '+E(data.evidenceMarks?.[x.id]?.date)+'</div><span>'+E(x.family)+'</span><span>'+E(x.stage)+'<br><small>'+E(x.status)+'</small></span><label><input type="checkbox" data-pick="'+E(x.id)+'" '+(selected.has(x.id)?'checked':'')+'> Compare</label></div>'
 }).join('')+(pageSize<n?action('more','Show more ↓'):''))
}
function guide(){
 site.innerHTML='<div class="edIntro"><small>USER GUIDE</small><h1>What would you like to find?</h1><p>Select a starting point. All tools opens the full report directory from any page.</p></div>'+
 [['Explore the evidence','Select a dot row or filter by stage. Open a drug name for sources and trial links. Select two to four candidates to compare.',pageLink(1,'Browse programs →')+tool('Clinical evidence')],
 ['Research a company','Search by company or drug. Open a company to inspect its programs, financial disclosures and transactions.',pageLink(2,'Browse companies →')+tool('Compare issuers')],
 ['Interpret a setback','Compare the historical observation with a later design. Expand each pair for the hypothesis and remaining uncertainty.',pageLink(3,'Read comparisons →')],
 ['Track an event','Filter the feed by source type. Milestones are registry estimates. Alerts and study results are separate evidence.',pageLink(4,'See updates →')+tool('Alerts')],
 ['Save and revisit','Workspace stores items on this browser. For device sync, use your account and import your own local entries. Use Search to save a query.',action('space','Workspace')+action('account','Account & alerts')],
 ['Inspect the data','Use the detailed guide for definitions, shortcuts and methodology. Scientific approvals still require authorized review.',tool('User Guide','Full guide')+tool('Sources')]].map(([h,p,b])=>'<section class="edHelp"><h3>'+h+'</h3><div><p>'+p+'</p><div class="edLine">'+b+'</div></div></section>').join('')
}
function renderPage(i){
 close();activate(i);pageSize=32;params=new URLSearchParams(location.hash.split('?')[1]);last=location.hash||'#atlas/home';
 if(i===0)home();else if(i===5)guide();else catalogPage();
 window.scrollTo(0,0)
}
function route(){
 if(!data)return;
 const h=location.hash, i=sections.indexOf(h.split('?')[0].slice(7));
 if(h.startsWith('#atlas/')&&i>=0)renderPage(i);
 else if(!h||h==='#library'||h.startsWith('#follow=')){activate(0);home();last='#atlas/home'}
 else if(pfDecode(h)){if(mode>=0)classic(tab);}else renderPage(0)
}
function jump(i,args=''){const h='#atlas/'+sections[i]+args;if(location.hash===h)renderPage(i);else location.hash=h}
function command(k){
 const [a,...rest]=k.split(':'),v=rest.join(':');
 if(a==='spotlight'||a==='families')return;
 if(a==='close')return drawer.close();
 if(a==='figure')return openNote(Number(v));
 if(a==='catalog')return catalog();
 if(a==='tools')return directory();
 if(a==='tool'&&tools.includes(v))return go(v);
 if(a==='page')return jump(+v);
 if(a==='menu')return sheet('Navigate','<div class="edLine">'+navigation()+pageLink(5)+'</div>'+'<div class="edLine">'+action('tools','All tools')+action('space','Workspace')+action('library','Explore profiles')+action('account',by('atlasLogin')?.textContent||'Account')+'</div>');
 if(a==='return'){const y=returnY;location.hash=last;setTimeout(()=>scrollTo(0,y),80);return}
 if(a==='share'){drawer.close();pfCopy(location.href);return}
 if(a==='org')return company(filtered[+v]);
 drawer.close();
 if(a==='account')return by('atlasLogin')?.click();
 if(a==='library')return by('readerLibrary')?.click();
 if(a==='space')return one('.pf-workspace-button').click();
 if(a==='search'||a==='related')return pfOpenSearch(v);
 if(a==='full'||a==='drug')return profile(a==='drug'?'Drug':'Company',v);
 if(a==='jump'){drawer.close();return jump(1,'?group='+encodeURIComponent(v))}
 if(a==='fulltable'){
 const phase=params.get('phase')||'',family=params.get('group')||'',query=params.get('q')||'',state=params.get('status')||'';
 go('Drug pipeline','','',query);family&&(pfAdv.families=[family]);if(phase)pfAdv.stages=[stageGroup(phase)];if(state)pfAdv.statuses=[programGroup(state)];render();return
 }
 if(a==='reset'){if(mode===1)selected.clear();return jump(mode)}
 if(a==='more'){pageSize+=32;return results()}
 if(a==='chart'){put('chart',params.get('chart')?'':'1');return results()}
 if(a==='phase'){put('phase',v);put('chart','');catalogPage();window.scrollTo(0,0);return}
 if(a==='compare'){if(selected.size<2)return pfToast('Choose two to four programs.');pfCompareIds=[...selected];go('Compare drugs')}
}
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-ed]');if(b)command(b.dataset.ed);
 const l=e.target.closest?.('a[href^="#atlas/"]');if(l&&drawer.open)drawer.close();if(l&&location.hash===l.hash){e.preventDefault();route()}
});
site.onchange=e=>{const id=e.target.dataset.pick;if(!id)return;if(e.target.checked&&selected.size===4){e.target.checked=false;return pfToast('Choose up to four.')}if(e.target.checked)selected.add(id);else selected.delete(id);one('[data-ed="compare"]').textContent='Compare ('+selected.size+'/4)'};
window.addEventListener('hashchange',route);
top.hidden=site.hidden=back.hidden=true;
let approvedPairs=[];
Promise.all(['master','briefing','alerts','evidence_center'].map(x=>fetch('data/'+x+'.json',{signal:AbortSignal.timeout(9500)}).then(r=>r.json()).catch(()=>null))).then(([d,b,a,evidence])=>{
 approvedPairs=(evidence?.fite||[]).filter(x=>x.decision==='approved').map(x=>[x.id,'Approved comparisons','Earlier program',x.from,'Reviewed','See linked evidence',x.difference,'Alternative program',x.to,x.trial,x.difference,'',x.uncertainty,x.evidence,x.comparison?.source,x.evidence,'','Authorized review']);
 
 data=d;extra=b?.records||[];alerts=a?.records||[];orgs=organizations();if(by('atlasLogin'))by('edActions').append(by('atlasLogin'));top.hidden=false;document.body.classList.add('edition');
 const mark=top.querySelector('svg').cloneNode(true);mark.setAttribute('xmlns','http://www.w3.org/2000/svg');
 const favicon=one('link[rel=icon]');if(favicon)favicon.href='data:image/svg+xml,'+encodeURIComponent(mark.outerHTML);
 if(window.atlasJump?.startsWith('#atlas/')&&!location.hash)history.replaceState(null,'',window.atlasJump);
 route();
}).catch(err=>{console.error(err);document.body.classList.remove('edition','hybrid');top.hidden=site.hidden=back.hidden=true;main.hidden=false;if(by('atlasLogin'))head.append(by('atlasLogin'))}).finally(()=>document.documentElement.classList.remove('ndaStarting'));
})();
