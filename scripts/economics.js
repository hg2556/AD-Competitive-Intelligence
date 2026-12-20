'use strict';
// Currency in millions, shares in millions, rates entered as percentages.
function calculate(x){
 const finite=n=>Number.isFinite(n),all=(...a)=>a.every(finite);
 const ratio=(a,b)=>all(a,b)&&b>0?a/b:null;
 let warnings=[];
 for(const [k,v] of Object.entries(x)){
  if(typeof v==='number'&&(!finite(v)||v<0||v>1e12))warnings.push(k+' outside permitted range');
 }
 for(const k of ['eligible','adoption','share','incumbent','rights','margin','discount','fees','exposure','pos','rate','split']){
  if(x[k]>100)warnings.push(k+' exceeds 100%')
 }
 for(const k of ['delay','ramp','life'])if(finite(x[k])&&(!Number.isInteger(x[k])||x[k]>50||x[k]<(k==='delay'?0:1)))warnings.push(k+' needs whole years in range');
 if(x.discount===100||x.fees===100)warnings.push('Discount and fees must be below 100%');
 if(x.ramp>x.life&&all(x.ramp,x.life))warnings.push('Ramp exceeds commercial life');
 if(all(x.base,x.ad)&&x.ad>x.base)warnings.push('AD revenue exceeds annual revenue');
 if(all(x.shares,x.diluted)&&x.diluted<x.shares)warnings.push('Diluted shares below basic shares');
 if(warnings.length)return {warnings};
 const r={warnings,years:[]};
 if(all(x.liquid,x.burn)&&x.burn>0){
 r.run=x.liquid/x.burn;
 if(finite(x.months)){r.cushion=r.run-x.months;r.gap=Math.max(0,x.months*x.burn-x.liquid)}
 }
 if(all(x.price,x.shares))r.cap=x.price*x.shares;
 if(all(r.cap,x.debt,x.liquid))r.ev=r.cap+x.debt-x.liquid;
 if(all(x.raise,x.discount,x.fees,x.price,x.shares)&&x.price>0&&x.shares>0){
 r.issue=x.price*(1-x.discount/100);r.newShares=x.raise/r.issue;r.total=x.shares+r.newShares;r.dilution=100*r.newShares/r.total;
 r.proceeds=x.raise*(1-x.fees/100);
 if(finite(r.run))r.extended=r.run+r.proceeds/x.burn;
 }
 if(all(x.population,x.eligible,x.adoption,x.priceYear,x.exposure,x.share)){
 r.tam=x.population*x.priceYear/1e6;r.sam=r.tam*x.eligible/100;
 r.people=x.population*x.eligible/100*x.adoption/100;
 r.market=r.people*x.priceYear*x.exposure/1e8;r.patients=r.people*x.share/100;r.sales=r.market*x.share/100;
 if(all(x.oldMarket,x.incumbent,x.split)){
 r.old=x.oldMarket*x.incumbent/100;
 r.kept=Math.max(0,r.market*(x.incumbent-x.share*x.split/100)/100);
 r.other=r.market-r.sales-r.kept;
 if(r.other< -1e-6||x.incumbent+1e-9<x.share*x.split/100)warnings.push('Share losses exceed one incumbent pool. Adjust loss allocation.');
 r.delta=r.kept-r.old
 }
 if(all(x.rights,x.margin)){
 r.take=r.sales*x.rights/100*(x.contract==='profit'?x.margin/100:1);
 r.cashFlow=r.take*(x.contract==='profit'?1:x.margin/100);
 if(finite(x.pos))r.weighted=r.take*x.pos/100;
 if(x.contract!=='profit'&&all(x.base,x.ad,x.lost)){
 if(x.lost>x.ad)warnings.push('Displaced own sales exceed current AD revenue');
 r.future=x.base-x.lost+r.take;r.adFuture=ratio((x.ad-x.lost+r.take)*100,r.future);
 r.growth=ratio((r.take-x.lost)*100,x.base)
 }
 if(all(x.delay,x.life,x.ramp,x.rate,x.pos,x.cost)){
 r.pv=0;
 for(let y=1;y<=x.life;y++){
 const t=y+x.delay,m=Math.min(1,y/x.ramp),cf=r.cashFlow*m,discounted=cf/(1+x.rate/100)**t;
 r.pv+=discounted;r.years.push([t,x.share*m,r.sales*m,r.take*m,cf,discounted*x.pos/100])
 }
 r.npv=r.pv*x.pos/100-x.cost;
 if(all(x.otherEV,x.debt,x.liquid)){
 r.equity=x.otherEV+r.npv+x.liquid-x.debt;
 r.perShare=ratio(r.equity,x.diluted);
 if(finite(r.ev))r.implied=ratio(100*(r.ev-x.otherEV+x.cost),r.pv)
 }
 }
 }
 }
 if(warnings.length)return {warnings};
 return r
}
function returnSeries(rows){
 if(!Array.isArray(rows)||rows.length<2||rows.some((r,i)=>!Array.isArray(r)||r.length!==4||!/^\d{4}-\d\d-\d\d$/.test(r[0])||!Number.isFinite(Date.parse(r[0]))||new Date(r[0]).toISOString().slice(0,10)!==r[0]||i&&r[0]<=rows[i-1][0]||r.slice(1).some(v=>!(v>0&&Number.isFinite(v)))))throw Error('Use ascending unique trading dates and positive prices.');
 return [1,5,30].filter(i=>rows[i]).map(i=>{const [s,x,m]=rows[i].slice(1).map((v,j)=>100*(v/rows[0][j+1]-1));return [i,rows[i][0],s,x,m,s-x,s-m]})
}
if(typeof module!=='undefined')module.exports={calculate,returnSeries};
