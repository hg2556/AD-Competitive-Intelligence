// Render every program and view against the production snapshot without network calls.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const read=f=>fs.readFileSync('site/lab/'+f,'utf8')
const data=JSON.parse(read('model.json'))
const ctx=vm.createContext({document:{addEventListener(){},getElementById(){return {value:ctx.mechanism}}},location:{search:''},URLSearchParams,assert,data})
const source=read('app.js').split("fetch('model.json'")[0]
vm.runInContext(source+`
d=data
assert.equal(names.length,10)
assert.equal(views.length,10)
assert.equal(link("javascript:noop"),"Source unavailable")
assert(!E('<script>').includes('<'))
for(const x of d.rows){
 r=x;notes=d.reviews.filter(q=>q.id===r.id);others=d.rows.filter(y=>y.id!==r.id)
 assert(quality().length>0)
 globalThis.mechanism=x.paths[0]||''
 for(const f of views)assert(f().length>0)
 if(!x.paths.length)assert(!views[1]().includes('<svg'))
}
for(const k of Object.keys(d.events)){
 globalThis.mechanism=k
 assert(views[1]().includes('<svg'))
}
`,ctx,{timeout:30000})
console.log('Rendered 10 views for',data.rows.length,'programs')
