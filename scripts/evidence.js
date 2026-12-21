'use strict';
const searchBox=document.querySelector('#evQuery'),choice=document.querySelector('#evStatus'),expand=document.querySelector('#evExpand');
if(searchBox){
 const nodes=[...document.querySelectorAll('.evTree .evBranch, [data-status]')],trees=[...document.querySelectorAll('.evTree')];
 function filter(){
  const phrase=searchBox.value.trim().toLocaleLowerCase();
  let n=0;
  for(const node of nodes){
   const words=node.textContent+' '+(node.closest('.evTree')?.querySelector('summary')?.textContent||'');
   node.hidden=!words.toLocaleLowerCase().includes(phrase)||!!(choice?.value&&node.dataset.status!==choice.value);
   if(!node.hidden)n++
  }
  for(const tree of trees){tree.hidden=!tree.querySelector('.evBranch:not([hidden])');if(phrase)tree.open=true}
  document.querySelector('#evTotal').textContent=n+' matches'
 }
 searchBox.oninput=filter;if(choice)choice.onchange=filter;
 if(expand)expand.onclick=()=>{const state=!trees.some(x=>x.open);trees.forEach(x=>x.open=state);expand.textContent=state?'Collapse all':'Expand all'};
 filter()
}
