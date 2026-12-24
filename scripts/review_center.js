;(()=>{
'use strict';
const name='Scientific Review & Approval Center', E=x=>esc(String(x??'')),legacy=pfDecode;
groups.Intelligence.push(name);tabs.push(name);
const slug=t=>t===name?'review':t.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/-$/,'');
pfHash=s=>{
 const args=new URLSearchParams();
 for(const [k,v] of Object.entries(s)){
  if(k==='tab'||v==null||v===''||(k==='asc'&&v===true)||(k==='sort'&&v===-1)||(typeof v==='object'&&!Object.keys(v).length))continue;
  args.set(k,typeof v==='string'?v:JSON.stringify(v))
 }
 const tag=slug(s.tab);
 return tag==='overview'&&!args.size?'':'#'+tag+(args.size?'?'+args:'')
};
pfDecode=hash=>{
 if(hash.startsWith('#ad='))return legacy(hash);
 const [key,args]=hash.slice(1).split('?'),dest=tabs.find(t=>slug(t)===key);
 if(!dest)return null;
 const state={tab:dest};
 for(const [k,v] of new URLSearchParams(args)){
  if(['q','stage','family','status','listing','trialSearch','trialPhase','trialStatus'].includes(k))state[k]=v;
  if(['asc','sort','adv','compare','diff','controls','profile'].includes(k))try{state[k]=JSON.parse(v)}catch{}
 }
 return state
};
const sync=pfSyncURL;
pfSyncURL=function(){if(pfReady&&!pfRestoring&&location.hash.startsWith('#ad=')&&!pfDecode(location.hash))return;sync()};
queueMicrotask(()=>{if(location.hash.startsWith('#ad='))pfSyncURL()});
const css=document.createElement('style');
css.textContent=`
#rc{--sea:#076d67;color:#173947;font:14px/1.5 system-ui;overflow-wrap:anywhere}
#rc *{box-sizing:border-box}#rc h2,#rc h3,#rc p{margin:0 0 8px}#rc h2{font-size:clamp(20px,3vw,29px);letter-spacing:-.7px}
#rc .rb{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:10px 0}
#rc .rp{background:white;border:1px solid #d8e4e6;padding:15px;border-radius:14px;min-width:0}
#rc .rl{display:grid;grid-template-columns:minmax(230px,30%) minmax(0,1fr);gap:14px;align-items:start}
#rc button,#rc input,#rc textarea,#rc select,#rc a.rbutton{border:1px solid #c1d3d7;padding:9px 12px;border-radius:8px;background:white;font:inherit;color:#123f52;max-width:100%}
#rc button,#rc a.rbutton{cursor:pointer;font-weight:600}#rc button:hover{border-color:#0f7975;background:#edf9f7}#rc button:disabled{opacity:.52;cursor:default}
#rc .yes,#rc .chosen,#rc a.rbutton{background:var(--sea);color:white;border-color:var(--sea)}#rc .yes:hover,#rc .chosen:hover{background:#07544e}#rc .no{color:#992f3f}#rc .wait{color:#8b5506}
#rc .rgrid{display:grid;grid-template-columns:1fr 1fr;gap:10px}#rc .rgrid>div{background:#f3f7fa;padding:13px;border-radius:10px;min-width:0}#rc .rgrid>div+div{background:#edf8f4}
#rc small,#rc dt{color:#526c79}#rc dt,#rc label{font-weight:600}#rc dd{margin:2px 0 10px}#rc textarea,#rc label input:not([type=checkbox]),#rc label select{width:100%;display:block;margin:4px 0 9px}#rc textarea{resize:vertical;min-height:66px}
#rc .row{display:flex;gap:5px;align-items:flex-start;border-bottom:1px solid #dfebef;padding:7px 2px}#rc .row button{flex:1;text-align:left;background:none;border:none;padding:2px 5px}#rc .row small{display:block;font-weight:400}#rc .here{background:#e2f4ef;border-left:3px solid var(--sea)}
#rlist{max-height:72vh;overflow:auto}#rc .foot{background:#fff;position:sticky;bottom:3px;z-index:2;padding:10px 0;border-top:1px solid #dbe6e7}#rc summary{cursor:pointer;font-weight:650}
#rc .badge{display:inline-block;background:#dfefee;color:#125956;padding:4px 9px;border-radius:12px}#rc .note{background:#fff3db;color:#704417;padding:10px;border-radius:8px}#rmsg:empty{display:none}
@media(max-width:780px){#rc .rl,#rc .rgrid{grid-template-columns:1fr}#rlist{max-height:190px}#rc .foot{position:static}}
`;document.head.append(css);
const storage='ad-review-v1-'+location.pathname.replace(/index\.html$/,''),today=()=>new Date().toISOString().slice(0,10);
const button=(id,t,c='')=>'<button id="'+id+'" class="'+c+'">'+E(t)+'</button>', link=(u,label)=>/^https:\/\//i.test(u||'')?'<a href="'+E(u)+'" target="_blank" rel="noopener noreferrer">'+E(label)+' ↗</a>':'';
const vals=o=>Object.entries(o).map(([a,b])=>'<dt>'+E(a)+'</dt><dd>'+E(b??'—')+'</dd>').join('');
let memory,group='FITE proposals',id='',filter='Open',query='',picked=new Set(),page=40,auto=true,historyMode=false;
function msg(t){const x=$('rmsg');if(x){x.textContent=t;if(t)x.scrollIntoView({block:'nearest'})}}
function mount(data){
 const rows=data.rows,index=new Map(rows.map(r=>[r.key,r])),past=new Map(data.entries.map(e=>[e.key,e]));
 let saved=memory;
 try{saved=JSON.parse(localStorage.getItem(storage))||saved}catch{}
 const bag=memory=saved||{reviewer:'',drafts:{},decisions:{}},draft=bag.drafts,batch=bag.decisions;
 const save=()=>{try{localStorage.setItem(storage,JSON.stringify(bag))}catch{msg('Browser storage unavailable. Keep this page open until export.')}};
 for(const [k,v] of Object.entries(batch)){
  
  if(data.entries.some(h=>h.key===k&&h.at===v.at&&h.action===v.action)){delete batch[k];delete draft[k];picked.delete(k)}
 }
 save();
 const stale=k=>!!(batch[k]||draft[k])&&(batch[k]||draft[k]).version!==index.get(k)?.version;
 const groupsList=['FITE proposals','Programs','FITE shortlist','Atlas comparisons','Trial links','Discovery'];
 const title=r=>r.title+' '+r.company;
 const active=r=>['pending','deferred'].includes(r.state)&&!r.archived;
 const linked=r=>new Set((r.links||[]).filter(x=>/^https:\/\//i.test(x))).size;
 const priority=r=>r.changed?0:r.baseline?1:r.group==='FITE proposals'?2:3;
 const options=['Open','One trial with sources','Multiple sources','Needs source','Confirm trial','Baseline','Evidence changed','All','Pending','Approved','Rejected','Deferred','Staged','Prepared','Conflicts'];
 const status=r=>stale(r.key)?'Conflict':batch[r.key]?'Draft · '+batch[r.key].action:draft[r.key]?'Draft · '+r.state:r.state;
 function match(r){
  if(filter==='Evidence changed')return r.changed;
  if(filter==='Staged')return !!batch[r.key];
  if(filter==='Conflicts')return stale(r.key);
  if(filter==='Prepared')return !!draft[r.key]&&!batch[r.key];
  if(r.group!==group)return false;
  if(filter==='One trial with sources')return active(r)&&!batch[r.key]&&r.group.startsWith('FITE')&&linked(r)>=2&&!!r.proposal.trial;
  if(filter==='Multiple sources')return active(r)&&!batch[r.key]&&linked(r)>=2;
  if(filter==='Needs source')return active(r)&&!batch[r.key]&&!linked(r);
  if(filter==='Confirm trial')return active(r)&&!batch[r.key]&&r.group.startsWith('FITE')&&!r.proposal.trial;
  if(filter==='Baseline')return r.baseline&&!batch[r.key]&&active(r);
  if(filter==='Open')return active(r)&&!batch[r.key];
  return filter==='All'||r.state===filter.toLowerCase()
 }
 const visible=()=>rows.filter(r=>match(r)&&(!query||[title(r),r.key,r.grade,...r.notes].join(' ').toLowerCase().includes(query.toLowerCase()))).sort((a,b)=>priority(a)-priority(b)||linked(b)-linked(a));
 const label=(r)=>'<div class="row '+(id===r.key?'here':'')+'"><input type=checkbox aria-label="Select '+E(r.title)+'" data-sel="'+E(r.key)+'" '+(picked.has(r.key)?'checked':'')+'><button data-row="'+E(r.key)+'">'+E(r.title)+'<small>'+E(r.company)+' · '+E(status(r))+' · '+linked(r)+' source links</small></button></div>';
 $('rc').innerHTML='<div class=rp><h2>Scientific Review &amp; Approval Center</h2><p>Changed evidence and baseline records come first within each group, then records with more source links. Link counts do not establish evidence quality. Public draft workspace · Only hg2556 and designated GitHub accounts can publish review decisions. All submitted evidence and comments are public.</p><div class=rb><label><input type=checkbox id=rauto '+(auto?'checked':'')+'> Auto-advance</label>'+button('rstage','Review batch')+button('rexport','Authorize on GitHub','yes')+button('rhistory','History')+'</div><div id=rtabs class=rb></div><div id=rmsg class=note role=status></div><div id=rdownload></div></div><div class=rb><input type=search id=rfind placeholder="Search records" aria-label="Search records" value="'+E(query)+'"><select id=rfilter aria-label="Review state">'+options.map(t=>'<option '+(filter===t?'selected':'')+'>'+t+'</option>').join('')+'</select><span id=rcount></span></div><div id=rwork class=rl><div class=rp><div class=rb>'+button('rselect','Select visible')+button('rclear','Clear')+'</div><div id=rmulti></div><div id=rlist></div></div><div class=rp id=rdetail></div></div><section id=rlog class=rp hidden></section>';

 $('rauto').onchange=e=>auto=e.target.checked;
 function tabsBar(){
  $('rtabs').innerHTML=groupsList.map(t=>'<button data-group="'+t+'" class="'+(group===t&&!historyMode?'chosen':'')+'">'+t+' · '+rows.filter(r=>r.group===t&&active(r)&&!batch[r.key]).length+'</button>').join('')+'<button data-group="Programs" data-baseline="1">Baseline · '+rows.filter(r=>r.baseline&&active(r)&&!batch[r.key]).length+'</button>';
  $('rstage').textContent='Review batch · '+Object.keys(batch).length;
  $('rexport').disabled=!Object.keys(batch).length;
  $('rhistory').textContent=historyMode?'Back to reviews':'History · '+data.entries.length;
 }
 function multi(){
  $('rmulti').innerHTML=picked.size?'<strong>'+picked.size+' selected</strong><div class=rb>'+button('rbapprove','Propose approvals','yes')+button('rbreject','Propose rejection','no')+button('rbdefer','Propose deferral','wait')+'</div><small>Approvals require individually confirmed evidence. Reject or defer uses a shared reason.</small>':''
 }
 function draw(){
  tabsBar();const items=visible();
  if(!items.some(x=>x.key===id))id=items[0]?.key||'';
  const position=items.findIndex(r=>r.key===id);
  if(position>=page)page=position+20;
  $('rcount').textContent=items.length+' matching · '+Object.keys(draft).length+' saved drafts';
  const list=$('rlist'),scroll=list.scrollTop;
  list.innerHTML=items.slice(0,page).map(label).join('')+(items.length>page?button('rmore','Show more'):'');
  list.scrollTop=scroll;multi();detail(index.get(id))
 }
 function make(r){
  return draft[r.key]||{version:r.version,values:{...r.proposal},source:r.links[0]||'',reason:'',date:'',checked:false}
 }
 function detail(r){
  const el=$('rdetail');
  if(!r){el.innerHTML='<h3>No matching records</h3><p>Choose another queue or open your staged batch.</p>';return}
  const v=make(r),entry=past.get(id),locked=stale(id)||r.state==='approved'||r.archived;
  const questions=r.group==='FITE shortlist'?'<div class=note><strong>Review checklist</strong><p>Was the earlier outcome a clinical failure, a safety issue or a sponsor decision? Verify the indication and timing of the trial. Compare target, modality and population. State what this design cannot establish.</p><p>'+E(r.current.Reason)+' · '+E(r.proposal.difference)+'</p></div>':'';
  const fields=Object.entries(v.values).map(([k,x])=>{
   const choices=k==='trial'?(r.allowed||[r.proposal.trial]):null;
   return '<label>'+E(k[0].toUpperCase()+k.slice(1))+(choices?'<select data-field="trial"><option value="">Choose trial</option>'+choices.map(a=>'<option '+(a===x?'selected':'')+'>'+E(a)+'</option>').join('')+'</select>':'<textarea data-field="'+E(k)+'" rows="'+(String(x).length>90?4:2)+'" maxlength="1800">'+E(x)+'</textarea>')+'</label>'
  }).join('');
  el.innerHTML='<span class=badge>'+E(r.grade)+'</span> · '+E(status(r))+'<h3>'+E(r.title)+'</h3><p>'+E(r.company)+' · '+E(id)+'</p>'+
  (r.changed?'<p class=note>Evidence changed since approval. Check the updated source links and notes.</p>':'')+
  (stale(id)?'<p class=note>Source data changed. Compare your old draft with the new evidence, then discard and review again.</p>':'')+
  (entry?'<p>Last review · '+E(entry.reviewer)+' · '+E(entry.at.slice(0,10))+' · '+E(entry.reason)+'</p>':'')+
  questions+'<div class=rgrid><div><h3>Current record</h3><dl>'+vals(r.current)+'</dl></div><div><h3>Proposed record</h3><fieldset style="border:0;margin:0;padding:0;min-width:0" '+(locked?'disabled':'')+'>'+fields+'</fieldset></div></div>'+
  '<div class=rb>'+r.links.map((u,i)=>link(u,'Source '+(i+1))).join(' ')+'</div><details open><summary>Supporting evidence and cautions</summary><ul>'+r.notes.filter(a=>a&&String(a).trim()).map(t=>'<li>'+E(t)+'</li>').join('')+'</ul></details>'+
  '<p class=note>'+E({'Programs':'Unchanged fields record review only. Edit stage or status to change the pipeline. A trial status alone cannot establish program status.','Trial links':'Approval adds the selected NCT identifier to this program. Confirm sponsor, intervention and indication.','Discovery':'Approval records a reviewed discovery lead. It does not create a new curated drug.','FITE proposals':'Approve only a defensible comparison. Clinical superiority is not implied.','FITE shortlist':'Approval promotes this pair into FITE review and the reviewed count. Confirm both sources and enter a specific limitation.'}[r.group])+'</p>'+
  '<div class=rb>'+r.links.slice(0,6).map((u,i)=>'<button data-cite="'+i+'">Cite '+(i+1)+'</button>').join('')+'</div>'+
  '<label>Primary evidence URL<input type=url id=rurl value="'+E(v.source)+'"></label><label>Source date<input id=rdate type=date max="'+today()+'" value="'+E(v.date)+'"></label>'+
  '<label>Scientific rationale<textarea id=rreason maxlength=1800 placeholder="What does the evidence support? Include any limitations.">'+E(v.reason)+'</textarea></label>'+
  '<label><input type=checkbox id=rchecked '+(v.checked?'checked':'')+'> I checked the source, identity, date and proposed interpretation.</label>'+
  '<div class="rb foot">'+(locked?'':button('rapprove','Propose approval','yes')+button('rreject','Propose rejection','no')+button('rdefer','Propose deferral','wait')+button('redit','Edit')+button('rprepare','Save & next'))+button('rskip','Next')+button('rdiscard',batch[id]?'Unstage & reset':'Reset draft')+(entry&&entry.action!=='undo'&&!stale(id)?button('rundo','Propose reversal'):'')+'</div><small id=rsaved>Decisions stay in this browser until authorized via GitHub.</small>';
  function capture(ev){
   if(stale(id))return;
   if(ev.target.id!=='rchecked')$('rchecked').checked=false;
   const values=Object.fromEntries([...el.querySelectorAll('[data-field]')].map(f=>[f.dataset.field,f.value.trim()]));
   draft[id]={version:r.version,values,source:$('rurl').value.trim(),date:$('rdate').value,reason:$('rreason').value.trim(),checked:$('rchecked').checked};
   delete batch[id];save();tabsBar();$('rsaved').textContent='Saved locally · changes require a new decision.';$('rdownload').innerHTML=''
  }
  el.oninput=capture;
  el.onclick=ev=>{
   const b=ev.target.closest('button');if(!b)return;
   if(b.dataset.cite!==undefined){$('rurl').value=r.links[+b.dataset.cite];capture(ev);$('rdate').focus();return}
   switch(b.id){
    case 'rdiscard':delete draft[id];delete batch[id];picked.delete(id);save();$('rdownload').innerHTML='';draw();msg('Local decision removed.');break;
    case 'redit':(el.querySelector('[data-field]:not(select)')||$('rreason')).focus();break;
    case 'rprepare':case 'rskip':next();draw();break;
    case 'rundo':{const reason=prompt('Reason for reversing the last published decision');if(reason)stage([r],'undo',reason);break}
    case 'rapprove':stage([r],'approved');break;
    case 'rreject':stage([r],'rejected');break;
    case 'rdefer':stage([r],'deferred')
   }
  }
 }
 function next(){const items=visible();id=items[(items.findIndex(x=>x.key===id)+1)%items.length]?.key||''}
 function stage(items,action,common){
  
  
  const mapped={};
  for(const r of items){
   const v=make(r),reason=(common||v.reason).trim();
   const fail=t=>msg(r.title+' — '+t);
   if(stale(r.key)||action!=='undo'&&(r.archived||r.state==='approved'))return fail('Review conflict or already approved. No items staged.');
   if(!reason||reason.length>1800||/[<>]/.test(reason))return fail('Enter a reason. Avoid angle brackets.');
   if(action==='approved'){
    if(reason.length<8)return fail('Provide a more specific rationale.');
    if(!v.checked||!v.date||v.date>today()||!/^https:\/\/[^\s]+$/.test(v.source)||Object.values(v.values).some(x=>!x||/[<>]/.test(x)))return fail('Fill the proposal, date and evidence URL, then confirm the evidence.');
    if(v.values.difference&&(v.values.difference.length<10||v.values.uncertainty.length<10))return fail('Add a meaningful difference and limitation.');
    if(r.pid&&v.values.stage&&(r.current['Latest documented stage']!==v.values.stage||r.current['Program status']!==v.values.status)&&v.date<r.current['Stage/status source date'])return fail('Evidence predates the existing stage.');
   }
   mapped[r.key]={...v,reason,key:r.key,action,at:new Date().toISOString(),reverse:r.last}
  }
  const linked=new Set();
  for(const x of Object.values({...batch,...mapped})){
   if(!x.key.startsWith('T-')||!['approved','undo'].includes(x.action))continue;
   const program=index.get(x.key)?.pid;
   if(linked.has(program))return msg('Review one trial link per program per batch. Another change would edit the same list.');
   linked.add(program)
  }
  if(items.length>1&&!confirm('Stage '+items.length+' decisions as '+action+'?'))return;
  if(auto)next();
  for(const [k,v] of Object.entries(mapped)){batch[k]=v;draft[k]=v;picked.delete(k)}
  if(!auto&&['Open','Baseline'].includes(filter))filter=$('rfilter').value='All';
  save();$('rdownload').innerHTML='';draw();msg(items.length+' staged · '+action+'. Verify on GitHub when ready.')
 }
 function reset(){id='';picked.clear();page=40;draw()}
 function toggle(on){
  historyMode=on;$('rwork').hidden=on;$('rwork').style.display=on?'none':'';$('rlog').hidden=!on;tabsBar();
  if(on)$('rlog').innerHTML='<h3>Published decisions</h3>'+([...data.entries].reverse().filter(e=>JSON.stringify(e).toLowerCase().includes(query.toLowerCase())).map(e=>'<details><summary>'+E(e.record.title)+' · '+E(e.action)+' · '+E(e.reviewer)+' · '+E(e.at)+'</summary><p>'+E(e.reason)+' '+link(e.source,'Evidence')+'</p><p>GitHub run by '+E(e.actor)+(e.authorization?' · account '+E(e.authorization.account_id)+' · '+link('https://github.com/hg2556/AD-Competitive-Intelligence/issues/'+e.authorization.issue,'Issue '+e.authorization.issue):'')+' · '+E(e.applied)+'</p><dl>'+vals({Before:JSON.stringify(e.before),After:JSON.stringify(e.after),Proposal:JSON.stringify(e.values),ID:e.id})+'</dl><button data-history="'+E(e.key)+'">Open record</button></details>').join('')||'No matching history yet.')
 }
 $('rfind').oninput=e=>{query=e.target.value;reset();if(historyMode)toggle(true)};
 $('rfilter').onchange=e=>{filter=e.target.value;toggle(false);reset()};
 $('rlist').onchange=e=>{const k=e.target.dataset.sel;if(k){if(e.target.checked)picked.add(k);else picked.delete(k);multi()}};
 $('rc').onclick=e=>{
  const t=e.target.closest('button');if(!t)return;
  if(t.dataset.group){msg('');group=t.dataset.group;filter=$('rfilter').value=t.dataset.baseline?'Baseline':'Open';query=$('rfind').value='';toggle(false);reset();return}
  if(t.dataset.row){msg('');id=t.dataset.row;draw();if(innerWidth<780)$('rdetail').scrollIntoView({block:'nearest'});return}
  if(t.dataset.history){id=t.dataset.history;group=index.get(id).group;filter=$('rfilter').value='All';query=$('rfind').value='';toggle(false);draw();return}
  switch(t.id){
   case 'rmore':page+=40;draw();break;
   case 'rselect':visible().slice(0,page).forEach(r=>picked.add(r.key));draw();break;
   case 'rclear':picked.clear();draw();break;
   case 'rhistory':toggle(!historyMode);break;
   case 'rstage':filter=$('rfilter').value='Staged';query=$('rfind').value='';toggle(false);reset();break;
   case 'rbapprove':stage([...picked].map(k=>index.get(k)),'approved');break;
   case 'rbreject':case 'rbdefer':{const reason=prompt('Shared reason for the selected records');if(reason)stage([...picked].map(k=>index.get(k)),t.id==='rbreject'?'rejected':'deferred',reason);break}
   case 'rexport':{
    const items=Object.values(batch);
    if(items.some(x=>stale(x.key)||!index.has(x.key)))return msg('Stale decisions detected. Open Conflicts and reset affected drafts. If a record disappeared, use Clear local session after saving your other work.');
    if(items.length>50)return msg('Submit up to 50 decisions at a time.');
    if(location.protocol==='file:')return msg('Use the published website.');
    const file='review-'+Date.now()+'-'+Math.random().toString(36).slice(2,10)+'.json';
    const payload=items.map(x=>{const v={...x,label:index.get(x.key).title};delete v.reviewer;return v});
    const body='```json\n'+JSON.stringify({schema:1,file,head:data.head,items:payload},null,2)+'\n```';
    if(new TextEncoder().encode(body).length>59000)return msg('Batch too large. Submit fewer decisions.');
    const dest=$('rdownload');
    dest.innerHTML='<div class=note><b>Review these public decisions before submitting</b><ol>'+payload.map(x=>'<li>'+E(x.label)+' · '+E(x.action)+' · '+E(x.reason)+'</li>').join('')+'</ol><p>Copy the full block. Open GitHub, paste into the issue body, verify the details and click Create. Creating this issue authorizes the decisions using your signed-in GitHub account. Only submit a block you generated yourself. Never include confidential data.</p><textarea readonly id=rpayload rows=5></textarea><div class=rb><button id=rcopy>Copy review</button><a class=rbutton target=_blank rel="noopener noreferrer" href="https://github.com/hg2556/AD-Competitive-Intelligence/issues/new?title=Authorize%20AD%20review">Open GitHub ↗</a></div></div>';
    $('rpayload').value=body;
    $('rcopy').onclick=async()=>{try{await navigator.clipboard.writeText(body);$('rcopy').textContent='Copied ✓'}catch{$('rpayload').select();$('rcopy').textContent='Press ⌘C or Ctrl+C'}};
    dest.scrollIntoView({block:'nearest'});break
   }
   case 'rwipe':if(confirm('Clear all unmerged drafts and decisions from this browser?')){memory=null;try{localStorage.removeItem(storage)}catch{};picked.clear();mount(data)}break
  }
 };
 $('rc').insertAdjacentHTML('beforeend','<div class=rb>'+button('rwipe','Clear local session')+'<small>Publishing requires an authorized GitHub account. A local draft has no effect.</small></div>');
 draw();toggle(historyMode);
 if(Object.keys(batch).some(stale))msg('Some staged records changed. Review Conflicts before exporting.')
}
v5routes[name]=async()=>{
 $('view').innerHTML='<section id=rc>Loading review records…</section>';
 try{const r=await fetch('./data/review_desk.json',{cache:'no-store'});if(!r.ok)throw Error('Review data unavailable');const d=await r.json();if(tab===name)mount(d)}catch(e){if($('rc'))$('rc').textContent='Review center unavailable. Refresh after deployment.';console.error(e)}
};
const showHome=overview;
overview=function(){
 showHome();
 const home=document.querySelector('#dh-root .dh-kpis');
 if(!home||$('rcLaunch'))return;
 const a=document.createElement('button');a.id='rcLaunch';a.type='button';a.textContent='Review evidence →';a.style.cssText='color:#096761;background:white;border:1px solid #bcd7d3;border-radius:8px;padding:8px 12px;cursor:pointer;margin-bottom:10px;font-weight:600';a.onclick=()=>go(name);home.after(a)
};
const guide=v5routes['User Guide'];
v5routes['User Guide']=()=>{guide();const s=document.createElement('section');s.className='apx';s.innerHTML='<h3>Scientific review</h3><p>Check the evidence, edit the proposal and add your reason. Stage decisions privately in your browser. Select Authorize on GitHub and follow the prompts. Only the owner and explicitly authorized accounts can submit final decisions. Never include confidential information.</p><button>Open Review Center</button>';s.querySelector('button').onclick=()=>go(name);$('view').append(s)};
})();
