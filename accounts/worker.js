// Deploy at accounts.neurodrugatlas.com. Keep all secrets in Worker settings.
const WEB='https://neurodrugatlas.com',API='https://accounts.neurodrugatlas.com',DAY=86400000;
const topics=['Trials & results','Safety & setbacks','Regulatory','Deals & licensing','Financial reports','Company news','Amyloid','Tau','Neuroinflammation','Preclinical','Publications','FITE updates'];
const rules=[/trial|phase [123i]|endpoint|randomi[sz]|readout/i,/discontinu|safety|adverse|fail|terminat|suspend|missed|not met|halt/i,/\b(fda|ema|mhra|nda|bla)\b|approv|regulatory/i,/acqui|merger|licens|collaborat|partner/i,/financial|earning|quarter|fiscal|\b(10-k|10-q|8-k|20-f)\b|financing/i,/./,/amyloid|aβ|abeta|lecanemab|donanemab/i,/\btau\b|mapt/i,/neuroinflamm|microglia|trem2/i,/preclinical|pre-clinical|in vivo|animal model/i];
const rnd=()=>crypto.randomUUID().replaceAll('-','');
const hash=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),b=>b.toString(16).padStart(2,'0')).join('');
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const sql=(e,q,...v)=>e.DB.prepare(q).bind(...v);
const json=(obj,status=200,cookie)=>Response.json(obj,{status,headers:{'Access-Control-Allow-Origin':WEB,'Access-Control-Allow-Credentials':'true','Access-Control-Allow-Headers':'content-type','Access-Control-Allow-Methods':'POST, OPTIONS','Cache-Control':'no-store',...(cookie?{'Set-Cookie':'__Host-nda='+cookie+'; Path=/; Max-Age='+(cookie?604800:0)+'; Secure; HttpOnly; SameSite=Strict'}:cookie===''?{'Set-Cookie':'__Host-nda=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict'}:{})}});
const fail=(error,status=400)=>json({error},status);
async function send(e,to,subject,text,key,optional={}){
 const r=await fetch('https://api.resend.com/emails',{method:'POST',headers:{Authorization:'Bearer '+e.RESEND_KEY,'Content-Type':'application/json','Idempotency-Key':key},body:JSON.stringify({from:'NeuroDrug Atlas <updates@mail.neurodrugatlas.com>',reply_to:'contact@neurodrugatlas.com',to:[to],subject,text,...optional})});
 if(!r.ok)throw Error('Email provider '+r.status);
}
async function limit(e,key,max,now){
 const k=await hash(key+'|'+Math.floor(now/3600000));
 return (await sql(e,'INSERT INTO limits VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET n=n+1 RETURNING n',k,now+7200000).first()).n<=max;
}
async function route(req,e){
 const u=new URL(req.url),p=u.pathname,now=Date.now();
 if(u.origin!==API)return new Response('Use the custom domain',{status:404});
 if(p==='/events'&&req.method==='POST')return webhook(req,e,now);
 if(p==='/unsubscribe'){
  const token=u.searchParams.get('t');
  if(!/^[a-f0-9]{32}$/.test(token||''))return new Response('Invalid link',{status:400});
  if(req.method==='POST'){
   await e.DB.batch([sql(e,"INSERT INTO consent_log SELECT email,?,'unsubscribe' FROM members WHERE unsub=?",now,token),sql(e,"UPDATE members SET prefs=json_set(prefs,'$.enabled',json('false'),'$.critical',json('false')),unsub=NULL WHERE unsub=?",token)]);
   return new Response('This subscription link is inactive. You can manage current preferences in your Atlas account.',{headers:{'Cache-Control':'no-store'}});
  }
  return new Response('<meta name="viewport" content="width=device-width"><title>NeuroDrug Atlas</title><h1>NeuroDrug Atlas</h1><form method="post"><button>Unsubscribe from all updates</button></form>',{headers:{'Content-Type':'text/html;charset=utf-8','Cache-Control':'no-store','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; form-action 'self'; frame-ancestors 'none'"}});
 }
 if(req.headers.get('Origin')!==WEB)return new Response('Invalid origin',{status:403});
 if(req.method==='OPTIONS')return json({});
 if(req.method!=='POST'||req.headers.get('Content-Type')!=='application/json'||Number(req.headers.get('Content-Length'))>100000)return fail('Invalid request');
 const raw=await req.text();if(raw.length>100000)return fail('Request too large');
 const b=JSON.parse(raw),ip=req.headers.get('CF-Connecting-IP')||'unknown';
 if(p==='/config')return json({key:e.TURNSTILE_SITE_KEY});
 if(!e.OTP_SECRET||!e.RESEND_KEY||!e.TURNSTILE_SECRET)return fail('Configuration incomplete',503);
 if(p==='/code'){
  const email=String(b.email).trim().toLowerCase();
  if(email.length>254||!/^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/.test(email)||!b.challenge)return fail('Enter your email and complete the check.');
  const check=await (await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify',{method:'POST',body:new URLSearchParams({secret:e.TURNSTILE_SECRET,response:b.challenge,remoteip:ip})})).json();
  if(!check.success||check.hostname!=='neurodrugatlas.com')return fail('Please reopen sign-in and repeat the check.');
  if(!await limit(e,'ip:'+ip,15,now)||!await limit(e,'address:'+email,4,now))return fail('Too many requests. Try again next hour.',429);
  if(await sql(e,'SELECT addr FROM suppressed WHERE addr=?',await hash(email)).first())return json({id:rnd()});
  const id=rnd(),code=String(crypto.getRandomValues(new Uint32Array(1))[0]%100000000).padStart(8,'0');
  await sql(e,'INSERT INTO challenges(id,email,hash,expires) VALUES(?,?,?,?)',id,email,await hash(id+code+e.OTP_SECRET),now+600000).run();
  await send(e,email,'Your NeuroDrug Atlas sign-in code','Enter '+code+' in the tab where you requested this code. It expires in 10 minutes. Never share it. If you did not request it, ignore this message.',id);
  return json({id});
 }
 let email,token;
 if(p==='/verify'){
  if(!/^\d{8}$/.test(b.code)||!b.id)return fail('Enter the eight digits.');
  const row=await sql(e,'UPDATE challenges SET tries=tries+1 WHERE id=? AND expires>? AND tries<5 RETURNING email,hash',b.id,now).first();
  if(!row||row.hash!==await hash(b.id+b.code+e.OTP_SECRET)||!(await sql(e,'DELETE FROM challenges WHERE id=? RETURNING email',b.id).first()))return fail('Code invalid or expired. Request another if needed.');
  email=row.email;token=rnd()+rnd();
  await e.DB.batch([sql(e,'INSERT OR IGNORE INTO members(email) VALUES(?)',email),sql(e,'INSERT INTO sessions VALUES(?,?,?)',await hash(token),email,now+7*DAY)]);
 }else{
  const t=req.headers.get('Cookie')?.match(/(?:^|; *)__Host-nda=([a-f0-9]{64})(?:;|$)/)?.[1];
  const sid=t&&await hash(t);
  email=sid&&(await sql(e,'SELECT email FROM sessions WHERE hash=? AND expires>?',sid,now).first())?.email;
  if(!email||(p!=='/me'&&email!==b.account))return fail('Sign in again.',401);
  if(p==='/allout'){
   await e.DB.batch(['sessions','challenges'].map(t=>sql(e,'DELETE FROM '+t+' WHERE email=?',email)));
   return json({},200,'')
  }
  if(p==='/admin'){
   if(!e.ADMIN_EMAIL||email!==e.ADMIN_EMAIL.toLowerCase()||!e.ADMIN_SECRET||e.ADMIN_SECRET.length<32||!await limit(e,'owner:'+ip,30,now)||typeof b.secret!=='string'||await hash(b.secret)!==await hash(e.ADMIN_SECRET))return fail('Owner verification required.',403);
   if(b.revoke){
    const who=String(b.revoke).trim().toLowerCase();
    await e.DB.batch([sql(e,'DELETE FROM sessions WHERE email=?',who),sql(e,'DELETE FROM challenges WHERE email=?',who),sql(e,"INSERT INTO audit VALUES(?,'Sessions revoked')",now)])
   }
   const feed=await snapshot();
   const choices=feed.records.filter(x=>eligible(x,now)).slice(0,60);
   if(b.authorize){
    const x=choices.find(v=>v.source===b.authorize&&v.title===b.label&&v.date===b.date);
    if(!x)return fail('The source changed. Refresh and review.');
    await e.DB.batch([sql(e,'INSERT OR IGNORE INTO alerts VALUES(?,?,?)',await hash(x.source),now,JSON.stringify(x)),sql(e,"INSERT INTO audit VALUES(?,'Critical release authorized')",now)])
   }
   const stats=await sql(e,`SELECT count(*) members,count(unsub) subscribed,
    (SELECT count(*) FROM joined WHERE at>?) new30,
    (SELECT count(DISTINCT email) FROM sessions WHERE expires>?) liveSessions,
    (SELECT count(*) FROM searches) saved,
    (SELECT count(*) FROM suppressed) suppressed,
    (SELECT count(*) FROM alerts) criticalReleases FROM members`,now-30*DAY,now).first();
   const aggregate=async q=>(await sql(e,q).all()).results;
   return json({stats,choices,stamp:feed.updated,sending:e.WEEKLY_ENABLED==='yes',mail:await aggregate('SELECT kind,count(*) n FROM events GROUP BY kind'),outbox:await aggregate('SELECT state,count(*) n FROM delivery GROUP BY state'),actions:await aggregate('SELECT * FROM audit ORDER BY at DESC LIMIT 10'),popular:await aggregate("SELECT json_extract(j.value,'$.name') label,count(distinct email) n FROM spaces,json_each(body,'$.watch') j GROUP BY label HAVING n>=5 ORDER BY n DESC LIMIT 10")});
  }
  if(p==='/space'){
   const a=b.space;
   if(!a||!Number.isInteger(b.rev)||!['watch','books','history','notes','comparisons'].every(k=>Array.isArray(a[k])&&a[k].length<=100&&a[k].every(x=>x&&typeof x==='object'&&!Array.isArray(x)))||a.history.length>20||JSON.stringify(a).length>80000)return fail('Check your workspace limits. Export before trimming.');
   const result=await sql(e,`UPDATE spaces SET previous=body,body=?,rev=rev+1,updated=? WHERE email=? AND rev=?`,JSON.stringify(a),now,email,b.rev).run();
   if(!result.meta.changes)return fail('Workspace changed in another tab. Reopen your account.',409);
   return json({rev:b.rev+1});
  }
  if(p==='/restore'){
   const r=await sql(e,'UPDATE spaces SET body=previous,previous=body,rev=rev+1,updated=? WHERE email=? AND previous IS NOT NULL AND rev=?',now,email,b.rev).run();
   if(!r.meta.changes)return fail('No previous version available or revision changed.',409);
  }else if(p==='/history'){
   return json({consent:(await sql(e,'SELECT at,action FROM consent_log WHERE email=? ORDER BY at DESC',email).all()).results});
  }else if(p==='/preview'){
   const d=await snapshot(),{prefs}=await preferences(e,email);
   return json({items:choose(d.records.filter(x=>x.date>=iso(now-7*DAY)&&x.date<=iso(now)),prefs),stamp:d.updated});
  }
  if(p==='/logout'){await sql(e,'DELETE FROM sessions WHERE hash=?',sid).run();return json({},200,'')}
  if(p==='/delete'){
   await e.DB.batch(['members','sessions','challenges','searches','spaces','joined','consent_log','delivery'].map(table=>sql(e,'DELETE FROM '+table+' WHERE email=?',email)));
   return json({},200,'');
  }
  if(p==='/restore'){}else if(p==='/save'){
   const v=JSON.stringify({global:b.global===true,view:b.view});
   if(typeof b.title!=='string'||!b.title.trim()||b.title.length>120||!b.view||typeof b.view!=='object'||v.length>10000)return fail('Shorten the name or filters.');
   const r=await sql(e,'INSERT OR IGNORE INTO searches SELECT ?,?,?,?,? WHERE (SELECT count(*) FROM searches WHERE email=?)<100',email,rnd(),b.title.trim(),v,now,email).run();
   if(!r.meta.changes)return fail('Already saved or at the 100-search limit.');
  }else if(p==='/remove')await sql(e,'DELETE FROM searches WHERE email=? AND id=?',email,b.id).run();
  else if(p==='/prefs'){
   if(!Array.isArray(b.topics)||!b.topics.every(t=>topics.includes(t))||!Array.isArray(b.keywords)||b.keywords.length>20||!b.keywords.every(x=>typeof x==='string'&&x.trim().length>=2&&x.length<=80))return fail('Use up to 20 keywords of 2–80 characters.');
   const on=b.enabled===true;
   const freq=b.freq==='daily'?'daily':'weekly',critical=b.critical===true,ids=Array.isArray(b.ids)?b.ids.filter(i=>typeof i==='string').slice(0,30):[];
   if((on||critical)&&await sql(e,'SELECT addr FROM suppressed WHERE addr=?',await hash(email)).first())return fail('Address suppressed. Contact support.');

   if((on||critical)&&!(b.topics.length+b.keywords.length+ids.length))return fail('Select at least one interest.');
   const opt={enabled:on,keywords:b.keywords,topics:b.topics,critical,freq,ids};
   await e.DB.batch([sql(e,'UPDATE members SET prefs=?, consent=?,unsub=CASE WHEN ? THEN coalesce(unsub,?) ELSE NULL END WHERE email=?',JSON.stringify(opt),now,+(on||critical),rnd(),email),sql(e,'INSERT INTO consent_log VALUES(?,?,?)',email,now,JSON.stringify({enabled:on,critical,freq,policy:1})),sql(e,"DELETE FROM delivery WHERE email=? AND state IN ('pending','retry')",email)]);
  }else if(p!=='/me')return fail('Unknown request');
 }
 if(token||p==='/me')await e.DB.batch([sql(e,'INSERT OR IGNORE INTO joined VALUES(?,?)',email,now),sql(e,'INSERT OR IGNORE INTO spaces VALUES(?,0,?,NULL,?)',email,'{"watch":[],"books":[],"history":[],"comparisons":[],"notes":[]}',now)]);
 const space=await sql(e,'SELECT rev,body FROM spaces WHERE email=?',email).first();
 const m=await sql(e,'SELECT prefs FROM members WHERE email=?',email).first();
 if(!m)return fail('Sign in again.',401);
 const searches=(await sql(e,'SELECT id,title,payload FROM searches WHERE email=? ORDER BY created DESC',email).all()).results.map(x=>({id:x.id,title:x.title,...JSON.parse(x.payload)}));
 return json({email,searches,rev:space?.rev||0,space:JSON.parse(space?.body||'{}'),owner:email===e.ADMIN_EMAIL?.toLowerCase(),prefs:JSON.parse(m.prefs)},200,token);
}
function choose(feed,prefs){
 const seen=new Set(),url=new Set(),results=[];
 for(const x of feed){
  const hay=[x.title,x.extra].join(' ').toLowerCase();
  const keyword=prefs.keywords.some(k=>hay.includes(k.toLowerCase()));
  const labels=topics.filter((t,i)=>i===10?x.kind==='Publication':i===11?x.kind==='FITE review':i===5?x.kind==='Company news':i===0&&x.kind==='Registry update'||i===3&&x.kind==='Deal'||i===4&&x.kind==='Filing'||rules[i].test(hay));
  if(!keyword&&!prefs.filters?.some(f=>{try{return matches(x,f)}catch{return false}})&&!labels.some(t=>prefs.topics.includes(t)))continue;
  const key=x.title.toLowerCase().split(' - ')[0].replace(/[^\p{L}\p{N}]+/gu,'');
  if(seen.has(key)||url.has(x.source))continue;
  seen.add(key);url.add(x.source);
  results.push({...x,score:(keyword?8:0)+(labels.includes(topics[1])?4:0)+(labels.includes(topics[2])||labels.includes(topics[3])?3:0)+(/phase 3|primary endpoint|results|readout|approval/i.test(hay)?2:0)});
 }
 return results.sort((a,b)=>b.score-a.score||b.date.localeCompare(a.date)).slice(0,8).sort((a,b)=>b.date.localeCompare(a.date)||b.score-a.score);
}
const iso=n=>new Date(n).toISOString().slice(0,10);
function eligible(x,now){
 return x.date>=iso(now-7*DAY)&&x.date<=iso(now)&&['Registry update','Filing','Company news','Deal'].includes(x.kind)&&/^https:\/\//.test(x.source)
}
async function snapshot(){
 const r=await fetch(WEB+'/data/briefing.json',{cache:'no-store'});
 if(!r.ok)throw Error('Feed offline');
 const d=await r.json();if(!d.records?.length)throw Error('Feed empty');return d
}
async function preferences(e,email){
 const m=await sql(e,'SELECT prefs FROM members WHERE email=?',email).first();
 const prefs=JSON.parse(m.prefs);
 const saved=(await sql(e,'SELECT id,payload FROM searches WHERE email=?',email).all()).results;
 prefs.filters=saved.filter(x=>prefs.ids?.includes(x.id)).map(x=>JSON.parse(x.payload));
 return {prefs}
}
function matches(x,search){
 const v=search.view||{}; if(!(v.query||v.q||v.trialSearch||v.trialPhase||v.trialStatus||v.family||v.status||v.listing||v.stage||Object.keys(v.adv||{}).length||['Trial monitor','FITE','Business development & licensing'].includes(v.tab)))return false; const c=v.controls||{}, hay=[x.title,x.kind,x.extra,x.phase,x.stage,x.status,...(x.families||[]),...(x.stages||[])].join(' ').toLowerCase();
 if(v.kind&&!(x.types||[]).includes(v.kind))return false;
 const norm=s=>String(s||'').replace(/[\s_/-]+/g,'').toLowerCase();
 const eq=(v,values)=>!v||values.some(y=>norm(y)===norm(v));
 const any=(a,vals)=>!a?.length||Array.isArray(a)&&a.some(k=>eq(k,vals));
 const phases=[x.phase,x.stage,...(x.stages||[])],fam=x.families||[],state=[x.status,...(x.states||[])];
 if(!eq(v.stage,phases)||!eq(v.status,state)||!eq(v.family,fam)||!eq(v.trialSearch? v.trialPhase:'',phases)||!eq(v.trialStatus,state)||!eq(v.trialPhase,phases)||!eq(v.listing,x.listings||[]))return false;
 if(!any(v.adv?.stages,phases)||!any(v.adv?.statuses,state)||!any(v.adv?.families,fam)||!any(v.adv?.listings,x.listings||[]))return false;
 if(v.tab==='Trial monitor'&&x.kind!=='Registry update'||v.tab==='FITE'&&x.kind!=='FITE review'||v.tab==='Business development & licensing'&&x.kind!=='Deal')return false;
 if(!eq(c.fitePath,fam)||!eq(c.fiteGrade,[x.grade])||!eq(c.fiteStage,phases)||!eq(c.dealStage,phases)||!eq(c.dealType,[x.dealType])||!eq(c.dealScope,[x.scope]))return false;
 return [v.query,v.q,v.trialSearch,c.fiteSearch,c.dealSearch,c.crSearch].filter(Boolean).every(q=>String(q).toLowerCase().split(/\s+/).every(t=>hay.includes(t)))
}
async function webhook(req,e,now){
 const id=req.headers.get('svix-id'),ts=req.headers.get('svix-timestamp'),sig=req.headers.get('svix-signature')||'';
 if(!e.WEBHOOK_SECRET||!id||!/^\d+$/.test(ts)||Math.abs(now-Number(ts)*1000)>300000)return fail('Unauthorized',401);
 const raw=await req.text(),bytes=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
 const key=await crypto.subtle.importKey('raw',bytes(e.WEBHOOK_SECRET.replace(/^whsec_/,'')),{name:'HMAC',hash:'SHA-256'},false,['verify']);
 let ok=false;
 for(const s of sig.split(' '))if(s.startsWith('v1,')&&await crypto.subtle.verify('HMAC',key,bytes(s.slice(3)),new TextEncoder().encode(id+'.'+ts+'.'+raw)))ok=true;
 if(!ok)return fail('Unauthorized',401);
 const x=JSON.parse(raw);
 if(!['email.bounced','email.complained','email.delivered','email.failed','email.suppressed'].includes(x.type))return json({});
 if(!String(x.data.from||'').includes('updates@mail.neurodrugatlas.com'))return json({});
 const ops=[sql(e,'INSERT OR IGNORE INTO events VALUES(?,?,?)',id,now,x.type)];
 if(['email.bounced','email.complained','email.suppressed'].includes(x.type))for(const dest of [].concat(x.data.to||[])){
  const email=dest.trim().toLowerCase();
  ops.push(sql(e,'INSERT OR IGNORE INTO suppressed VALUES(?,?)',await hash(email),now),sql(e,"UPDATE members SET unsub=NULL,prefs=json_set(prefs,'$.enabled',json('false'),'$.critical',json('false')) WHERE email=?",email),sql(e,'DELETE FROM delivery WHERE email=? AND state IN (\'pending\',\'retry\')',email))
 }
 await e.DB.batch(ops);return json({ok:true})
}
async function weekly(e,now=Date.now()){
 await e.DB.batch([...['sessions','challenges','limits'].map(t=>sql(e,'DELETE FROM '+t+' WHERE expires<?',now)),sql(e,'DELETE FROM events WHERE at<?',now-30*DAY),sql(e,'DELETE FROM delivery WHERE attempt<?',now-10*DAY),sql(e,'DELETE FROM alerts WHERE at<?',now-14*DAY),sql(e,'UPDATE spaces SET previous=NULL WHERE updated<? AND previous IS NOT NULL',now-7*DAY)]);
 if(e.WEEKLY_ENABLED!=='yes')return;
 const monday=new Date(now);monday.setUTCHours(0,0,0,0);monday.setUTCDate(monday.getUTCDate()-(monday.getUTCDay()+6)%7);
 const next=iso(monday),today=iso(now);
 const jobs=(await sql(e,`SELECT email,unsub FROM members WHERE unsub IS NOT NULL AND attempt<? ORDER BY attempt LIMIT 3`,now-600000).all()).results;
 if(!jobs.length)return;
 const d=await snapshot();
 const critical=(await sql(e,'SELECT id,at,item FROM alerts WHERE at>? ORDER BY at DESC LIMIT 20',now-2*DAY).all()).results;
 let failures=0;
 for(const job of jobs){
  const {email,unsub}=job;
  const claim=await sql(e,'UPDATE members SET attempt=? WHERE email=? AND unsub=? AND attempt<? RETURNING consent',now,email,unsub,now-600000).first();
  if(!claim)continue;
  const {prefs}=await preferences(e,email);
  const daily=prefs.freq==='daily',end=daily?today:next,start=iso(Date.parse(end)-(daily?1:7)*DAY);
  const work=[];
  if(prefs.critical)for(const c of critical)if(c.at>=claim.consent)work.push(['alert-'+c.id,'Reviewed alert', [JSON.parse(c.item)]]);
  if(prefs.enabled&&d.updated.slice(0,10)>=end){
   const rows=d.records.filter(x=>x.date>=start&&x.date<end);
   if(rows.length)work.push([(daily?'day':'week')+end,start+' to '+iso(Date.parse(end)-DAY),rows]);
  }
  const prior=(await sql(e,'SELECT cycle,state,tries,bundle FROM delivery WHERE email=?',email).all()).results;
  const already=new Set(prior.filter(x=>x.state==='sent').flatMap(x=>JSON.parse(x.bundle)));
  for(const [cycle,title,feed] of work){
   const past=prior.find(x=>x.cycle===cycle);
   if(past&&(!['retry','pending'].includes(past.state)||past.tries>=4))continue;
   const items=past?JSON.parse(past.bundle):choose(feed.filter(x=>!already.has(x.source)),prefs);
   if(!items.length)continue;
   const off=API+'/unsubscribe?t='+unsub;
   const subject='NeuroDrug Atlas · '+title+' · '+items[0].kind;
   const note='Verify the linked evidence. Registry updates can be administrative. A company mention may be incidental.';
   const text=[subject,note,...items.map(x=>x.date+' · '+x.kind+' | '+x.title+'\n'+x.source),'Manage at '+WEB+' · Unsubscribe '+off].join('\n\n');
   const html='<div style="max-width:620px;font:16px/1.5 Arial;color:#102a43"><h2>'+esc(subject)+'</h2><p>'+note+'</p>'+items.map(x=>'<p>'+esc(x.date)+' · '+esc(x.kind)+'<br><a style="color:#006e70" href="'+esc(x.source)+'">'+esc(x.title)+'</a></p>').join('')+'<hr><a href="'+WEB+'">Manage interests</a> · <a href="'+off+'">Unsubscribe</a></div>';
   await sql(e,"INSERT INTO delivery VALUES(?,?,?,1,'pending',?) ON CONFLICT(email,cycle) DO UPDATE SET tries=tries+1,state='pending',attempt=excluded.attempt",email,cycle,now,JSON.stringify(items)).run();
   if(!(await sql(e,'SELECT 1 FROM members WHERE email=? AND unsub=? AND consent=?',email,unsub,claim.consent).first()))break;
   try{
    await send(e,email,subject,text,'atlas-'+await hash(email+cycle+unsub),{html,headers:{'List-Unsubscribe':'<'+off+'>','List-Unsubscribe-Post':'List-Unsubscribe=One-Click'}});
    await sql(e,"UPDATE delivery SET state='sent',bundle=? WHERE email=? AND cycle=?",JSON.stringify(items.map(i=>i.source)),email,cycle).run()
   }catch{failures++;await sql(e,"UPDATE delivery SET state=CASE WHEN tries>=4 THEN 'failed' ELSE 'retry' END WHERE email=? AND cycle=?",email,cycle).run()}
   await new Promise(res=>setTimeout(res,650));break;
  }
 }
 if(failures)throw Error('Check delivery failures: '+failures)
}
export default {async fetch(req,e){try{return await route(req,e)}catch{return fail('Service unavailable. Please try later.',503)}},async scheduled(event,e){await weekly(e,event.scheduledTime)}};
