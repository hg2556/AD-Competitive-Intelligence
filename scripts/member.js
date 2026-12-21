;(()=>{
const endpoint='https://accounts.neurodrugatlas.com';let key;
const topics=['Trials & results','Safety & setbacks','Regulatory','Deals & licensing','Financial reports','Company news','Amyloid','Tau','Neuroinflammation','Preclinical','Publications','FITE updates'];
let me=null,widget,challenge='',pending=false;
const nav=document.querySelector('.ndaBrand'),btn=document.createElement('button'),dlg=document.createElement('dialog');
btn.id='atlasLogin';btn.textContent='Sign in · Alerts';nav.append(btn);
dlg.id='atlasMember';dlg.setAttribute('aria-label','Your Atlas account');document.body.append(dlg);
const css=document.createElement('style');
css.textContent=`
#atlasMember{box-sizing:border-box;color:#102a43;width:min(610px,96vw);max-height:88vh;overflow:auto;border:0;padding:24px;border-radius:16px;font:14px/1.5 system-ui;overflow-wrap:anywhere}
#atlasMember::backdrop{background:#102a4399}#atlasMember form{display:grid;gap:12px}#atlasMember h2,#atlasMember h3,#atlasMember p{margin:4px 0}
#atlasMember button,#atlasLogin{border:1px solid #b6dddc;border-radius:8px;padding:9px 12px;background:#eff9f8;color:#055d60;font:600 13px system-ui;cursor:pointer}
#atlasMember .primary,#atlasLogin{background:#086b70;color:white}#atlasMember button:hover,#atlasLogin:hover{background:#124359;color:white}
#atlasMember input:not([type=checkbox]){display:block;box-sizing:border-box;width:100%;border:1px solid #94b4bd;border-radius:6px;margin-top:4px;padding:10px;font-size:16px}
#atlasMember input[type=checkbox]{accent-color:#087f8c;margin:0 8px 0 0;width:16px;height:16px;min-width:16px;padding:0;vertical-align:middle}#atlasMember fieldset{border:1px solid #c8dede;border-radius:8px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(155px,100%),1fr));gap:8px}
#atlasMember .saved{padding:8px 0;border-top:1px solid #dfeded;display:flex;gap:8px;flex-wrap:wrap;align-items:center}#atlasMember .saved b{flex:1;min-width:100px}
#atlasMember .msg{color:#07605b;padding:8px 0}#atlasMember .bad{color:#9a2727}#atlasMember .close{float:right}#atlasMember button:disabled{opacity:.6;cursor:wait}
`;document.head.append(css);
const $m=s=>dlg.querySelector(s),E=s=>esc(String(s??''));
function status(s,bad=false){const el=$m('.msg');if(el){el.textContent=s;el.className='msg'+(bad?' bad':'');el.scrollIntoView({block:'nearest'})}}
function update(m){me=m;window.dispatchEvent(new Event('nda-member'));btn.textContent=m?'My account · Alerts':'Sign in · Alerts'}
async function api(path,data={}){
 const r=await fetch(endpoint+'/'+path,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'include',keepalive:path==='space'&&new Blob([JSON.stringify(data)]).size<60000,body:JSON.stringify({...data,account:me?.email}),signal:AbortSignal.timeout(15000)});
 if(r.status===401){update(null);dlg.close()}
 const x=await r.json();if(!r.ok)throw Error(x.error);return x;
}
function shell(title,body){
 if(widget!=null&&window.turnstile){window.turnstile.remove(widget);widget=null}
 dlg.innerHTML='<button class="close" aria-label="Close">Close ×</button><h2>'+title+'</h2><div role="status" class="msg"></div>'+body;
 $m('.close').onclick=()=>dlg.close();dlg.scrollTop=0;
 if(!dlg.open)dlg.showModal();
}
async function run(fn){
 if(pending)return;pending=true;dlg.querySelectorAll('button:not(.close)').forEach(b=>b.disabled=true);
 try{await fn()}catch(e){status(e.message==='Failed to fetch'?'Account service unavailable. Check your connection.':e.message,true)}
 finally{pending=false;dlg.querySelectorAll('button').forEach(b=>b.disabled=false)}
}
async function login(){
 if(!key){
   try{key=(await api('config')).key;if(!key)throw Error()}
   catch{shell('Save on this device','<p>Online accounts are unavailable. You can still follow programs, compare drugs and save searches in this browser.</p><button id="edLocal">Open my workspace</button>');$m('#edLocal').onclick=()=>{dlg.close();pfOpenWorkspace()};return}
 }
 shell('Your Atlas account',`<form><p>Save searches across devices and choose a free daily or weekly email. You can browse without an account.</p><label>Email<input type="email" autocomplete="email" required maxlength="254"></label><div id="challenge"></div><button class="primary" type="submit">Email me a sign-in code</button><small>New here? Verifying your email creates your account. Alerts are optional. <a href="privacy.html">Privacy</a></small></form>`);
 challenge='';
 const mount=()=>{if(!$m('#challenge'))return;widget=window.turnstile.render($m('#challenge'),{sitekey:key,size:'flexible',callback:v=>challenge=v,'expired-callback':()=>challenge=''})};
 if(window.turnstile)mount();else{
 let t=document.createElement('script');t.src='https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';t.onload=mount;t.onerror=()=>status('Unable to load the verification check.',true);document.head.append(t)
 }
 $m('form').onsubmit=e=>{e.preventDefault();if(!challenge)return status('Complete the verification check.',true);
 const email=$m('input').value;
 run(async()=>{let id;try{({id}=await api('code',{email,challenge}))}catch(ex){window.turnstile.reset(widget);challenge='';throw ex}
 if(!dlg.open)return;
 shell('Check your email',`<form><p>We sent an eight-digit code to ${E(email)}. It expires in 10 minutes.</p><label>Sign-in code<input inputmode="numeric" autocomplete="one-time-code" required pattern="[0-9]{8}" maxlength="8"></label><button class="primary">Verify and sign in</button><button type="button" id="again">Start over</button></form>`);
 $m('#again').onclick=login;$m('form').onsubmit=ev=>{ev.preventDefault();run(async()=>{update(await api('verify',{id,code:$m('input').value}));if(dlg.open)pendingFollow?await follow():panel()})}
 })};
}
function canFilter(v){return !!(v.query||v.q||v.trialSearch||v.trialPhase||v.trialStatus||v.family||v.status||v.listing||v.stage||Object.keys(v.adv||{}).length||['Trial monitor','FITE','Business development & licensing'].includes(v.tab))}
function panel(){
 const p=me.prefs;
 shell('My account',`${menu()}<p>${E(me.email)} · <button id="signout">Sign out</button></p>
 <h3>Email · ${p.enabled||p.critical?'Subscribed':'Off'}</h3>
 <form><label><input id="weekly" type="checkbox" ${p.enabled?'checked':''}>Send a digest of matching updates</label>
 <label>Digest frequency<select id="freq"><option value="weekly">Weekly</option><option value="daily" ${p.freq==='daily'?'selected':''}>Daily</option></select></label>
 <label><input type="checkbox" id="critical" ${p.critical?'checked':''}>Also send matching owner-reviewed critical alerts separately</label>
 ${me.searches.length?'<strong>Follow saved filters</strong>'+me.searches.filter(x=>canFilter(x.view)).slice(0,30).map(x=>'<label><input type="checkbox" class="nxFilter" value="'+E(x.id)+'" '+(p.ids?.includes(x.id)?'checked':'')+'>'+E(x.title)+'</label>').join(''):''}
 <fieldset><legend>Interests</legend>${topics.map((t,i)=>'<label><input type="checkbox" value="'+i+'" '+(p.topics.includes(t)?'checked':'')+'>'+E(t)+'</label>').join('')}</fieldset>
 <label>Companies, drugs, targets or trial IDs<input id="keywords" placeholder="Voyager, lecanemab, TREM2" value="${E(p.keywords.join(', '))}"></label>
 <small>Separate up to 20 phrases with commas. Any topic, phrase or selected search can match. Filters use available metadata. Up to eight items per digest for the previous day or Monday–Sunday week in UTC. No matches, no email. Automated matches require verification.</small>
 <button class="primary">Save email preferences</button></form>
 <h3>Saved searches (${me.searches.length}/100)</h3>
 <p>Use “Save this search” or save a filtered view while signed in. My Workspace stays on this browser.</p>
 ${me.searches.map((s,i)=>'<div class="saved"><b>'+E(s.title)+'</b><button data-open="'+i+'">Open</button>'+((s.view.query||s.view.q||s.view.trialSearch)?'<button data-follow="'+i+'">Add to interests</button>':'')+'<button data-drop="'+i+'">Remove</button></div>').join('')}
 <details><summary>Account data</summary><p>Delete your account, synced searches and subscription. Browser workspace data and delivered emails are separate.</p><button id="erase">Delete account</button></details>`);
 $m('form').onsubmit=e=>{e.preventDefault();run(async()=>{
 const prefs={freq:$m('#freq').value,critical:$m('#critical').checked,ids:[...dlg.querySelectorAll('.nxFilter:checked')].map(i=>i.value),enabled:$m('#weekly').checked,topics:[...dlg.querySelectorAll('fieldset input:checked')].map(i=>topics[i.value]),keywords:[...new Set($m('#keywords').value.split(',').map(x=>x.trim()).filter(Boolean))]};
 update(await api('prefs',prefs));if(dlg.open){panel();status(prefs.enabled||prefs.critical?'Subscribed. Preferences saved.':'Emails off. Preferences saved.')}
 })};
 for(const b of dlg.querySelectorAll('[data-open]'))b.onclick=()=>{dlg.close();pfOpenSavedSearch(me.searches[b.dataset.open])};
 for(const b of dlg.querySelectorAll('[data-follow]'))b.onclick=()=>{let v=me.searches[b.dataset.follow].view,k=$m('#keywords');k.value=[k.value,v.query||v.q||v.trialSearch].filter(Boolean).join(', ');k.focus();status('Added search text only. Check the weekly email box and save preferences.')};
 for(const b of dlg.querySelectorAll('[data-drop]'))b.onclick=()=>run(async()=>{update(await api('remove',{id:me.searches[b.dataset.drop].id}));if(dlg.open)panel()});
 for(const [id,path] of [['signout','logout'],['erase','delete']])$m('#'+id).onclick=()=>run(async()=>{if(path==='delete'&&!confirm('Permanently delete your account and all synced searches?'))return;await api(path);update(null);dlg.close();location.replace('/')});
}
const act=(key,label)=>'<button type="button" data-m="'+E(key)+'">'+E(label)+'</button>';
const space=()=>me.space;
const get=async n=>{const r=await fetch('/data/'+n+'.json');if(!r.ok)throw Error('Public data unavailable');return r.json()};
const copy=a=>JSON.parse(JSON.stringify(a));
const url=s=>/^https:\/\//i.test(s||'')?E(s):'#';
const path=s=>/^[a-z]+\/[a-zA-Z0-9_-]+\/$/.test(s)?'/'+s:'/';
let catalog,books,items=[];
function links(rows){return rows.map(x=>'<div class="nxItem"><small>'+E(x.date)+' · '+E(x.kind)+'</small><br><a href="'+url(x.source)+'" target="_blank" rel="noreferrer">'+E(x.title)+' ↗</a></div>').join('')||'<p>No dated matches in this window.</p>'}
function menu(){
 return '<div class="nxTabs">'+act('dashboard','My dashboard')+act('library','Follow & bookmark')+act('options','Email settings')+'<a href="/evidence/">Drug evidence</a>'+act('guide','Guide')+(me?.owner?act('admin','Admin'):'')+'</div>'
}
async function saveSpace(a){
 const r=await api('space',{rev:me.rev,space:a});me.space=a;me.rev=r.rev
}
function rowsFor(k){
 return space()[k].map((x,i)=>'<div class="saved"><b>'+E(x.name||x.title||x.query)+'</b>'+act('show:'+k+':'+i,'Open')+(k==='watch'?act('notify:'+i,'Alert me'):'')+act('del:'+k+':'+i,'Remove')+'</div>').join('')||'<small>None saved yet.</small>'
}
function dashboard(){
 const a=space();
 shell('My dashboard',menu()+'<div class="nxHero"><small>YOUR RESEARCH</small><h3>'+E(me.email)+'</h3>'+a.watch.length+' following　 ·　 '+me.searches.length+(me.searches.length===1?' search':' searches')+'　 ·　 '+a.books.length+' papers</div>'+
 '<div class="nxTabs">'+act('preview','My briefing')+act('report','Print report')+act('import','Import local workspace')+act('backup','Export account')+'</div>'+
 '<h3>Following</h3>'+rowsFor('watch')+'<h3>Saved searches</h3>'+me.searches.map((x,i)=>'<div class="saved"><b>'+E(x.title)+'</b>'+act('saved:'+i,'Open')+'</div>').join('')+
 '<h3>Publications</h3>'+rowsFor('books')+'<h3>Comparisons</h3>'+rowsFor('comparisons')+
 '<h3>Notes</h3>'+act('note','New private note')+rowsFor('notes')+
 '<h3>Recent search results opened</h3>'+act('record',a.record?'Turn history off & clear':'Enable history')+rowsFor('history')+
 '<h3>Account controls</h3><div class="nxTabs">'+act('restore','Undo workspace change')+act('allout','Sign out everywhere')+act('options','Account settings')+'</div><small>Workspace undo covers the previous synced version for up to seven days. Local workspace data remains on this device.</small>')
}
async function library(query='',filter=''){
 if(!catalog)catalog=await get('catalog');
 if(!books)books=(await get('pubmed')).articles.map(x=>({name:x.title,group:'publications',summary:x.journal+' · '+x.date,source:x.source}));
 shell('Research library',(me?menu():'<p>Sign in to sync your watchlist and publication bookmarks.</p>')+'<input aria-label="Search profiles" placeholder="Company, drug, mechanism, paper…" id="libSearch"><select aria-label="Profile type" id="libGroup"><option value="">All types</option>'+[...new Set(catalog.map(x=>x.group)),'publications'].map(k=>'<option>'+E(k)+'</option>').join('')+'</select><div id="libRows"></div>');
 const input=$m('#libSearch'),group=$m('#libGroup');input.value=query;group.value=filter;
 const draw=()=>{const q=input.value.toLowerCase().trim();items=[...catalog,...books].filter(x=>(!group.value||group.value===x.group)&&[x.name,x.tags,x.summary,x.path].join(' ').toLowerCase().includes(q));$m('#libRows').innerHTML='<p>'+items.length+' results · first 40 shown</p>'+items.slice(0,40).map((x,i)=>'<section class="nxItem"><small>'+E(x.group)+'</small><br><a href="'+(x.path?path(x.path):url(x.source))+'" target="_blank" rel="noreferrer">'+E(x.name)+' ↗</a><p>'+E(x.summary)+'</p>'+act('track:'+i,x.path?'Follow':'Bookmark paper')+'</section>').join('')};
 input.oninput=group.onchange=draw;draw()
}
function guide(){
 shell('Reader guide',(me?menu():'')+['Account|Sign in by email. Select My dashboard for synced lists. The original My Workspace remains local. Use Import to copy selected categories from this device once. Do not import someone else’s data.',
 'Follow and compare|Find a drug, mechanism, company or trial under Follow & bookmark. Follow saves it. Alert me adds the name to your draft email settings. Check a delivery option and save. Save comparisons in Compare drugs, then import them.',
 'Saved searches|Use Save this search while signed in. Open your saved view from My dashboard. To receive updates, select a saved filter in Email settings. A match to ANY phrase, topic or selected search qualifies. Missing fields cannot satisfy strict filters. Sorting and visual layout are ignored.',
 'What gets delivered?|Choose the prior UTC day or week. Alerts are separate and require owner release. No email when no items match. Critical alerts run after release and scheduled processing. A study update may be administrative. Always open the source.',
 'Evidence and export|Evidence checks lists provisional records and design hypotheses. Only designated reviewers can authorize scientific edits. Print any profile or your report to PDF. Export account JSON contains private data. Keep it safe.',
 'Privacy|Turn optional query history off to clear active entries. Account data → Delete account removes active synced records. Browser storage, existing email, service backups and suppression records are separate.'].map(t=>{const [a,b]=t.split('|');return '<details class="nxItem"><summary>'+a+'</summary><p>'+b+'</p></details>'}).join('')+'<div class="nxTabs">'+act('library','Find a profile')+'<a href="/evidence/">Drug evidence</a>'+'</div>')
}
function download(name,obj){pfDownload(name,new Blob([JSON.stringify(obj,null,2)],{type:'application/json'}))}
async function report(){
 const w=window.open('','_blank');
 if(!w){status('Allow pop-ups for the printable report.',true);return}
 w.opener=null;const p=await api('preview');
 w.document.write('<!doctype html><title>NeuroDrug Atlas • Personal report</title><style>body{font:16px/1.6 system-ui;color:#102a43;max-width:760px;margin:auto}a{color:#066761}.nxItem{padding:10px;border-bottom:1px solid #ccc;break-inside:avoid}a:after{display:block;content:attr(href);font-size:10px;overflow-wrap:anywhere}@media print{button{display:none}}</style><h1>NeuroDrug Atlas</h1><button onclick="print()">Print / Save PDF</button><p>Personal research summary · '+E(p.stamp)+' · last seven days</p><h2>Following</h2>'+space().watch.map(x=>E(x.name)).join(' · ')+'<h2>Matching updates</h2>'+links(p.items)+'<p>Automated matches. Verify every source. neurodrugatlas.com</p>');w.document.close()
}
async function matrix(){
 const {programs}=await get('audit');
 const phases=['Discovery','Preclinical','Phase 1','Phase 1/2','Phase 2','Phase 2/3','Phase 3','Phase 4','Approved','Other'];
 const classify=x=>phases.slice(0,-1).reverse().find(p=>x.stage.toLowerCase().startsWith(p.toLowerCase()))||'Other';
 shell('Pipeline by mechanism',(me?menu():'')+'<p>Documented stages include stopped programs. Filter by program status, then choose a count to inspect its sources.</p><select aria-label="Program status" id="cohort"><option value="">All statuses</option>'+[...new Set(programs.map(x=>x.status))].sort().map(v=>'<option>'+E(v)+'</option>').join('')+'</select><div id="cohortDetails" role="status"></div><div id="heat" style="overflow:auto;max-height:48vh"></div>');
 const draw=()=>{
  const records=programs.filter(x=>!$m('#cohort').value||x.status===$m('#cohort').value);
  const columns=phases.filter(p=>records.some(x=>classify(x)===p)),groups=[...new Set(records.map(x=>x.family))].sort();
  const cells=groups.map(g=>columns.map(c=>records.filter(r=>r.family===g&&classify(r)===c)));
  const max=Math.max(1,...cells.flat().map(c=>c.length));
  $m('#cohortDetails').textContent=records.length+' programs · darker cells indicate more programs';
  $m('#heat').innerHTML='<table style="width:max-content;min-width:100%"><thead><tr><th>Family</th>'+columns.map(c=>'<th>'+E(c)+'</th>').join('')+'</tr></thead><tbody>'+cells.map((row,i)=>'<tr><th scope="row">'+E(groups[i])+'</th>'+row.map((cell,j)=>'<td>'+(cell.length?'<button style="background:rgba(6,117,115,'+(.09+.91*cell.length/max)+');color:'+(cell.length/max>.52?'white':'#102a43')+'" data-cell="'+i+','+j+'" aria-label="'+E(groups[i])+' '+columns[j]+' '+cell.length+'">'+cell.length+'</button>':'–')+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
  $m('#heat').onclick=e=>{if(!e.target.dataset.cell)return;const [i,j]=e.target.dataset.cell.split(',');$m('#cohortDetails').innerHTML='<b>'+E(groups[i])+' · '+columns[j]+'</b><div style="max-height:120px;overflow:auto">'+cells[i][j].map(x=>'<a href="/drugs/'+E(x.id)+'/">'+E(x.asset)+'</a> · '+E(x.status)).join('<br>')+'</div>'}
 };$m('#cohort').onchange=draw;draw()
}
async function audit(){
 const a=await get('audit'),c=a.coverage;
 shell('Evidence checks',(me?menu():'')+'<div class="nxHero">DIRECT NEWS RETRIEVAL<h3>'+c.retrieved+' of '+c.total+' monitored companies</h3><progress value="'+c.retrieved+'" max="'+c.total+'"></progress><p>'+E(a.updated.slice(0,10))+' · '+c.configured+' configured</p></div><p>Flags prompt review. They do not change a program’s curated status.</p><div class="nxTabs">'+act('matrix','Pipeline heatmap')+act('review','Review records')+act('exportAudit','Export checks')+'</div><input id="auditQ" placeholder="Filter by asset, company, reason…" aria-label="Filter evidence"><div id="results"></div>');
 const draw=()=>{
 const search=$m('#auditQ').value.toLowerCase(),match=x=>JSON.stringify(x).toLowerCase().includes(search);
 const list=(name,rows,html)=>{const a=rows.filter(match);return '<details class="nxItem"><summary>'+name+' · '+a.length+'</summary><p>First 30 matches shown. Use the filter or export all.</p>'+a.slice(0,30).map(x=>'<div class="nxItem">'+html(x)+'</div>').join('')+'</details>'};
 $m('#results').innerHTML=list('Scientific review',a.flags,x=>'<a href="/drugs/'+E(x.id)+'/">'+E(x.asset)+'</a><p>'+E(x.flags.join(' · '))+'</p>')+
 list('FITE hypotheses',a.pairs,x=>'<strong>'+E(x.left)+' → '+E(x.right)+'</strong><p>'+E(x.reason)+'</p><p>'+E(x.design.join(' → '))+'</p><small>'+E(x.risk)+'</small><br>'+[x.source,...(x.evidence||[])].filter(v=>url(v)!=='#').map((v,i)=>'<a target="_blank" rel="noreferrer" href="'+url(v)+'">Source '+(i+1)+'</a>').join(' · '))+
 list('Company gaps',a.gaps,x=>E(x.company)+' · '+E(x.status)+' '+E(x.errors))+list('Supplemental feeds',a.feeds,x=>E(x.feed)+' · '+E(x.status))+list('Source warnings',a.warnings,E)
 };$m('#auditQ').oninput=draw;draw()
}
async function admin(request={}){
 const secret=$m('#adminKey')?.value;
 if(!secret){shell('Administrator',menu()+'<p>Owner account plus separate administrator key required. Never share your key.</p><input type="password" autocomplete="off" id="adminKey" aria-label="Administrator key">'+act('admin','Unlock summary'));return}
 const d=await api('admin',{secret,...request});
 shell('Operations',menu()+'<h3>Research operations</h3><div class="nxTabs">'+act('review','Review desk')+act('audit','Coverage audit')+act('internal:0','Source health')+act('internal:1','Database validation')+act('internal:2','FITE shortlist')+act('internal:3','Failure screening')+'</div>'+'<div class="nxHero">MAIL '+(d.sending?'ENABLED':'PAUSED')+'<h3>'+d.stats.members+' readers · '+d.stats.subscribed+' subscribers</h3>'+d.stats.new30+' newly joined in 30 days · '+d.stats.liveSessions+' accounts with open sessions</div>'+
 '<p>'+d.stats.saved+' searches saved · '+d.stats.suppressed+' suppressed · '+d.stats.criticalReleases+' recent alert releases</p>'+
 [['Provider events',d.mail],['Queue',d.outbox],['Popular follows · minimum five readers',d.popular],['Recent administrator actions',d.actions]].map(([l,a])=>'<h3>'+l+'</h3>'+a.map(x=>'<p>'+E(x.kind||x.state||x.label||x.action)+' · '+E(x.n??new Date(x.at).toISOString())+'</p>').join('')).join('')+
 '<p>Re-enter the owner key for each action. Review the original source and the exact message before authorizing delivery to opted-in readers.</p><input type="password" id="adminKey" autocomplete="off" aria-label="Owner key"><input id="revoke" placeholder="Reader email" aria-label="Reader email">'+act('revoke','Revoke sessions')+
 '<h3>Critical candidates</h3>'+d.choices.map((x,i)=>'<section class="nxItem">'+links([x])+act('release:'+i,'Authorize critical email')+'</section>').join(''));
 items=d.choices
}
const patch=async fn=>{let a=copy(space());fn(a);await saveSpace(a);dashboard()};
async function action(key){
 const [k,i,j]=key.split(':');
 if(k==='library')return library();
 if(k==='guide')return guide();
 if(k==='matrix')return matrix();
 if(k==='audit')return audit();
 if(k==='internal'&&me?.owner){dlg.close();go(['Source health','Database validation','FITE shortlist','Failure screening'][+i]);return}
 if(k==='review'){dlg.close();go('Scientific Review & Approval Center');return}
 if(k==='exportAudit')return download('Atlas-checks.json',await get('audit'));
 if(!me){login();return}
 switch(k){
 case 'dashboard':return dashboard();
 case 'options':return panel();
 case 'admin':return admin();
 case 'release':{let x=items[i];if(confirm('Send the reviewed headline to matching alert subscribers on the next available run?\n'+x.title+'\n'+x.source))await admin({authorize:x.source,label:x.title,date:x.date});return}
 case 'revoke':{let who=$m('#revoke').value.trim();if(who&&confirm('End all sessions for '+who+'?'))await admin({revoke:who});return}
 case 'backup':return download('Atlas-private.json',{...me,...await api('history')});
 case 'restore':if(confirm('Swap the current workspace with its previous revision? Searches and preferences stay unchanged.')){update(await api('restore',{rev:me.rev}));dashboard()}return;
 case 'allout':await api('allout');location.replace('/');return;
 case 'record':return patch(a=>{a.record=!a.record;a.history=[]});
 case 'note':{const text=prompt('Note for your account. Do not include confidential data.');if(text)return patch(a=>a.notes.unshift({title:text.slice(0,55),text}));return}
 case 'del':return patch(a=>a[i].splice(+j,1));
 case 'notify':{const x=space().watch[i];panel();const input=$m('#keywords');input.value=[input.value,x.name.split(' · ')[0]].filter(Boolean).join(', ');input.focus();status('Select delivery, review keywords and save.');return}
 case 'saved':dlg.close();pfOpenSavedSearch(me.searches[i]);return;
 case 'show':{
  const x=space()[i][j];
  if(i==='notes'){alert(x.text);return}
  if(i==='books'){window.open(url(x.source)==='#'?'#':x.source,'_blank','noopener');return}
  dlg.close();
  if(i==='comparisons'){pfCompareIds=pfUnique(pfArr(x.ids).filter(id=>pfDrug(id))).slice(0,4);pfCompareDiff=!!x.diff;go('Compare drugs');return}
  if(x.path){location.assign(path(x.path));return}
  pfOpenSearch(x.query||x.name);return
 }
 case 'track':{
  const x=items[i],kind=x.path?'watch':'books';
  if(space()[kind].some(t=>t.name===x.name))return status('Already in your account.');
  return patch(a=>a[kind].push({name:x.name,path:x.path,source:x.source,group:x.group}))
 }
 case 'preview':{const d=await api('preview');shell('My briefing',menu()+'<p>Last seven days through '+E(d.stamp.slice(0,10))+' · saved preferences · illustrative matches, including updates already sent</p>'+links(d.items)+act('report','Print report'));return}
 case 'report':return report();
 case 'import':{
  const local=[...watched.map(id=>({name:pfDrug(id)?.[1]||id})),...pfSpace.follows.map(x=>({name:x.label}))];
  const choices=[['watch','Follows',local],['notes','Notes',pfSpace.notes],['comparisons','Comparisons',pfSpace.comparisons],['searches','Searches',pfSpace.searches]];
  shell('Import from this browser',menu()+'<p>Copy selected local data to '+E(me.email)+'. Only import your own nonconfidential records. Local originals remain.</p>'+choices.map(([n,l,r])=>'<p><label><input type="checkbox" id="import'+n+'">'+l+' ('+r.length+')</label></p>').join('')+'<button id="importGo">Import selected</button>');
  $m('#importGo').onclick=()=>run(async()=>{
   const a=copy(space());let count=0;
   for(const [name,,rows] of choices)if($m('#import'+name).checked){
    if(name==='searches'){
     for(const r of rows)if(!me.searches.some(x=>x.global===r.global&&JSON.stringify(x.view)===JSON.stringify(r.view))){update(await api('save',r));count++}
    }else for(const r of rows)if(!a[name].some(x=>(r.id&&x.id===r.id)||(r.name&&r.name===x.name))){a[name].push(r);count++}
   }
   await saveSpace(a);dashboard();status(count+' items imported.')
  });return
 }
 }
}
dlg.addEventListener('click',e=>{const x=e.target.closest('[data-m]');if(x)run(()=>action(x.dataset.m))});
const originalResult=pfOpenResult;
pfOpenResult=function(r){
 if(me?.space?.record&&pfSearchQuery){const a=copy(space());a.history=[{query:pfSearchQuery},...a.history.filter(x=>x.query!==pfSearchQuery)].slice(0,20);saveSpace(a).catch(()=>pfToast('History could not sync. Reopen your account.'))}
 return originalResult(r)
};
const localComp=pfComparisonSave;
pfComparisonSave=function(){let n=pfSpace.comparisons.length;localComp();if(me&&pfSpace.comparisons.length>n&&confirm('Also sync this comparison to your private account?')){const a=copy(space());a.comparisons.push(pfSpace.comparisons.at(-1));saveSpace(a).catch(()=>pfToast('Saved locally. Reopen account to retry.'))}};
const front=document.createElement('button');front.id='readerLibrary';front.textContent='Explore profiles';front.onclick=()=>run(()=>library());nav.insertBefore(front,btn);
const oldGuide=v5routes['User Guide'];v5routes['User Guide']=()=>{oldGuide();const g=document.createElement('div');g.className='panel';g.innerHTML='<h3>Accounts, notifications and evidence</h3>'+act('guide','Interactive reader guide')+' '+act('library','Search profiles')+' '+'<a href="/evidence/">Drug evidence</a>'+' '+act('matrix','Pipeline heatmap');g.onclick=ev=>{if(ev.target.dataset.m)run(()=>action(ev.target.dataset.m))};$('view').prepend(g)};
css.textContent+=`
#readerLibrary{border:1px solid #bce5de;color:white;background:#143d50;border-radius:9px;padding:10px;cursor:pointer}
#atlasMember .nxTabs{display:flex;gap:6px;flex-wrap:wrap;margin:14px 0}#atlasMember .nxTabs button{padding:7px 9px}
#atlasMember .nxHero{background:linear-gradient(130deg,#102a43,#096e70);color:#e6ffff;padding:20px;border-radius:15px;margin:12px 0}
#atlasMember .nxHero h3{color:white;font-size:21px}#atlasMember .nxHero progress{width:100%;accent-color:#59eada}
#atlasMember .nxItem{padding:12px 0;border-top:1px solid #d3e4e9}#atlasMember a{color:#006563;font-weight:650}#atlasMember summary{cursor:pointer;font-weight:650}
#atlasMember select{width:100%;padding:9px;margin:8px 0;border-radius:7px}#atlasMember h3{margin-top:14px}
#atlasMember input[type=checkbox]{width:16px!important;min-width:16px!important;vertical-align:middle}#atlasMember small{line-height:1.5}
@media(max-width:600px){#atlasMember{padding:15px}.ndaBrand{gap:9px!important}#atlasMember .nxHero h3{font-size:17px}}`;

const localSave=pfSaveSearch;
pfSaveSearch=async function(global=false){
 try{
 await ready;
 if(!me){if(confirm('Save on this browser only? For private cross-device saves, cancel and sign in first.'))localSave(global);return}
 const view=global?{query:pfSearchQuery,kind:pfSearchKind}:pfCapture();
 if(global&&!view.query.trim())return alert('Enter a search before saving.');
 const title=prompt('Save to '+me.email+' · Name your search',global?view.query:tab);
 if(!title?.trim())return;
 update(await api('save',{global,view,title}));pfToast('Search saved in My account.');btn.textContent='Saved ✓ · My account';
 }catch(e){alert('Could not save your search. '+e.message)}
};
// Discovery settings share the authenticated, revision-checked workspace.
let homeQueue=Promise.resolve();
const projection=()=>me?.space?.homePreferences?copy(me.space.homePreferences):null;
window.ndaHomeSync=Object.freeze({
 read:()=>({signed:!!me,settings:projection()}),
 async reload(){
  if(!me)throw Error('Sign in first.');
  const owner=me.email;await homeQueue.catch(()=>{});
  const m=await api('me');
  if(owner!==me?.email||m.email!==owner)throw Error('Account changed. Reload the page.');
  update(m)
 },
 save(value){
  const owner=me?.email;
  const snapshot=value===null?null:copy(value);
  homeQueue=homeQueue.catch(()=>{}).then(async()=>{
   if(!owner||owner!==me?.email)throw Error('Sign in again.');
   const a=copy(space()),rev=me.rev;
   if(snapshot===null)delete a.homePreferences;
   else a.homePreferences=snapshot;
   const r=await api('space',{rev,space:a});
   if(me?.email!==owner||me.rev!==rev)throw Error('Reload account settings.');
   me.space=a;me.rev=r.rev
  });
  return homeQueue
 }
});
const ready=api('me').then(update).catch(()=>{});
btn.onclick=async()=>{await ready;if(pending)return;if(!me)return login();run(async()=>{try{update(await api('me'));dashboard()}catch{login()}})};
let pendingFollow=window.atlasJump?.startsWith('#follow=')?window.atlasJump.slice(8):'';
async function follow(){
 if(!me)return login();
 if(!catalog)catalog=await get('catalog');
 const x=catalog.find(v=>v.path===pendingFollow);pendingFollow='';
 if(!x)return library();
 items=[x];shell('Follow profile',menu()+'<h3>'+E(x.name)+'</h3>'+act('track:0','Add to watchlist'))
}
window.addEventListener('hashchange',()=>{if(location.hash.startsWith('#follow=')){pendingFollow=location.hash.slice(8);run(follow)}else if(location.hash==='#library')run(()=>library())});
ready.then(()=>{if(pendingFollow)run(follow);else if(window.atlasJump==='#library')run(()=>library())});
})();
