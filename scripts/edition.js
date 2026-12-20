// Progressive enhancement for the generated Pages site. The original routing layer stays intact.
;(()=>{
const E=x=>esc(String(x??'')), by=id=>document.getElementById(id), one=s=>document.querySelector(s);
const main=by('view').parentNode, head=one('.ndaBrand'), legacyNav=by('pf-navigation');
const pages=['Overview','Pipeline','Companies','FITE','Intelligence','User Guide'];
const sections=['home','programs','developers','evolution','brief','guide'];
const pageLink=(i,label=pages[i],args='')=>'<a href="#atlas/'+sections[i]+args+'">'+E(label)+'</a>';
const action=(key,label,style='')=>'<button type="button" class="'+style+'" data-ed="'+E(key)+'">'+E(label)+'</button>';
const tool=(name,label=name)=>action('tool:'+name,label);
const ref=(s,l='Source →')=>/^https?:\/\//i.test(s||'')?'<a href="'+E(s)+'" target="_blank" rel="noopener noreferrer">'+E(l)+'</a>':'';
const site=document.createElement('main'),top=document.createElement('header'),drawer=document.createElement('dialog');
site.id='folio';site.setAttribute('aria-label','Atlas research');top.id='mast';drawer.id='edDrawer';drawer.setAttribute('aria-label','Atlas tools and details');
head.before(top);main.before(site);document.body.append(drawer);
top.innerHTML='<div class="edWrap"><div class="edBar"><a class="edLogo" href="#atlas/home"><svg width="36" height="36" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 34Q15 30 18 19T35 5M17 22Q25 23 34 17M12 29Q23 27 33 33M18 18Q10 14 10 6"/><g fill="#b95936" stroke="none"><circle cx="10" cy="6" r="3"/><circle cx="35" cy="5" r="3"/><circle cx="34" cy="17" r="3"/><circle cx="33" cy="33" r="3"/><circle cx="17" cy="22" r="4"/></g></svg>NeuroDrug <em>Atlas</em></a><div id="edActions">'+action('search','Search')+action('space','Workspace')+action('tools','All tools')+action('menu','Menu ☰','edMobile')+'</div></div><nav aria-label="Atlas sections" id="edTabs">'+pages.map((x,i)=>pageLink(i)).join('')+'</nav></div>';

const back=document.createElement('div');back.id='edBack';main.before(back);
const tools=Object.values(groups).flat();
const oldGo=go,oldRestore=pfRestore,oldSync=pfSyncURL;
let data=null,extra=[],alerts=[],mode=-1,last='#atlas/home',returnY=0,pageSize=32,filtered=[],selected=new Set();
function activate(i){
 mode=i;main.hidden=i>=0;back.hidden=i>=0;site.hidden=i<0;
 Array.from(by('edTabs').children).forEach((a,j)=>j===i?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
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
 const list=arr.filter(t=>(g+' '+t).toLowerCase().includes(q));return list.length?'<h3>'+E(g)+'</h3><div class="edLine">'+list.map(t=>tool(t,t==='Overview'?'Detailed overview':t)).join('')+'</div>':''}).join('')};
 by('edFind').oninput=draw;draw();by('edFind').focus()
}
function count(rows,fn){const m=new Map;for(const x of rows){const k=fn(x)||'Unknown';m.set(k,(m.get(k)||0)+1)}return [...m]}
const dates=(a,b)=>String(b.date||'').localeCompare(String(a.date||''));
const clean=s=>String(s||'').toLowerCase().trim(),num=x=>Number(x).toLocaleString('en-US');
const money=x=>x==null?'Undisclosed':'$'+(x/1e6).toLocaleString('en-US',{maximumFractionDigits:1})+'m';
const family='Tau / MAPT';
const opt=(name,values,v)=>'<select aria-label="'+name+'" id="edGroup"><option value="">'+name+'</option>'+values.map(k=>'<option '+(k===v?'selected':'')+'>'+E(k)+'</option>').join('')+'</select>';
const field=(label,v)=>'<input type="search" aria-label="'+label+'" id="edQuery" placeholder="'+label+'" value="'+E(v)+'">';
const line=(title,body)=>'<div class="edSection"><h2>'+title+'</h2><div class="edLine">'+body+'</div></div>';
function feature(rows){
 const phases=count(rows,x=>x.stage).sort((a,b)=>stageRank(a[0])-stageRank(b[0])||a[0].localeCompare(b[0]));
 const n=rows.filter(x=>['Phase 1','Phase 2'].includes(x.stage)).length;
 if(!rows.length)return '<article class="edIntro"><h1>Explore the Alzheimer’s pipeline</h1>'+pageLink(1,'Browse all programs →')+'</article>';
 const target='?group='+encodeURIComponent(family);
 return '<article class="edHero"><div><small>FIELD NOTES &nbsp; / &nbsp; ALZHEIMER’S DISEASE</small><h1>Where are the tau programs in the Alzheimer’s pipeline?</h1><p>Of the '+rows.length+' tau programs in the Atlas, '+n+' are listed at Phase 1 or Phase 2. Explore the studies behind those labels, including programs that have stopped.</p>'+pageLink(1,'Explore tau programs  →',target)+'</div><figure><div class="edLine"><strong>Tau / MAPT</strong><small>FIG. 01</small></div><div class="edGraph">'+phases.map(([k,v])=>'<a href="#atlas/programs'+target+'&amp;phase='+encodeURIComponent(k)+'"><span>'+E(k)+'</span><span class="edDots">'+Array.from({length:v},()=>'<i></i>').join('')+'</span><b>'+v+'</b></a>').join('')+'</div><figcaption>One dot per program, by recorded stage. Select a row to inspect the evidence.</figcaption></figure></article>'
}
function home(){
 const m=data.metrics,tau=data.science.filter(x=>x.family===family);
 site.innerHTML='<div class="edLine edDate"><span>Alzheimer’s disease research</span><span>Dataset updated '+E(data.updated.slice(0,10))+' UTC</span></div>'+feature(tau)+
 '<div class="edStats">'+[['programs','Curated programs','page:1'],['preclinical','Preclinical watch','tool:Preclinical'],['trials','Registry studies','tool:Trial monitor'],['organizations','Organizations','page:2'],['reviewed','FITE comparisons','page:3']].map(([k,l,a])=>'<button data-ed="'+a+'"><b>'+num(m[k])+'</b>'+l+' →</button>').join('')+'</div>'+
 '<div class="edStories">'+[['01   /   FITE','After a trial stops, what can we actually conclude?',3],['02   /   COMPANIES','Which developers are working on the same targets?',2],['03   /   CALENDAR','Which studies are nearing primary completion?',4]].map(([l,h,i])=>'<a href="#atlas/'+sections[i]+(i===4?'?group=Milestones':'')+'"><small>'+l+'</small><h3>'+h+' <em>→</em></h3></a>').join('')+'</div>'+
 '<div class="edPair"><section>'+line('Mechanisms',pageLink(1,'Full pipeline →'))+bars(data.science,'family',true)+'</section><section>'+line('Recent developments',pageLink(4,'All updates →'))+feed().filter(x=>x.type!=='Milestones').slice(0,4).map(newsRow).join('')+'</section></div>'+
 line('Company research','<a href="research/">Equity research →</a>'+tool('Financial health')+tool('Compare issuers')+tool('Deal economics'))+
 '<section class="edBand"><div><small>THE ATLAS BRIEF</small><h2>Follow the questions you’re researching.</h2><p>Save searches, follow companies and choose an email schedule in your account.</p></div>'+action('account','Account & alerts →')+'</section>'
}
function bars(rows,k,jump=false){
 const a=count(rows,x=>x[k]).sort((x,y)=>k==='stage'?stageRank(x[0])-stageRank(y[0]):y[1]-x[1]);
 return a.map(([label,n])=>'<button class="edBarRow" data-ed="'+(jump?'jump:':k==='stage'?'phase:':'group:')+E(label)+'"><span>'+E(label)+'</span><i><u style="width:'+100*n/Math.max(...a.map(x=>x[1]))+'%"></u></i><b>'+n+'</b></button>').join('')
}
let stream;
function feed(){
 if(stream)return stream;
 const seen=new Set, flagged=new Set(alerts.map(x=>x.source).filter(Boolean));
 const literature=extra.filter(x=>x.kind==='Publication').map(x=>({...x,type:'Literature',channel:'Publication'}));
 const gains=alerts.filter(x=>x.date&&x.title).map(x=>({...x,type:'News',channel:x.review_status}));
 const news=data.news.map(x=>({...x,type:/SEC/.test(x.channel)?'Filings':/Publication/.test(x.channel)?'Literature':'News'}));
 const deals=data.deals.map(x=>({...x,type:'Deals',title:[x.kind,x.buyer,x.seller,x.asset].filter(Boolean).join(' · ')}));
 const studies=data.events.filter(x=>x.date>=data.updated.slice(0,7)).map(x=>({...x,type:'Milestones',title:x.name,channel:'Estimated primary completion'})).sort((a,b)=>-dates(a,b));
 stream=[...deals,...news,...literature,...gains].sort(dates).filter(x=>{
 x.alert=flagged.has(x.source);
 if(x.date&&x.date>data.updated.slice(0,10))return false;
 const k=clean(x.title).split(' - ')[0].replace(/[^\p{L}\p{N}]/gu,'')+'|'+String(x.date).slice(0,10);
 const u=x.source&&!/data.sec.gov/.test(x.source)?x.source:k;if(seen.has(k)||seen.has(u))return false;seen.add(k);if(x.source)seen.add(u);return true}).concat(studies);
 return stream
}
function newsRow(x){return '<article class="edNews"><small>'+E(x.date||'Undated')+' · '+E(x.channel||x.type)+(x.alert?' · Screening alert':'')+'</small><h3>'+ (ref(x.source,x.title+' →')||E(x.title))+'</h3></article>'}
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
 sheet(x.company,'<p>'+E([x.country,x.listing,latest?.ticker||x.ticker].filter(v=>v&&!/unknown|not verified/i.test(v)).join(' · ')||'Directory record')+'</p><div class="edLine">'+'<a href="research/?company='+encodeURIComponent(x.company)+'">Equity research →</a>'+action('full:'+x.company,'Full profile & follow')+action('related:'+x.company,'Find related records')+'</div><h3>Programs · '+x.drugs.length+'</h3>'+x.drugs.map(r=>'<div class="edLine">'+action('drug:'+r.id,r.asset)+' '+E(r.stage)+' · '+E(r.family)+'</div>').join('')+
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
 3:['Learning from failure','Failure-Informed Therapeutic Evolution (FITE) compares documented setbacks with alternative designs. A comparison alone cannot establish causality.',[...new Set(F.rows.concat(approvedPairs).map(r=>r[1]))],'All pathways','<a href="#review">Scientific review →</a>'+tool('FITE shortlist','Candidate comparisons')+tool('Failure screening')+tool('FITE','Detailed evidence')],
 4:['Intelligence','Dated announcements, disclosures and deals, newest first. Choose Milestones for estimated dates. Alerts are screening leads awaiting verification.',['Alerts',...new Set(feed().map(x=>x.type))],'All updates',tool('Weekly digest report','Weekly digest')+tool('Scientific literature')+tool('Regulatory intelligence')+tool('Catalyst planner')]
 };
 const [name,note,choices,label,links]=configs[i];
 site.innerHTML='<div class="edIntro"><small>NEURODRUG ATLAS &nbsp; / &nbsp; 0'+i+'</small><h1>'+name+'</h1><p>'+note+'</p><div class="edLine">'+links+'</div></div><div class="edFilters">'+field(['','Drug, developer or target','Name, ticker or drug','Candidate or developer','Headline or company'][i],params.get('q')||'')+opt(label,choices,g)+(i===1?opt('All stages',[...new Set(data.science.map(x=>x.stage))].sort((a,b)=>stageRank(a)-stageRank(b)),ph).replace('edGroup','edPhase')+opt('All statuses',[...new Set(data.science.map(x=>x.status))].sort(),params.get('status')).replace('edGroup','edStatus'):'')+action('reset','Clear')+'</div><div id="edResult"></div>';
 for(const [id,k] of [['edQuery','q'],['edGroup','group'],['edPhase','phase'],['edStatus','status']])if(by(id))by(id).oninput=e=>{put(k,e.target.value);results()};
 results()
}
function results(){
 const i=mode,g=params.get('group'),f=params.get('phase'),s=params.get('status'),q=clean(params.get('q')).split(/\s+/);
 const sources=[null,data.science,orgs,F.rows.concat(approvedPairs),feed()];
 filtered=sources[i].filter(x=>{
 if(i===4&&!g&&x.type==='Milestones')return false;
 if(i===4&&g==='Alerts'){if(!x.alert)return false}else if(g&&g!==[null,x.family,x.country,x[1],x.type][i])return false;
 if(i===1&&(f&&x.stage!==f||s&&s!==x.status))return false;
 const text=clean(i===1?[x.asset,x.company,x.target,x.moa,x.family,x.id].join(' '):i===2?[x.company,x.ticker,x.country,...x.drugs.map(y=>y.asset)].join(' '):i===3?x.join(' '):[x.title,x.company,x.channel,x.id].join(' '));
 return q.every(w=>text.includes(w))
 });
 const n=filtered.length,chart=params.get('chart');
 by('edResult').innerHTML='<div class="edLine edCount"><b role="status">'+num(n)+' '+['','programs','organizations','curated comparisons',g==='Milestones'?'estimated completions':'updates'][i]+'</b>'+(i===1?action('chart',chart?'List view':'Chart by stage')+action('compare','Compare ('+selected.size+'/4)'):'')+action('share','Copy link')+'</div>'+
 (g==='Milestones'?'<p>Earliest first. Estimated primary completion is a data collection milestone. Public results may follow later.</p>':'')+
 (!n?'<p>No records match these filters. Try clearing one.</p>':chart&&i===1?bars(filtered,'stage'):filtered.slice(0,pageSize).map((x,j)=>{
 if(i===4)return newsRow(x);
 if(i===3)return '<article class="edFite"><small>'+E(x[0])+' &nbsp; / &nbsp; '+E(x[1])+'</small><div class="edPair"><section><small>HISTORICAL SETBACK</small><h3>'+E(x[3])+'</h3><b>'+E(x[2])+' · '+E(x[4])+'</b><p>'+E(x[5])+'</p>'+ref(x[13])+'</section><section><small>DIFFERENT APPROACH</small><h3>'+E(x[8])+'</h3><b>'+E(x[7])+' · '+E(x[9])+'</b><p>'+E(x[10])+'</p>'+ref(x[14])+'</section></div><details><summary>Hypothesis, evidence and remaining risks</summary><p>'+E(x[6])+'</p><p>'+E(x[12])+'</p>'+E(x[17])+' '+ref(x[15])+'</details></article>';
 if(i===2)return '<div class="edRecord">'+action('org:'+j,x.company,'edTitle')+'<span>'+E(x.country||'Country unreported')+'</span><span>'+E(x.listing||'Listing unverified')+'</span><span>'+x.drugs.length+' exact links</span></div>';
 return '<div class="edRecord"><div>'+action('drug:'+x.id,x.asset,'edTitle')+'<br>'+E(x.company)+'</div><span>'+E(x.family)+'</span><span>'+E(x.stage)+'<br><small>'+E(x.status)+'</small></span><label><input type="checkbox" data-pick="'+E(x.id)+'" '+(selected.has(x.id)?'checked':'')+'> Compare</label></div>'
 }).join('')+(pageSize<n?action('more','Show more ↓'):''))
}
function guide(){
 site.innerHTML='<div class="edIntro"><small>USER GUIDE</small><h1>What would you like to find?</h1><p>Select a starting point. All tools opens the full report directory from any page.</p></div>'+
 [['Explore the evidence','Select a dot row or filter by stage. Open a drug name for sources and trial links. Select two to four candidates to compare.',pageLink(1,'Browse programs →')+tool('Clinical evidence')],
 ['Research a company','Search by company or drug. Open a company to inspect its programs, financial disclosures and transactions.',pageLink(2,'Browse companies →')+tool('Compare issuers')],
 ['Interpret a setback','Compare the historical observation with a later design. Expand each pair for the hypothesis and remaining uncertainty.',pageLink(3,'Read comparisons →')],
 ['Track an event','Filter the feed by source type. Milestones are registry estimates. Alerts and study results are separate evidence.',pageLink(4,'See updates →')+tool('Alerts')],
 ['Save and revisit','Workspace stores items on this browser. For device sync, use your account and import your own local entries. Use Search to save a query.',action('space','Workspace')+action('account','Account & alerts')],
 ['Inspect the data','Use the detailed guide for definitions, shortcuts and methodology. Scientific approvals still require authorized review.',tool('User Guide','Full guide')+tool('Sources')+tool('Scientific Review & Approval Center','Review center')]].map(([h,p,b])=>'<section class="edHelp"><h3>'+h+'</h3><div><p>'+p+'</p><div class="edLine">'+b+'</div></div></section>').join('')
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
 if(a==='close')return drawer.close();
 if(a==='tools')return directory();
 if(a==='tool'&&tools.includes(v))return go(v);
 if(a==='page')return jump(+v);
 if(a==='menu')return sheet('Navigate',pages.map((l,i)=>'<h3>'+pageLink(i)+'</h3>').join('')+'<div class="edLine">'+action('tools','All tools')+action('space','Workspace')+action('library','Explore profiles')+action('account',by('atlasLogin')?.textContent||'Account')+'</div>');
 if(a==='return'){const y=returnY;location.hash=last;setTimeout(()=>scrollTo(0,y),80);return}
 if(a==='share'){drawer.close();pfCopy(location.href);return}
 if(a==='org')return company(filtered[+v]);
 drawer.close();
 if(a==='account')return by('atlasLogin')?.click();
 if(a==='library')return by('readerLibrary')?.click();
 if(a==='space')return one('.pf-workspace-button').click();
 if(a==='search'||a==='related')return pfOpenSearch(v);
 if(a==='full'||a==='drug')return profile(a==='drug'?'Drug':'Company',v);
 if(a==='jump')return jump(1,'?group='+encodeURIComponent(v));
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
 const l=e.target.closest?.('a[href^="#atlas/"]');if(l&&location.hash===l.hash){e.preventDefault();route()}
});
site.onchange=e=>{const id=e.target.dataset.pick;if(!id)return;if(e.target.checked&&selected.size===4){e.target.checked=false;return pfToast('Choose up to four.')}if(e.target.checked)selected.add(id);else selected.delete(id);one('[data-ed="compare"]').textContent='Compare ('+selected.size+'/4)'};
window.addEventListener('hashchange',route);
top.hidden=site.hidden=back.hidden=true;
let approvedPairs=[];
Promise.all(['master','briefing','alerts','evidence_center'].map(x=>fetch('data/'+x+'.json').then(r=>r.json()).catch(()=>null))).then(([d,b,a,evidence])=>{
 approvedPairs=(evidence?.fite||[]).filter(x=>x.decision==='approved').map(x=>[x.id,'Approved comparisons','Earlier program',x.from,'Reviewed','See linked evidence',x.difference,'Alternative program',x.to,x.trial,x.difference,'',x.uncertainty,x.evidence,x.comparison?.source,x.evidence,'','Authorized review']);
 
 data=d;extra=b?.records||[];alerts=a?.records||[];orgs=organizations();if(by('atlasLogin'))by('edActions').append(by('atlasLogin'));top.hidden=false;document.body.classList.add('edition');
 const mark=top.querySelector('svg').cloneNode(true);mark.setAttribute('stroke','#096859');mark.setAttribute('xmlns','http://www.w3.org/2000/svg');
 const favicon=one('link[rel=icon]');if(favicon)favicon.href='data:image/svg+xml,'+encodeURIComponent(mark.outerHTML);
 if(window.atlasJump?.startsWith('#atlas/')&&!location.hash)history.replaceState(null,'',window.atlasJump);
 route();
}).catch(err=>{console.error(err);document.body.classList.remove('edition');top.hidden=site.hidden=back.hidden=true;main.hidden=false;if(by('atlasLogin'))head.append(by('atlasLogin'))});
})();
