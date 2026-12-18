(()=>{
'use strict';
const css=document.createElement('style');
css.textContent=`
.apx{line-height:1.5;color:#18354a;overflow-wrap:anywhere}.apx *{box-sizing:border-box}
.apx h2{margin:3px 0 6px;font-size:clamp(20px,3vw,29px);letter-spacing:-.6px}.apx h3{margin:5px 0}.apx small,.apx p{color:#536b7d}.apx p{margin:6px 0 14px}.apx a{color:#076e70;text-decoration:underline;text-underline-offset:3px}
.apx .axrow{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:14px 0}.apx .axbox,.apx details{background:#fff;border:1px solid #dae5ec;border-radius:12px;padding:16px;margin:9px 0;min-width:0}
.apx input,.apx select,.apx button{border:1px solid #bacdd6;border-radius:8px;padding:10px;background:#fff;color:#18354a;font:inherit;max-width:100%}.apx button{background:#076e70;color:white;cursor:pointer}.apx input{flex:1;min-width:145px}
.apx summary{cursor:pointer;font-weight:650}.apx summary small{display:block;margin:5px 0 0 16px;font-weight:400}
.apx .axgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(235px,100%),1fr));gap:12px}.apx .axgrid .axbox{margin:0}.apx .axk{font-weight:700;font-size:27px;letter-spacing:-1px;display:block}.apx .axlabel{letter-spacing:1.2px;text-transform:uppercase;font-size:11px;font-weight:700;color:#06696a}
.apx .axbar{height:9px;background:#e3edf1;border-radius:5px;overflow:hidden;margin:6px 0 12px}.apx .axbar i{display:block;height:100%;background:#108680}.apx .axwarn{background:#fff5df;border-left:4px solid #d69724;padding:12px;margin:10px 0}.apx .axpill{background:#e0f3ef;padding:4px 8px;border-radius:6px;font-size:12px}.apx .axnum{font-variant-numeric:tabular-nums;float:right}
.apx .axflex{display:flex;justify-content:space-between;gap:9px;flex-wrap:wrap}.apx .axscroll{overflow-x:auto}.apx table{min-width:540px;width:100%}.apx td,.apx th{padding:10px;text-align:left;white-space:normal;position:static}.apx .axmini{padding:7px 11px;border-radius:7px;background:#eaf5f6;display:inline-block;margin:4px 2px;font-weight:600}
`;
document.head.append(css);
const E=v=>esc(String(v??'—')),url=(u,l='Evidence')=>/^https?:\/\//i.test(u||'')?'<a target="_blank" rel="noopener noreferrer" href="'+E(u)+'">'+E(l)+' ↗</a>':'',box=s=>'<div class="axbox">'+s+'</div>',pill=s=>'<span class="axpill">'+E(s)+'</span>',profile=n=>'<a href="./data/company_profiles.html#'+encodeURIComponent(n)+'" target="_blank" rel="noopener">Profile ↗</a>',money=v=>Number.isFinite(v)?'$'+(v/1e6).toLocaleString('en-US',{maximumFractionDigits:2})+'m':'—',bar=(v,m)=>'<div class="axbar"><i style="width:'+Math.min(100,Math.abs(v)*100/(m||1))+'%"></i></div>';
function options(a){return a.map(v=>'<option>'+E(v)+'</option>').join('')}
function fold(t,s,b){return '<details><summary>'+t+'<small>'+s+'</small></summary>'+b+'</details>'}
function table(head,rows){return '<div class=axscroll><table><thead><tr>'+head.map(x=>'<th>'+E(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
function list(rows,filters,card,cols,values,match){
 const root=$('axbody');root.innerHTML='<div class=axrow><input id=axquery type=search aria-label="Filter evidence" placeholder="Search records…">'+(filters.length?'<select id=axfilter aria-label="Filter category">'+options(filters)+'</select>':'')+'<button id=axexport>Export CSV</button></div><div id=axcount></div><div id=axlist></div>';
 let lim=30,visible=[];
 function draw(){
  const q=$('axquery').value.trim().toLowerCase(),f=$('axfilter')?.value;
  visible=rows.filter(x=>(!q||JSON.stringify(x).toLowerCase().includes(q))&&(!match||match(x,f)));
  $('axcount').textContent=visible.length+' matching records';
  $('axlist').innerHTML=visible.slice(0,lim).map(card).join('')+(visible.length>lim?'<button id=axmore>Show more</button>':'');
  if($('axmore'))$('axmore').onclick=()=>{lim+=30;draw()}
 }
 $('axquery').oninput=()=>{lim=30;draw()};if($('axfilter'))$('axfilter').onchange=$('axquery').oninput;
 $('axexport').onclick=()=>pfCSV('AD_'+tab.replaceAll(' ','_')+'.csv',[cols,...visible.map(values)]);draw()
}
function review(d){
 list(d.queue,['All programs','Conflict','Trial link','Baseline','Evidence lead','Recorded'],r=>fold(pill(r.state)+' '+E(r.name)+' · '+E(r.company),E([r.stage,r.status,r.asof].join(' · ')),
 r.flags.map(f=>'<div class=axwarn>'+E(f)+'</div>').join('')+url(r.url,'Curated source')+
 '<h3>Registry evidence</h3>'+ (r.trials.map(t=>'<p>'+url(t.source,t.nct_id)+' '+E([t.phase,t.status,t.last_update].join(' · '))+'</p>').join('')||'No linked registry record in this snapshot')+
 r.links.map(id=>'<p>Candidate association · '+url('https://clinicaltrials.gov/study/'+id,id)+'</p>').join('')+
 '<h3>Evidence for review</h3>'+(r.leads.map(l=>'<p>'+E(l.published)+' · '+url(l.source,l.title)+'</p>').join('')||'No captured leads')+'<p>News collection · '+E(r.monitor.join(', ')||'Unknown')+'</p>'),
 ['ID','Asset','Company','Stage','Status','Evidence date','Priority','Registry IDs','Potential links','Flags','Source'],r=>[r.id,r.name,r.company,r.stage,r.status,r.asof,r.state,r.trials.map(t=>t.nct_id),r.links,r.flags,r.url],(r,f)=>f==='All programs'||(f==='Baseline'?r.baseline:r.state===f))
}
function calendar(d){
 const now=new Date().toISOString().slice(0,10);
 list(d.events,['Next 90 days','Next 30 days','Next 180 days','Next 365 days','All upcoming'],r=>box('<div class=axflex><strong>'+E(r.date)+'</strong>'+pill(r.kind)+'</div><h3>'+E(r.name)+'</h3>'+E([r.company,r.phase,r.status].filter(Boolean).join(' · '))+' '+url(r.source,r.id||'Source')+(r.as_of?' · checked '+E(r.as_of):'')),
 ['Date','Event','Title','Company','Registry ID','Status','URL'],r=>[r.date,r.kind,r.name,r.company,r.id,r.status,r.source],(r,f)=>{let end=f==='All upcoming'?'9999':new Date(Date.parse(now)+Number(f.split(' ')[1])*86400000).toISOString().slice(0,10);return r.date>=now.slice(0,r.date.length)&&r.date<=end.slice(0,r.date.length)})
}
function compare(d){
 let companies=d.issuers.slice().sort((a,b)=>a.company.localeCompare(b.company));
 if(!companies.length){$('axbody').textContent='Financial data unavailable';return}
 const metrics={'Cash and equivalents':['instant','CashAndCashEquivalentsAtCarryingValue'],'Short-term investments':['instant','ShortTermInvestments'],'Quarterly R&D':['quarter','ResearchAndDevelopmentExpense'],'Quarterly operating expenses':['quarter','OperatingExpenses'],'Quarterly net income':['quarter','NetIncomeLoss'],'Quarterly revenue':['quarter','Revenues','RevenueFromContractWithCustomerExcludingAssessedTax'],'YTD operating cash flow':['ytd','NetCashProvidedByUsedInOperatingActivities'],'Annual operating cash flow':['annual','NetCashProvidedByUsedInOperatingActivities'],'Long-term debt, noncurrent':['instant','LongTermDebtNoncurrent'],'Total assets':['instant','Assets'],'Total liabilities':['instant','Liabilities'],'Equity':['instant','StockholdersEquity'],'Common shares outstanding':['instant','CommonStockSharesOutstanding'],'Quarterly stock compensation':['quarter','ShareBasedCompensation']};
 $('axbody').innerHTML='<div class=axrow>'+['Issuer A','Issuer B'].map((v,i)=>'<select aria-label="'+v+'" id=axco'+i+'>'+options(companies.map(c=>c.company))+'</select>').join('')+'<select id=axm aria-label="Financial measure">'+options(Object.keys(metrics))+'</select></div><div id=axchart></div>';
 ['VYGR','ALEC'].forEach((t,i)=>$('axco'+i).selectedIndex=Math.max(0,companies.findIndex(c=>c.ticker===t)));
 function chart(){
 const sel=[0,1].map(i=>companies[$('axco'+i).selectedIndex]), [k,...tags]=metrics[$('axm').value];
 const data=sel.map(c=>c.history.map(x=>tags.map(tag=>x.periods[k]?.[tag]).find(Boolean)).filter(Boolean));
 const max=Math.max(1,...data.flat().map(r=>Math.abs(r.val)));
 $('axchart').innerHTML='<div class=axgrid>'+sel.map((c,i)=>box('<div class=axlabel>'+E(c.ticker)+' · '+profile(c.company)+'</div><h3>'+E(c.company)+'</h3>'+(!c.current?'<p class=axwarn>'+E(c.status)+'</p>':'')+(data[i].map(r=>'<div title="'+E(r.concept)+'"><span class=axnum>'+(r.unit==='shares'?r.val.toLocaleString('en-US')+' shares':money(r.val))+'</span>'+E(r.end)+bar(r.val,max)+'</div>').join('')||'<p>No comparable values for this selection.</p>')+
 '<hr><h3>Cash-only scenario</h3>'+(c.cash?'<strong class=axk>'+E(c.cash.months)+' months</strong>'+pill(c.cash.band+' months')+'<p>'+money(c.cash.burn)+' operating outflow per month<br>'+E(c.cash.start)+' to '+E(c.cash.end)+'</p>':'<p>Unavailable or no measured cash consumption.</p>')+
 '<p>'+url(c.source,'SEC facts')+'</p>'+c.filings.map(f=>'<div>'+url(f.url,f.form+' · '+f.end)+'</div>').join(''))).join('')+'</div><p>Bars show magnitude in USD millions or share counts. Changes in shares may reflect splits or other corporate actions. Check the sign, period and concept. Cash-only months divide cash equivalents and cash by average monthly operating outflow over the stated period. No investment proceeds, financing, or forecast cash flows are included. Company-wide figures may cover multiple diseases.</p><button id=axdownload>Export comparison</button>';
 $('axdownload').onclick=()=>pfCSV('financial_comparison.csv',[['Company','Concept','Start','End','Value','Unit','Accession'],...data.flatMap((a,i)=>a.map(r=>[sel[i].company,r.concept,r.start,r.end,r.val,r.unit,r.accn]))])
 }
 ['axco0','axco1','axm'].forEach(id=>$(id).onchange=chart);chart()
}
function evolution(){
 list(F.rows,['All mechanisms',...new Set(F.rows.map(r=>r[1]))],r=>box('<div class=axlabel>'+E(r[1])+' · '+E(r[0])+'</div><h3>'+E(r[2])+' → '+E(r[7])+'</h3><div class=axgrid>'+[[r[3],r[4],r[5],url(r[13])],['Hypothesis',r[6],'Design difference',r[10]],[r[8],r[9],r[12],url(r[14])]].map((a,i)=>box('<strong>'+E(a[0])+'</strong><p>'+E(a[1])+'</p>'+E(a[2])+'<p>'+(i===1?E(a[3]):a[3])+'</p>')).join('')+'</div><p>'+E(r[17])+' · Reviewed '+E(r[16])+'</p>'),F.headers,r=>r,(r,f)=>f==='All mechanisms'||r[1]===f)
}
function deals(){
 const boxplot=document.createElement('div');boxplot.className='axgrid';
 boxplot.innerHTML=[[3,'By transaction type'],[6,'By stage at announcement'],[1,'By buyer or investor']].map(([col,title])=>{
  const m=new Map();for(const r of dealRows){let v=r[col]||'Unspecified';m.set(v,(m.get(v)||0)+1)}
  return box('<h3>'+title+'</h3><p>Historical record count · top five</p>'+[...m].sort((a,b)=>b[1]-a[1]).slice(0,5).map(([v,n])=>'<span class=axnum>'+n+'</span>'+E(v)+bar(n,Math.max(...m.values()))).join(''))
 }).join('');
 $('axbody').before(boxplot);
 list(dealRows,['All transaction types',...new Set(dealRows.map(r=>r[3]))],r=>{
 let links=P.rows.filter(p=>p[1]&&r[5]&&p[1].toLowerCase()===r[5].toLowerCase()&&p[12]>r[0]);
 return fold(E(r[1])+' · '+E(r[2]),E([r[0],r[3],r[5],r[6]].join(' · ')),table(['Upfront / equity','Contingent','Total / ceiling'],[[r[9],r[10],r[11]].map(E)])+'<p>'+E(r[7])+' · '+E(r[12])+'</p><p>'+E(r[15])+' · '+E(r[16])+'</p>'+url(r[13],'Primary evidence')+' '+url(r[14],'Additional source')+'<h3>Later pipeline evidence</h3>'+(links.map(p=>'<p>'+E([p[1],p[10],p[11],p[12]].join(' · '))+' '+url(p[15])+'</p>').join('')||'No later exact asset match.'))
 },['Date','Buyer','Seller','Type','Relevance','Asset','Stage','Detail','MOA','Upfront','Contingent','Total','Context','URL','URL2','Royalty','Rights','Premium','Interpretation'],r=>r,(r,f)=>f==='All transaction types'||r[3]===f)
}
function news(d){
 list(d.articles,[],a=>box('<div class=axlabel>'+E(a.company)+' · '+E(a.date||'Date unavailable')+'</div><h3>'+E(a.title)+'</h3>'+a.sources.map((u,i)=>url(u,'Source '+(i+1))).join(' · ')),['Date','Company','Title','Sources'],a=>[a.date,a.company,a.title,a.sources.join(' | ')])
}
function assets(){
 const group=document.createElement('div');group.innerHTML='<div class=axrow>'+[0,1].map(i=>'<select aria-label="Asset '+(i+1)+'" id=axasset'+i+'>'+P.rows.map((r,j)=>'<option value="'+j+'">'+E(r[1])+' · '+E(r[2])+'</option>').join('')+'</select>').join('')+'</div><div id=axpairs></div>';
 $('axbody').replaceChildren(group);
 $('axasset1').selectedIndex=1;
 function redraw(){
 const pair=[0,1].map(i=>P.rows[Number($('axasset'+i).value)]);
 const keys=[2,5,6,7,8,10,11,12,13,17,19];
 $('axpairs').innerHTML=table(['Field',...pair.map(r=>E(r[1]))],[...keys.map(i=>[E(P.headers[i]),...pair.map(r=>E(r[i]))]),['Source',...pair.map(r=>url(r[15]))]])+'<button id=axassetexport>Export comparison</button>';
 $('axassetexport').onclick=()=>pfCSV('asset_comparison.csv',[P.headers,...pair])
 }
 $('axasset0').onchange=$('axasset1').onchange=redraw;redraw()
}
function quality(d){
 const h=d.health,counts=[['Configured',h.configured],['News retrieved',h.retrieved],['Issuers with current facts',d.issuers.filter(c=>c.current).length]];
 $('axbody').innerHTML='<div class=axgrid>'+counts.map(([t,n],i)=>box(E(t)+'<strong class=axk>'+n+(i<2?' / '+h.monitored:'')+'</strong>'+(i<2?bar(n,h.monitored):''))).join('')+'</div><h3>Run status</h3>'+table(['Optional step','Outcome'],Object.entries(h.jobs).map(row=>row.map(E)))+
 h.warnings.map(w=>'<p class=axwarn>'+E(w)+'</p>').join('')+Object.keys(h.timestamps).map(k=>'<div class=axflex><b>'+E(k)+'</b>'+E(h.timestamps[k])+'</div>').join('')+
 [...new Set(h.issues.map(i=>i[0]))].map(k=>{let rows=h.issues.filter(i=>i[0]===k);return fold(E(k)+' · '+rows.length,'Open review list',rows.map(r=>'<p>'+E(r.slice(1).join(' · '))+'</p>').join(''))}).join('')
}
const routes=[
 ['Companies','Company explorer',()=>{$('axbody').innerHTML=box('<a class=axmini href="./data/company_profiles.html" target="_blank" rel="noopener">Browse profiles and export evidence ↗</a> <button id=axcompare>Compare issuers</button>');$('axcompare').onclick=()=>go('Compare issuers')},'Search names and tickers, then open a profile to review the underlying evidence.'],
 ['Companies','Compare issuers',compare,'Compare up to eight reporting periods. Filing links are retained when comparable USD data are unavailable.'],
 ['Pipeline','Compare assets',assets,'Compare the recorded mechanisms, stages, trial IDs and sources. Check evidence dates before interpreting differences.'],
 ['Pipeline','Program review',review,'Check program and trial evidence separately. A lead is a review request. Baseline includes flagged programs.'],
 ['Clinical','Upcoming milestones',calendar,'Registry dates are estimates of primary completion. Results can be reported later. Month-only dates span the month.'],
 ['Mechanisms','Therapeutic evolution',evolution,'Follow a historical setback, hypothesis and alternative approach. A comparison does not establish causality.'],
 ['Companies','Deal follow-up',deals,'Inspect the stage at announcement and any later exact asset-name matches. Verify ownership before drawing conclusions.'],
 ['Intelligence','Grouped news',news,'Announcements grouped by company, headline and publication date. Undated entries require matching source URLs.'],
 ['Intelligence','Coverage audit',quality,'Check refresh dates, collection gaps and unresolved evidence. A missing source cannot establish inactivity.']
];
let loaded;
for(const [section,name,fn,note] of routes){
 groups[section].splice(1,0,name);tabs.push(name);
 v5routes[name]=async()=>{
 const v=$('view');v.innerHTML='<section class=apx><div class=axlabel>'+E(section)+'</div><h2>'+E(name)+'</h2><p>'+E(note)+'</p><div id=axbody>Loading evidence…</div></section>';
 try{
 if(!loaded)loaded=fetch('./data/platform.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()});
 const d=await loaded;if(tab!==name)return;fn(d)
 }catch(e){loaded=null;if(tab===name&&$('axbody'))$('axbody').textContent='Evidence unavailable. Refresh after the next successful build. '+e.message}
 }
}
const guide=v5routes['User Guide'];
v5routes['User Guide']=function(){guide();const root=$('ug-root');if(!root)return;
 const panel=document.createElement('section');panel.className='apx';panel.innerHTML=box('<h3>Company and evidence tools</h3>'+routes.map(([s,n,f,t])=>'<p><button type=button data-open="'+E(n)+'">'+E(n)+'</button> '+E(t)+'</p>').join(''));panel.querySelectorAll('button').forEach(b=>b.onclick=()=>go(b.dataset.open));root.firstElementChild?.after(panel)};
})();
