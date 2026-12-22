(()=>{
 const id=location.pathname.match(/\/drugs\/(AD-\d+)/)?.[1]
 function add(){
 const root=document.getElementById('ndaDiscover')?.shadowRoot
 const anchor=id?document.querySelector('main h1,h1'):root?.querySelector('#rail')
 if(!anchor||anchor.parentNode.querySelector('[data-research-link]'))return
 const a=document.createElement('a')
 a.dataset.researchLink='1'
 a.href='/lab/'+(id?'?id='+id:'')
 a.textContent=id?'Investigate evidence & compare trials →':'Research lab   ·   Explore failures, trial designs and commercial scenarios →'
 a.style.cssText='display:block;padding:14px 18px;margin:14px 0;background:#103e46;color:#fff;border-radius:10px;font:600 15px/1.5 system-ui'
 const daily=a.cloneNode(false);delete daily.dataset.researchLink
 daily.href='/lab/today.html'+(id?'?id='+id:'')
 daily.textContent=id?'Evidence and interpretation history →':'What changed overnight?   ·   FITE · CURATED_TOTAL curated · COMPUTED_TOTAL computational →'
 daily.style.background='#14685e'
 anchor.after(daily,a)
 }
 add()
 new MutationObserver(add).observe(document.body,{childList:true,subtree:true})
 let n=0,t=setInterval(()=>{add();if(++n>40)clearInterval(t)},500)
})()
