import {DatabaseSync} from 'node:sqlite';import fs from 'node:fs';import assert from 'node:assert/strict';
import worker from '../accounts/worker.js';
const db=new DatabaseSync(':memory:');db.exec(fs.readFileSync(new URL('../accounts/schema.sql',import.meta.url),'utf8'));
const e={TURNSTILE_SITE_KEY:'test',TURNSTILE_SECRET:'test',OTP_SECRET:'local',RESEND_KEY:'mock',WEEKLY_ENABLED:'yes',DB:{prepare(q){return {bind(...v){let s=db.prepare(q);return {first:()=>s.get(...v),run:()=>({meta:s.run(...v)}),all:()=>({results:s.all(...v)})}}}},batch:a=>a.map(t=>t.run())}};
const origin='https://neurodrugatlas.com',base='https://accounts.neurodrugatlas.com';
let mail=[],now=Date.parse('2026-12-21T14:00:00Z');
Date.now=()=>Date.parse("2026-12-19T13:00:00Z");
globalThis.fetch=async (url,opts)=>{
 if(url.includes('turnstile'))return Response.json({success:true,hostname:'neurodrugatlas.com'});
 if(url.includes('briefing'))return Response.json({updated:new Date(now).toISOString(),records:[...['Tau trial results','Tau trial results','Other news'].map((title,i)=>({date:'2026-12-18',title,source:'https://example.org/'+i,kind:'Company news'})),{date:'2025-12-17',title:'Tau historical',source:'https://example.org/old',kind:'Company news'}]});
 assert(url.includes('resend.com'));mail.push(JSON.parse(opts.body));return Response.json({ok:true});
};
async function call(p,user={},b={},status=200){
 const r=await worker.fetch(new Request(base+'/'+p,{method:'POST',headers:{origin,'Content-Type':'application/json',cookie:user.cookie||''},body:JSON.stringify({account:user.email,...b})}),e);
 const j=await r.json();assert.equal(r.status,status,JSON.stringify(j));if(r.headers.has('set-cookie'))user.cookie=r.headers.get('set-cookie').split(';')[0];return j;
}
async function account(email){
 const a={email};let {id}=await call('code',a,{email,challenge:'ok'}),code=mail.at(-1).text.match(/\d{8}/)[0];await call('verify',a,{id,code:'abcd'},400);await call('verify',a,{id,code});await call('verify',a,{id,code},400);return a
}
const a=await account('a@example.org'),b=await account('b@example.org');
let s={title:'tau',view:{query:'tau'},global:true};
let x=await call('save',a,s);assert.equal(x.searches.length,1);await call('save',a,s,400);assert.equal((await call('remove',b,{id:x.searches[0].id})).searches.length,0);assert.equal((await call('me',a)).searches.length,1);
await call('save',a,{...s,account:b.email},401);
await call('prefs',a,{topics:['Tau'],enabled:true,keywords:[]});await call('prefs',b,{topics:[],enabled:true,keywords:['notfound']});
await worker.scheduled({scheduledTime:now},e);assert.equal(mail.length,3);assert.equal(mail[2].to[0],a.email);assert.equal(mail[2].text.match(/Tau/g).length,1);
await worker.scheduled({scheduledTime:now+3600000},e);assert.equal(mail.length,3);
let off=mail[2].headers['List-Unsubscribe'].slice(1,-1);await worker.fetch(new Request(off),e);assert((await call('me',a)).prefs.enabled);
await worker.fetch(new Request(off,{method:'POST'}),e);assert.equal((await call('me',a)).prefs.enabled,false);
const state=await call('me',a);
state.space.watch.push({name:'Tau'});
await call('space',a,state);await call('space',a,state,409);
assert.equal((await call('restore',a,{rev:1})).space.watch.length,0);
assert.equal((await call('restore',a,{rev:2})).space.watch[0].name,'Tau');
e.ADMIN_EMAIL=a.email;e.ADMIN_SECRET='test'.repeat(12);
const secret=e.ADMIN_SECRET;
await call('admin',b,{secret},403);
await call('admin',a,{secret:'wrong'},403);
assert.equal((await call('admin',a,{secret})).stats.members,2);
await call('prefs',a,{enabled:false,critical:true,keywords:[],topics:[],ids:[x.searches[0].id]});
await call('admin',a,{secret,authorize:'https://example.org/0',date:'2026-12-18',label:'Tau trial results'});
await worker.scheduled({scheduledTime:now+7200000},e);
assert.equal(mail.length,3); // same source already in digest
await call('prefs',b,{enabled:true,freq:'daily',topics:['Tau'],keywords:[]});
db.exec("UPDATE members SET attempt=0 WHERE email='b@example.org'");
let prior=now;now=Date.parse('2026-12-19T14:00:00Z');
await worker.scheduled({scheduledTime:now},e);
assert.equal(mail.length,4);assert.equal(mail.at(-1).to[0],b.email);now=prior;
const id='evt_test',ts=Math.floor(Date.now()/1000),raw=JSON.stringify({type:'email.bounced',data:{from:'updates@mail.neurodrugatlas.com',to:[b.email]}});
e.WEBHOOK_SECRET='whsec_'+btoa('test-secret');
const sig=(await import('node:crypto')).createHmac('sha256','test-secret').update(id+'.'+ts+'.'+raw).digest('base64');
const event=s=>worker.fetch(new Request(base+'/events',{method:'POST',headers:{'svix-id':id,'svix-timestamp':ts,'svix-signature':'v1,'+s},body:raw}),e);
assert.equal((await event('YWJj')).status,401);assert.equal((await event(sig)).status,200);await event(sig);
assert.equal((await call('me',b)).prefs.enabled,false);assert.equal(db.prepare('select count(*) n from events').get().n,1);
// A distinct browser session for the same account must see the saved search and stored preferences.
const device2=await account(a.email);
assert.notEqual(device2.cookie,a.cookie);
assert.equal((await call('me',device2)).searches[0].id,x.searches[0].id);
assert.equal((await call('me',device2)).prefs.critical,true);
await call('logout',device2);await call('me',device2,{},401);
assert.equal((await call('me',a)).searches.length,1);
await call('delete',a);assert.equal(db.prepare('select count(*) n from searches').get().n,0);await call('logout',b);await call('me',b,{},401);console.log('Worker tests passed');
