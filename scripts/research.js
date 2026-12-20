'use strict';
const $=id=>document.getElementById(id),esc=x=>String(x??'—').replace(/[<>&"']/g,c=>'&#'+c.charCodeAt(0)+';');
const fmt=x=>Number.isFinite(x)?x.toLocaleString('en-US',{maximumFractionDigits:2}):'—',usd=x=>Number.isFinite(x)?'$'+fmt(x)+'m':'—',pct=x=>Number.isFinite(x)?fmt(x)+'%':'—',link=(u,l='Source')=>/^https:\/\//i.test(u||'')?'<a rel="noopener noreferrer" target="_blank" href="'+esc(u)+'">'+esc(l)+' ↗</a>':'—';
const name=x=>String(x||'').trim().toLowerCase(),eq=(x,y)=>name(x)===name(y),match=x=>eq(x,company),url=x=>'./?company='+encodeURIComponent(x);
const table=(head,rows)=>rows.length?'<div class="scroll"><table><thead><tr>'+head.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+(x??'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<p>No matched records in this snapshot.</p>';
const metrics=pairs=>'<div class="kpis">'+pairs.map(([k,v])=>'<div><b>'+esc(v)+'</b>'+esc(k)+'</div>').join('')+'</div>';
function bars(rows,format=usd){
 const a=rows.filter(x=>Number.isFinite(x[1])),mx=Math.max(1e-12,...a.map(r=>Math.abs(r[1])));
 return a.map(([k,v])=>'<div class="plot '+(v<0?'negative':'')+'"><span>'+esc(k)+'</span><i style="width:'+100*Math.abs(v)/mx+'%"></i><b>'+format(v)+'</b></div>').join('')
}
const part=(n,h,body,open=false)=>'<details '+(open?'open':'')+'><summary><span>'+n+'</span>'+h+'</summary>'+body+'</details>';
const labels={},nums=(schema)=>'<div class="grid">'+Object.entries(schema).map(([k,l])=>{labels[k]=l;return '<label>'+esc(l)+'<input data-model id="'+k+'" type="number" step="any" min="0" placeholder="Unknown"></label>'}).join('')+'</div>';
const notes=(k,l)=>'<label>'+l+'<textarea data-model id="'+k+'"></textarea></label>';
let data,facts,company,issuer,assets,companies,watch=[],stored={},base={},key,latest,annual,ocf,initial,active,coverage,records,output;
const cash='CashAndCashEquivalentsAtCarryingValue',invest='ShortTermInvestments',flow='NetCashProvidedByUsedInOperatingActivities',rd='ResearchAndDevelopmentExpense';
const revenue=r=>r?.v.Revenues||r?.v.RevenueFromContractWithCustomerExcludingAssessedTax;
const revlink=r=>link(revenue(r)?.[1]||r?.v[flow]?.[1]||r?.v[rd]?.[1]);
const progs=c=>data.science.filter(x=>x.company.split(' / ').some(v=>eq(v,c))||eq(x.company,c));
const ncts=x=>[...new Set((JSON.stringify([x.trials,x.studyLinks]).match(/NCT\d{8}/g)||[]))];
function financial(){
 const rows=issuer?.facts||[];
 latest=rows.find(r=>r.period==='instant');annual=rows.find(r=>r.period==='annual'&&revenue(r));ocf=rows.find(r=>r.date===latest?.date&&r.v[flow]?.[2]>0);
 const bal=latest?.v||{},cf=ocf?.v[flow],cashVal=bal[cash]?.[0],sti=bal[invest]?.[0];
 base={liquid:Number.isFinite(cashVal)&&Number.isFinite(sti)?+(cashVal+sti).toFixed(6):null,burn:cf&&cf[0]<0?+(-cf[0]*30.4375/cf[2]).toFixed(5):null,base:revenue(annual)?.[0]};
 const vy=issuer?.ticker==='VYGR'&&annual?.date==='2025-12-31'&&base.base===40.374;
 const bi=issuer?.ticker==='BIIB'&&annual?.date==='2025-12-31'&&base.base===9890.6;
 const sources=vy?'<h3>FY2025 collaboration revenue</h3>'+bars([['Neurocrine · 2023',30.5],['Neurocrine · 2019',3.5],['Novartis · 2023',5.9]])+'<p>Selected agreements, rounded. Total collaboration revenue $40.374m. '+link('https://www.sec.gov/Archives/edgar/data/1640266/000110465926025197/vygr-20251231x10k.htm','Annual report')+'</p>':bi?'<h3>FY2025 revenue mix</h3>'+bars([['Product sales',7119.4],['Anti-CD20 programs',1860.6],['AD collaboration',177.7],['Manufacturing, royalties and other',732.9]])+'<p>'+link('https://investors.biogen.com/static-files/030785c5-f80d-476a-b2a2-ceb0a4672d4d#page=111','Annual report')+'</p>':'';
 const statements=rows.filter(x=>x.period!=='instant').map(r=>[esc(r.date),esc(r.period),usd(revenue(r)?.[0]),usd(r.v[rd]?.[0]),usd(r.v[flow]?.[0]),revlink(r)]);
 const filings=records.filter(x=>match(x.company)).sort((a,b)=>String(b.date).localeCompare(a.date));
 const forms=new Map;
 const report=filings.map(x=>{const k=x.form,older=filings.find(y=>y.form===k&&y.date<x.date);forms.set(k,1);
 return [esc(x.date),link(x.source,k),esc(x.excerpt||x.items||'Review filing'),older?link(older.source,older.date):'—']});
 return '<p>USD millions · Balance date '+esc(latest?.date)+' · '+link(issuer?.source,'Issuer facts')+'</p>'+metrics([['Cash',usd(cashVal)],['Short-term investments',usd(sti)],['Long-term securities, excluded',usd(bal.MarketableSecuritiesNoncurrent?.[0])],['Historical burn / month',usd(base.burn)]])+
 '<p>Default liquidity needs both current components at the same date. Review availability before modeling. Historical operating cash flow uses '+esc(cf?.[2])+' days. Positive cash flow gives no burn estimate.</p>'+
 sources+table(['Period end','Fiscal basis','Revenue','R&D','Operating cash flow','Evidence'],statements)+
 '<h3>Filing comparison · '+filings.length+' documents</h3><p>Open the previous same-form filing beside the current one. Excerpts are leads for review.</p><select id="form" aria-label="SEC form"><option value="">All forms</option>'+[...forms.keys()].map(x=>'<option>'+esc(x)+'</option>').join('')+'</select><div id="filings"></div>'+
 '<template id="filingData">'+esc(JSON.stringify(report))+'</template>'
}
function clinical(){
 const ids=new Set(assets.flatMap(ncts)),ev=data.events.filter(e=>match(e.company)||ids.has(e.id)).sort((a,b)=>a.date.localeCompare(b.date));
 const pairs=data.pairs.filter(y=>assets.some(x=>[y.asset,y.alternative].includes(x.asset)));
 const ci=data.ci.filter(y=>ids.has(y.trial)),safety=data.safety.filter(y=>ids.has(y.trial));
 return '<p>Exact developer names and linked trial identifiers only. A registry completion is not a readout. Headlines mentioning dates need confirmation.</p>'+
 table(['Asset','Stage','Status','Mechanism','Evidence'],assets.map(x=>[esc(x.asset),esc(x.stage),esc(x.status),esc(x.moa),link(x.source)]))+
 '<h3>Milestones and guidance leads</h3>'+table(['Timing','Basis','Evidence'],[...ev.map(x=>[esc(x.date),'Registry estimate',link(x.source,x.id)]),...data.windows.filter(x=>match(x.company)).map(x=>[esc(x.date),'Announcement date',link(x.source,x.title)])])+
 '<h3>Reported outcomes · study-specific intervals</h3>'+table(['Study','Outcome','Arms','Interval / estimate','P'],ci.map(x=>[link(x.source,x.trial),esc([x.title,x.time].join(' · ')),esc(x.arms.join(' vs ')),esc(x.metric+' · '+x.ci.join(' / ')+' '+x.unit),esc(x.p)]))+
 '<h3>Safety by study arm</h3>'+table(['Study','Arm','Window','Serious events · affected / at risk','Deaths / at risk'],safety.map(x=>[link(x.source,x.trial),esc(x.arm),esc(x.window),...[x.serious,x.deaths].map(a=>Array.isArray(a)&&a[0]!=null&&a[1]>0?esc(a.join(' / '))+' · '+pct(100*a[0]/a[1]):'—')]))+
 '<h3>FITE · proposed comparisons</h3><p>These are screening hypotheses. A stopped study does not establish a mechanism failure. <a href="../#atlas/evolution">Curated evidence →</a></p>'+table(['Index','Alternative','Reason to review','Mechanism comparison'],pairs.map(x=>[link(x.source,x.asset),esc(x.alternative),esc(x.reason),esc(x.mechanisms.join(' / '))]))
}
function competition(){
 const fam=new Set(assets.map(x=>x.family).filter(x=>x&&!/other|multidomain/i.test(x)));
 const peers=data.science.filter(x=>fam.has(x.family)&&!assets.includes(x));
 const rows=peers.map(x=>{const similar=assets.filter(a=>a.family===x.family),target=similar.some(a=>a.target&&eq(a.target,x.target)),mod=similar.some(a=>a.modality&&eq(a.modality,x.modality));return {x,target,mod}}).sort((a,b)=>(2*b.target+b.mod)-(2*a.target+a.mod));
 const names=[...new Set(rows.flatMap(({x})=>x.company.split(' / ')))];
 const issuers=facts.issuers.filter(x=>names.some(n=>eq(n,x.company)));
 return '<p>Shared mechanism families, excluding broad “Other” labels. Exact targets rank first, then modality. Similarity does not establish a direct competitor or clinical superiority.</p>'+
 table(['Developer','Candidate','Family','Stage','Target / modality','Shared traits'],rows.map(({x,target,mod})=>['<a href="'+url(x.company.split(' / ')[0])+'">'+esc(x.company)+'</a>',link(x.source,x.asset),esc(x.family),esc(x.stage),esc(x.target+' · '+x.modality),target&&mod?'Target + modality':target?'Target':mod?'Modality':'Family']))+
 '<h3>Public peers · most recent annual observations</h3>'+table(['Peer','Period','Sales','R&D','Operating cash flow','Evidence'],issuers.map(y=>{let r=y.facts.find(r=>r.period==='annual'&&revenue(r));return [esc(y.company),esc(r?.date),usd(revenue(r)?.[0]),usd(r?.v[rd]?.[0]),usd(r?.v[flow]?.[0]),revlink(r)]}))+
 '<h3>Competitive scorecard</h3><p>Analyst inputs from 0 to 10 for a selected asset and peer. Cite evidence in the note. Equal weights, all five required. Compare similar stages only.</p>'+notes('who','Asset, benchmark and supporting references')+
 nums({eff:'Efficacy',safe:'Safety',route:'Convenience',ip:'Exclusivity',fund:'Financing strength',peff:'Peer efficacy',psafe:'Peer safety',proute:'Peer convenience',pip:'Peer exclusivity',pfund:'Peer financing strength'})+'<div id="scores"></div>'+
 '<h3>Moat and competitive threats</h3>'+nums({expiry:'Patent expiry year',entrant:'Competitor launch year'})+notes('moat','Patent scope, technology, manufacturing and commercial access')+'<div id="moatOut"></div>'
}
function inputs(){
 return '<h3>Financing assumptions</h3><p>USD millions unless indicated. The reference date is the balance date. Enter months from that date to a confirmed event, including any expected reporting lag.</p>'+
 '<div class="flex"><label>Use registry milestone for timing only <select id="eventWindow"><option value="">Choose a registry estimate</option>'+data.events.filter(e=>latest&&e.date&&e.date.slice(0,7)>=latest.date.slice(0,7)&&(match(e.company)||assets.some(x=>ncts(x).includes(e.id)))).map(e=>'<option value="'+esc(e.date.slice(0,7))+'">'+esc(e.id+' · '+e.date)+'</option>').join('')+'</select></label></div><p>Estimated months from balance date to month-end. This does not forecast a readout.</p>'+
 nums({liquid:'Available liquidity',burn:'Monthly burn',months:'Months to catalyst',guidance:'Management runway · months',debt:'Debt',price:'Price · USD',shares:'Basic shares · m',diluted:'Diluted shares · m',raise:'Gross raise',fees:'Fees %',discount:'Offer discount %'})+
 '<div id="funding"></div><h3>Where does revenue come from?</h3><p>Annual reference period ending '+esc(annual?.date||'no matched annual fact')+'</p><p>Reconcile non-overlapping annual buckets to the same period. AD revenue cuts across these categories. Financing proceeds are excluded.</p>'+
 (issuer?.ticker==='BIIB'?'<p>FY2025 reference · '+link('https://investors.biogen.com/static-files/030785c5-f80d-476a-b2a2-ceb0a4672d4d#page=111','Biogen 10-K')+'. FY2025 maps anti-CD20 plus Alzheimer’s collaborations to collaborations. Royalties are included in Other alongside manufacturing, so the separate royalty bucket starts at zero. This is not a reported zero.</p>':'')+
 nums({base:'Annual revenue',products:'Product sales',collab:'Collaborations',royalty:'Royalties and licenses',other:'Other operating revenue',ad:'AD revenue included',lost:'Own AD sales displaced'})+
 '<div id="mix"></div><h3>How large is the opportunity?</h3><p>One territory and one market for all inputs. Annual net price is USD per patient. Adoption and exposure apply to the entire eligible market.</p>'+
 nums({population:'Population',eligible:'Eligible %',adoption:'Treated %',exposure:'Annual exposure %',priceYear:'Annual net price',share:'New drug share %',oldMarket:'Current market · $m',incumbent:'Current rival share %',split:'Loss assigned to rival %'})+
 '<p>Assumes equal net prices and unchanged incumbent mix before launch. Loss allocation is the fraction of new share points taken from the named rival, with the remainder taken from other products.</p>'+
 '<label>Economic structure<select data-model id="contract"><option value="sales">Net sales entitlement</option><option value="royalty">Royalty</option><option value="profit">Profit split</option></select></label>'+
 nums({rights:'Entitlement %',margin:'Cash margin %'})+notes('terms','Territory, competing product, partner, license terms and source')+'<div id="commercial"></div>'+
 '<h3>Risk-adjusted valuation</h3><p>Annual cash flows ramp linearly to peak, then remain flat through commercial life. Enter the present value of expected remaining costs, already weighted for development risk. All dates and prices should align with the valuation date.</p>'+
 nums({delay:'Full years before sales',ramp:'Years to peak',life:'Years on market',rate:'Discount rate %',pos:'Approval probability %',cost:'Expected costs · PV',otherEV:'Other business EV'})+
 '<div id="valuation"></div><h3>Scenario comparison</h3><p>Low and high scenarios vary market share and probability only. Adjust other inputs above for separate runs.</p>'+nums({low:'Low share %',lowP:'Low probability %',high:'High share %',highP:'High probability %'})+'<div id="cases"></div>'
}
function markets(){
 const deals=data.deals,news=data.news.filter(x=>match(x.company)).sort((a,b)=>String(b.date).localeCompare(a.date));
 return '<h3>Transactions by stage</h3><p>All covered transactions. Upfront and contingent payments stay separate. Headline values may include milestones.</p>'+
 table(['Announced','Acquirer / counterparty','Asset','Stage','Upfront','Contingent','Headline'],deals.map(x=>[link(x.source,x.date),esc(x.buyer+' / '+x.seller),esc(x.asset),esc(x.stage),esc(x.upfront),esc(x.contingent),esc(x.total)]))+
 '<h3>Event exposure</h3>'+table(['Date','Company coverage','Attribution'],news.slice(0,15).map(x=>[esc(x.date),link(x.source,x.title),esc(x.channel)]))+
 notes('event','Event, potential beneficiaries, threats and concurrent disclosures')+
 '<h3>Relative stock reaction</h3><p>Paste adjusted closes from an authorized source in trading order. Start with the pre-event close, followed by up to 30 sessions. Each line uses YYYY-MM-DD,stock,XBI,SPY. No header. Check for missing sessions.</p>'+notes('prices','Daily adjusted series')+'<div id="reaction"></div>'
}
function render(){
 issuer=facts.issuers.find(x=>match(x.company));assets=progs(company);
 const f=extraFacts()+financial();
 key='nda-model-v1:'+company;stored=read(key,{});
 initial={...base,contract:'sales'};
 if(issuer?.ticker==='VYGR'&&annual?.date==='2025-12-31'&&base.base===40.374)Object.assign(initial,{products:0,collab:40.374,other:0,royalty:0});
 if(issuer?.ticker==='BIIB'&&annual?.date==='2025-12-31'&&base.base===9890.6)Object.assign(initial,{products:7119.4,collab:2038.3,other:732.9,royalty:0});
 $('page').innerHTML='<small>Equity research &nbsp; / &nbsp; Snapshot '+esc(data.updated.slice(0,10))+'</small><h1>'+esc(company)+'</h1><p>'+esc(issuer?.ticker||'No matched issuer')+' · '+assets.length+' matched programs · '+link(issuer?.source,'SEC facts')+'</p><div id="headline"></div>'+
 '<div class="flex"><button id="save" class="primary">Save on device</button><button id="example">Try fictional assumptions</button><button id="reset">Reset inputs</button><button id="clearModel">Delete saved model</button><button id="toggle">Expand all</button></div><div class="band" id="state"></div>'+
 part('01','Financial statements and filings',f,true)+part('02','Clinical evidence and milestones',clinical())+part('03','Competition and defensibility',competition())+
 part('04','Funding, market share and valuation',inputs())+part('05','Deals, events and share performance',markets())+
 part('06','My research brief',notes('thesis','Investment thesis and sources')+notes('upside','Bull case and key assumptions')+notes('downside','Bear case and what would change the thesis')+nums({threshold:'Runway alert below · months'})+'<div id="monitor"></div><p>Saved locally on this browser. Open the Atlas account for email preferences. Local scenarios and thresholds are never sent to the email service.</p><a href="../">Atlas account and alerts →</a>')+
 part('07','Evidence and model checks','<div id="checks"></div><p>Detailed inputs below are in USD millions. Dates, units and missing facts matter. Inspect the filing before relying on a comparison.</p>'+table(['Date','Basis','Reported concept','USD m','Filing'],(issuer?.facts||[]).flatMap(r=>Object.entries(r.v).map(([k,v])=>[esc(r.date),esc(r.period),esc(k),fmt(v[0]),link(v[1])]))))+'<div id="printNotes"></div>';
 document.querySelectorAll('[data-cloud]').forEach(b=>b.onclick=()=>accountTools(b.dataset.cloud));
 if($('applyClose'))$('applyClose').onclick=()=>{if(active)return alert('Reset the fictional example first.');if(!$('price').value||confirm('Replace the current price with the dated close?')){$('price').value=issuer.quote[1];$('price').dispatchEvent(new Event('input',{bubbles:true}))}};
 const report=JSON.parse($('filingData').content.textContent);$('form').onchange=()=>{$('filings').innerHTML=table(['Date','Form','Disclosure lead','Prior form'],report.filter(x=>!$('form').value||x[1].includes('>'+$('form').value+' ↗')))};$('form').onchange();
 $('watch').textContent=watch.includes(company)?'Unfollow':'Follow';
 $('toggle').onclick=()=>{const expand=$('toggle').textContent==='Expand all';document.querySelectorAll('details').forEach(d=>d.open=expand);$('toggle').textContent=expand?'Collapse all':'Expand all'};
 $('reset').onclick=()=>{if(confirm('Reset this worksheet to snapshot values? Save to replace the stored version.')){dirty=true;fill(initial,false)}};
 $('example').onclick=()=>{if(confirm('Replace visible numeric inputs with fictional values for a demonstration? Unsaved changes will be lost.')){dirty=true;fill(example,true);const d=document.querySelectorAll('details')[3];d.open=true;d.scrollIntoView()}};
 $('eventWindow').onchange=()=>{const v=$('eventWindow').value;if(!v)return;const [y,m]=v.split('-').map(Number);$('months').value=Math.max(0,(Date.UTC(y,m,0)-Date.parse(latest.date))/86400000/30.4375).toFixed(2);update()};
 $('page').oninput=()=>{dirty=true;update();$('msg').textContent='Unsaved edits'};
 fill(stored.values||initial,stored.example||false);
}
const example={price:10,shares:100,diluted:110,liquid:120,burn:10,months:16,debt:20,raise:60,fees:5,discount:20,base:5000,ad:500,lost:0,products:3000,collab:1000,other:500,royalty:500,population:2000000,eligible:100,adoption:30,priceYear:20000,exposure:80,share:25,incumbent:55,oldMarket:8000,split:60,rights:70,margin:40,contract:'sales',pos:40,delay:3,ramp:5,life:12,rate:12,cost:150,otherEV:200,low:10,high:40,lowP:20,highP:60,threshold:12};
function stack(a,b,c){
 return '<div style="display:flex;height:20px;border-radius:3px;overflow:hidden">'+[a,b,c].map((x,i)=>'<div style="width:'+Math.max(0,x)+'%;background:'+['#116956','#b65838','#9cad9e'][i]+'"></div>').join('')+'</div>'
}
const fields=()=>[...document.querySelectorAll('[data-model]')];
function fill(values,demo){
 $('eventWindow').value='';
 active=demo;fields().forEach(e=>e.value=values[e.id]??'');update()
}
function update(){
 const x=Object.fromEntries(fields().map(e=>[e.id,e.type==='number'?e.value===''?null:Number(e.value):e.value]));
 const r=calculate(x),warn=[...r.warnings],ok=Number.isFinite;
 output={x,r};
 if(!ok(x.base)&&!active)warn.push('No annual revenue baseline');
 if(ok(x.months)&&x.months>600)warn.push('Check catalyst timing');
 if(ok(x.share)&&ok(x.rights)&&!x.terms.trim())warn.push('Document economic rights');
 if(x.ramp>x.life&&ok(x.life))warn.push('Check ramp and exclusivity assumptions');
 $('state').textContent=(active?'FICTIONAL DEMO • All model outputs below use invented inputs. Financial statements remain sourced. ':'Scenario • Editable inputs, including any defaults from the snapshot. ')+(stored.stamp&&stored.stamp!==data.updated?'Saved values are from a previous snapshot. Recheck dates. ':'')+'A dash means incomplete or inapplicable. No live security prices. Avoid confidential data on shared devices.';
 $('headline').innerHTML=metrics([['Runway · months',fmt(r.run)],[Number.isFinite(r.cushion)?'Funding cushion · months':'Available liquidity · model',Number.isFinite(r.cushion)?fmt(r.cushion):usd(x.liquid)],[Number.isFinite(r.sales)?'Peak product sales':'Annual revenue · model',Number.isFinite(r.sales)?usd(r.sales):usd(x.base)],[Number.isFinite(r.npv)?'Asset rNPV':'Matched filings',Number.isFinite(r.npv)?usd(r.npv):records.filter(v=>match(v.company)).length]]);
 $('funding').innerHTML=metrics([['New shares · m',fmt(r.newShares)],['Post-raise shares · m',fmt(r.total)],['Ownership dilution',pct(r.dilution)],['Net proceeds',usd(r.proceeds)],['Runway after issue · months',fmt(r.extended)],['Gap to catalyst',usd(r.gap)],['Calculated less guidance · months',ok(x.guidance)&&ok(r.run)?fmt(r.run-x.guidance):'—']]);
 const mix=[['Products',x.products],['Collaborations',x.collab],['Royalty / license',x.royalty],['Other',x.other]];
 const complete=mix.every(a=>ok(a[1]))&&ok(x.base),sum=mix.reduce((s,i)=>s+i[1],0);
 if(complete&&Math.abs(sum-x.base)>.01)warn.push('Revenue buckets do not match annual sales');
 $('mix').innerHTML=bars(mix)+'<p>Bucket check · '+(complete?usd(sum-x.base)+' difference':'Incomplete')+' · Current AD concentration '+(x.base>0&&ok(x.ad)?pct(x.ad*100/x.base):'—')+'</p>';
 $('commercial').innerHTML=metrics([['TAM · full population',usd(r.tam)],['Eligible market',usd(r.sam)],['Treated market',usd(r.market)],['Patients on drug',fmt(r.patients)],['Peak entitlement',usd(r.take)],['Risk-weighted entitlement',usd(r.weighted)],['Modeled annual revenue',usd(r.future)],['Revenue growth',pct(r.growth)],['Future AD mix',pct(r.adFuture)]])+
 '<p>Royalty and sales modes assume entitlement is recognized revenue. Profit split shows economics only. Validate accounting separately.</p>'+
 (ok(r.kept)?'<h3>Market share · before and after</h3><p>Green = new therapy · Rust = named rival · Sage = others</p>'+stack(0,x.incumbent,100-x.incumbent)+'<p>Before · '+pct(x.incumbent)+' rival</p>'+stack(x.share,x.incumbent-x.share*x.split/100,100-x.incumbent-x.share*(1-x.split/100))+'<p>After · '+pct(x.share)+' new therapy, '+pct(x.incumbent-x.share*x.split/100)+' rival</p>'+table(['Market','Before','After','Change'],[['Named rival',usd(r.old),usd(r.kept),usd(r.delta)],['Others',usd(x.oldMarket-r.old),usd(r.other),usd(r.other-x.oldMarket+r.old)],['New asset','$0m',usd(r.sales),usd(r.sales)]])+bars([['Rival',r.kept],['Others',r.other],['New drug',r.sales]]):'');
 $('valuation').innerHTML=metrics([['Market cap',usd(r.cap)],['Enterprise value',usd(r.ev)],['Success PV',usd(r.pv)],['Equity value',usd(r.equity)],['USD per diluted share',fmt(r.perShare)],['Implied success probability',pct(r.implied)]])+
 '<p>Pre-financing values. No terminal value. Success cash flow uses your cash margin once. Implied probabilities outside 0–100% indicate inconsistent assumptions.</p>'+
 table(['Year','Share %','Product sales','Entitlement','Cash flow','Risk-adjusted PV'],(r.years||[]).map(a=>a.map(fmt)));
 if(ok(x.low)&&ok(x.share)&&x.low>x.share||ok(x.high)&&ok(x.share)&&x.high<x.share||ok(x.lowP)&&ok(x.pos)&&x.lowP>x.pos||ok(x.highP)&&ok(x.pos)&&x.highP<x.pos)warn.push('Check scenario ordering');
 if(ok(r.implied)&&(r.implied<0||r.implied>100))warn.push('Implied probability outside 0–100%');
 const cases=[['Low',x.low,x.lowP],['Base',x.share,x.pos],['High',x.high,x.highP]];
 $('cases').innerHTML=table(['Case','Share','Success','Sales','rNPV','USD/share'],cases.map(([l,share,pos])=>{const y=calculate({...x,share,pos});return [l,pct(share),pct(pos),usd(y.sales),usd(y.npv),fmt(y.perShare)]}))+
 table(['rNPV · share ↓ / success →',...cases.map(a=>pct(a[2]))],cases.map(([l,share])=>[pct(share),...cases.map(([,,pos])=>usd(calculate({...x,share,pos}).npv))]));
 const scores=['','p'].map(p=>['eff','safe','route','ip','fund'].map(k=>x[p+k]));
 $('scores').innerHTML=bars(scores.map((a,i)=>[i?'Peer':'Asset',a.every(v=>ok(v)&&v>=0&&v<=10)?a.reduce((s,t)=>s+t)/5:null]),fmt);
 if(scores.flat().some(v=>v>10))warn.push('Score exceeds 10');
 $('moatOut').textContent=ok(x.expiry)&&ok(x.entrant)?'Competitor entry minus expiry · '+(x.entrant-x.expiry)+' years. Patent scope and enforceability require review.':'';
 $('reaction').innerHTML='';
 if(x.prices.trim())try{$('reaction').innerHTML=table(['Sessions','End','Stock','XBI','SPY','vs XBI · pp','vs SPY · pp'],returnSeries(x.prices.trim().split(/\n/).map(l=>l.split(',').map((v,i)=>i?Number(v):v.trim()))).map(([n,d,...v])=>[n,d,...v.map(fmt)]))}catch(e){warn.push(e.message)}
 if(ok(r.run)&&ok(x.threshold)&&r.run<x.threshold)warn.push('Runway below your alert threshold');
 if(r.cushion<0)warn.push('Funding gap before catalyst');
 if(!latest)warn.push('No matched balance sheet');
 if(latest&&(Date.parse(data.updated)-Date.parse(latest.date))/86400000>180)warn.push('Balance sheet older than 180 days');
 if(!ok(base.liquid))warn.push('Current investment or cash field missing');
 if(!complete)warn.push('Revenue breakdown incomplete');
 if(stored.stamp&&stored.stamp!==data.updated)warn.push('Saved model uses a prior snapshot');
 coverage=[...new Set([...warn,...(issuer?.warnings||[])])];
 $('checks').innerHTML=coverage.map(s=>'<p class="warn">'+esc(s)+'</p>').join('')||'No automated flags. Manual review remains necessary.';
 $('monitor').textContent=coverage.join(' · ')||'No local triggers';
 $('state').textContent+=' '+warn.join(' · ');
}
function read(k,f){try{return JSON.parse(localStorage.getItem(k))||f}catch{return f}}
function write(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true}catch{$('msg').textContent='Storage unavailable. Export a copy instead.';return false}}
function options(names){
 $('choose').innerHTML=(names.includes(company)?'':'<option disabled selected>Choose a match</option>')+names.map(n=>'<option '+(n===company?'selected':'')+'>'+esc(n)+'</option>').join('')||'<option disabled>No matches</option>';
}
let dirty=false;
function change(n){
 if(!companies.includes(n))return;
 if(dirty&&!confirm('Discard unsaved inputs and open another company?'))return options(companies);
 $('msg').textContent='';dirty=false;company=n;history.replaceState(null,'',url(company));$('find').value='';options(companies);render()
}
function save(){
 const model={flags:coverage,values:output.x,example:active,stamp:data.updated,balance:latest?.date};
 if(write(key,model)){stored=model;dirty=false;$('msg').textContent='Saved locally · '+company;update()}
}
function exportCSV(){
 const safe=v=>{const s=String(v??'');return '"'+(typeof v==='string'&&/^\s*[=+@-]/.test(s)?"'":'')+s.replaceAll('"','""')+'"'};
 const lines=[['NeuroDrug Atlas',company,data.updated,active?'FICTIONAL DEMO':'Scenario'],['Issuer source',issuer?.source],['Inputs','USD millions unless specified'],...Object.entries(output.x).map(([k,v])=>[labels[k]||k,v]),['Outputs'],...Object.entries(output.r).filter(([k,v])=>!Array.isArray(v)),['Checks',coverage.join(' | ')],['Year','Share %','Sales','Entitlement','Cash flow','Risk-adjusted PV'],...(output.r.years||[])];
 for(const t of document.querySelectorAll('#page table')){lines.push([]);for(const row of t.rows)lines.push([...row.cells].map(c=>c.textContent+(c.querySelector('a')?' '+c.querySelector('a').href:'')))}
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+lines.map(l=>l.map(safe).join(',')).join('\r\n')],{type:'text/csv'}));a.download='Atlas-'+company.replace(/\W/g,'-')+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)
}
let opened=[];
window.onbeforeprint=()=>{opened=[...document.querySelectorAll('details:not([open])')];opened.forEach(d=>d.open=true);$('printNotes').textContent=fields().filter(e=>e.tagName==='TEXTAREA'&&e.value).map(e=>e.parentNode.textContent+'\n'+e.value).join('\n\n')};
window.onafterprint=()=>{opened.forEach(d=>d.open=false);$('printNotes').textContent=''};
Promise.all(['../data/master.json','facts.json'].map(u=>fetch(u).then(r=>{if(!r.ok)throw Error('Missing '+u);return r.json()}))).then(([a,b])=>{
 data=a;facts=b;records=b.filings;
 companies=[...new Set([...b.directory.filter(x=>x.sec_url).map(x=>x.company),...a.companies.map(x=>x.company),...b.issuers.map(x=>x.company),...a.science.flatMap(x=>[x.company,...x.company.split(' / ')])].filter(Boolean))].sort();
 watch=read('nda-research-watch',[]);
 const desired=new URLSearchParams(location.search).get('company');
 if(desired&&!companies.some(n=>eq(n,desired)))companies.push(desired.slice(0,180));
 change(companies.find(n=>eq(n,desired))||companies.find(n=>n==='Biogen')||companies[0]);
 $('choose').onchange=()=>change($('choose').value);
 $('find').oninput=e=>options(companies.filter(c=>name(c+' '+(b.issuers.find(x=>eq(x.company,c))?.ticker||'')).includes(name(e.target.value))));
 $('find').onkeydown=e=>{if(e.key==='Enter')change($('choose').querySelector('option:not([disabled])')?.value)};
 $('watch').onclick=()=>{watch=watch.includes(company)?watch.filter(x=>x!==company):[...watch,company];if(write('nda-research-watch',watch))$('watch').textContent=watch.includes(company)?'Unfollow':'Follow'};
 $('saved').onclick=()=>{if(!watch.length)return alert('Follow a company to start a local list.');options(watch);$('find').value='';$('choose').focus();$('msg').textContent='Local watchlist · '+watch.map(n=>{const m=read('nda-model-v1:'+n,{});return n+' ('+(m.example?'demo · ':'')+(m.flags?.join(', ')||'no saved flags')+')'}).join(' · ')};
 $('clearModel').onclick=()=>{if(confirm('Delete saved model for this company from this browser?')){localStorage.removeItem(key);stored={};dirty=false;fill(initial,false);$('msg').textContent='Removed saved model'}};
 $('export').onclick=exportCSV;$('print').onclick=()=>window.print();
 $('page').onclick=e=>{if(e.target.id==='save')save()}
}).catch(e=>{$('page').textContent='Research data unavailable. Return to Companies and check the release files.';console.error(e)})

async function accountCall(path,body={}){
 const r=await fetch('https://accounts.neurodrugatlas.com/'+path,{method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(12000)});
 if(!r.ok)throw Error(r.status===401?'Sign in on the homepage, then refresh your account list.':r.status===409?'Your account changed elsewhere. Refresh before trying again.':'Account unavailable or workspace limit reached. Local follows are unchanged.');
 return r.json()
}
let profile=null;
async function accountTools(mode){
 const status=$('cloudNote'),selected=company;
 if(!status)return;
 const buttons=[...document.querySelectorAll('#cloud button')];
 buttons.forEach(b=>b.disabled=true);
 status.textContent='Checking account…';
 try{
  $('briefLinks').textContent='';
  const [me,list]=await Promise.all([accountCall('me'),fetch('../data/catalog.json').then(r=>r.json())]);
  const item=list.find(x=>x.group==='companies'&&eq(x.name,selected));
  const present=me.space.watch.some(x=>x.group==='companies'&&eq(x.name,selected));
  if(mode==='toggle'){
   if(!status.isConnected||!item||!profile||profile.email!==me.email||profile.rev!==me.rev||profile.company!==selected||company!==selected)throw Error('Refresh your account list before editing.');
   const next=structuredClone(me.space);
   if(present)next.watch=next.watch.filter(x=>x.group!=='companies'||!eq(x.name,selected));
   else next.watch.push({group:'companies',name:item.name,path:item.path});
   const result=await accountCall('space',{account:me.email,rev:me.rev,space:next});
   me.rev=result.rev;me.space=next;
  }
  if(!status.isConnected)return;
  const names=me.space.watch.filter(x=>x.group==='companies').map(x=>x.name);
  profile={company:selected,email:me.email,rev:me.rev};
  $('cloudEdit').hidden=!item;$('cloudEdit').textContent=names.includes(item?.name)?'Unfollow in account':'Follow in account';
  $('cloudLinks').innerHTML=names.map(n=>'<a href="'+esc(url(n))+'">'+esc(n)+'</a>').join(' · ');
  status.textContent=names.length+' synced companies. '+(item?'':'No exact catalog profile for this company. ')+(me.prefs.enabled?'Digest enabled · '+(me.prefs.freq||'weekly'):'Digest off')+'. Following does not subscribe you.';
  if(mode==='preview'){
   const x=await accountCall('preview',{account:me.email});
   status.textContent+=' Last seven days through '+x.stamp.slice(0,10)+' · '+x.items.length+' matches. Preview only.';
   $('briefLinks').innerHTML=x.items.map(r=>'<p>'+link(r.source,r.title)+'</p>').join('')
  }
 }catch(e){
  profile=null;status.textContent=e instanceof TypeError?'Account service unreachable. Local follows are unchanged.':e.message;
  for(const k of ['cloudLinks','briefLinks'])if($(k))$(k).textContent='';
  if($('cloudEdit'))$('cloudEdit').hidden=true
 }finally{buttons.forEach(b=>b.disabled=false)}
}
function extraFacts(){
 const i=issuer||{},d=facts.directory.find(r=>match(r.company)),s=i.segments,q=i.quote;
 const deals=facts.ownership.filter(x=>match(x.seller)||match(x.buyer)).sort((a,b)=>String(b.date).localeCompare(String(a.date)));
 const ownership=deals.length?'<h3>Ownership evidence</h3><p>Follow the transaction to check current rights. Buyer financials cover the whole issuer.</p>'+table(['Date','Acquired company','Buyer','Evidence'],deals.map(x=>[esc(x.date),'<a href="'+esc(url(x.seller))+'">'+esc(x.seller)+'</a>','<a href="'+esc(url(x.buyer))+'">'+esc(x.buyer)+'</a>',link(x.source)])):'';
 return ownership+'<h3>Coverage and sources</h3><p>'+esc(d?.status||'No confirmed financial match')+' · '+esc(d?.reason||'Verify issuer identity before modeling')+' '+link(d?.sec_url,'Issuer')+'</p>'+
 (q?'<p>FMP · '+esc(i.ticker)+' · close $'+fmt(q[1])+' on '+esc(q[0])+' <button id="applyClose">Use close in model</button></p>':'<p>No recent provider close. Enter a dated price in section 04.</p>')+
 (s?'<h3>Product revenue · '+esc(s.date)+'</h3><p>FMP · USD millions. Reconciled within 0.5% of annual sales. Product groups are distinct from the scenario buckets.</p>'+bars(Object.entries(s.items))+table(['Product','USD m','Sales mix'],Object.entries(s.items).map(([k,v])=>[esc(k),fmt(v),pct(100*v/s.total)])):'')+
 (i.international?'<h3>International annual statements</h3><p>Reported currency, millions. Kept separate from USD scenarios.</p>'+table(['Date','Currency','Concept','Millions','Source'],i.international.map(([a,b,c,v,u])=>[esc(a),esc(b),esc(c),fmt(v),link(u)])):'')+
 '<section id="cloud"><h3>Account watchlist</h3><p>Follow across devices separately from this browser’s local list. Sign in or edit email choices on the <a href="../" target="_blank" rel="noopener">homepage ↗</a>.</p><div class="flex"><button data-cloud="refresh">Refresh account list</button><button data-cloud="toggle" hidden id="cloudEdit">Follow in account</button><button data-cloud="preview">Preview digest</button></div><p id="cloudNote" role="status"></p><div id="cloudLinks"></div><div id="briefLinks"></div></section>'
}
