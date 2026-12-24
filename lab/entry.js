(()=>{
 const id=location.pathname.match(/\/drugs\/(AD-\d+)/)?.[1]
 function add(){
 const root=document.getElementById('ndaDiscover')?.shadowRoot
 const anchor=id?document.querySelector('main .evBox'):root?.querySelector('#rail')
 if(!anchor||anchor.parentNode.querySelector('[data-research-link]'))return
 const a=document.createElement('a')
 a.dataset.researchLink='1'
 a.href='/lab/'+(id?'?id='+id:'')
 a.textContent=id?'Investigate evidence & compare trials →':'Research lab: failures, designs and scenarios →'
 a.style.cssText='display:inline-block;padding:10px 22px 10px 0;color:#06685c;font:600 15px/1.5 system-ui;text-decoration:underline;text-underline-offset:3px'
 const daily=a.cloneNode(false);delete daily.dataset.researchLink
 daily.href='/lab/today.html'+(id?'?id='+id:'')
 daily.textContent=id?'Evidence and interpretation history →':'What changed overnight: CURATED_TOTAL curated, COMPUTED_TOTAL computational →'
 anchor.after(daily,a)
 }
 add()
 new MutationObserver(add).observe(document.body,{childList:true,subtree:true})
 let n=0,t=setInterval(()=>{add();if(++n>40)clearInterval(t)},500)
})()
