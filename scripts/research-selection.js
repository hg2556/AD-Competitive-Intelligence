// Shared staging tray for drug identifiers only. Saved comparisons remain in the existing workspace.
;(()=>{
 const key='nda.compare.selection.v1',valid=id=>typeof id==='string'&&/^AD-\d{4,}$/.test(id);
 const normalize=ids=>[...new Set(Array.isArray(ids)?ids.filter(valid):[])].slice(0,4);
 let memory=[];
 function read(){try{const raw=localStorage.getItem(key);return raw===null?memory.slice():normalize(JSON.parse(raw))}catch{return memory.slice()}}
 function write(ids){memory=normalize(ids);try{localStorage.setItem(key,JSON.stringify(memory))}catch{}window.dispatchEvent(new Event('nda-selection'));return memory.slice()}
 function toggle(id,on){if(!valid(id))return false;const ids=read();const next=on??!ids.includes(id);if(next&&!ids.includes(id)&&ids.length>=4)return false;write(next?[...ids,id]:ids.filter(x=>x!==id));return true}
 window.AtlasSelection={read,write,toggle,normalize};
 window.addEventListener('storage',e=>{if(e.key===key)window.dispatchEvent(new Event('nda-selection'))});
 function mount(){
  const header=document.getElementById('ndaBar');if(!header)return; // root edition renders its own tray
  const tray=document.createElement('div');tray.className='ndaSelectionTray';header.append(tray);
  const profile=location.pathname.match(/^\/drugs\/(AD-\d{4,})(?:\/|$)/)?.[1];
  const refresh=()=>{
   tray.replaceChildren();const ids=read();tray.hidden=!profile&&!ids.length;if(tray.hidden)return;
   if(profile){const b=document.createElement('button');b.type='button';b.textContent=ids.includes(profile)?'Remove this drug':'Select this drug';b.onclick=()=>{if(!toggle(profile))alert('Choose up to four drugs. Remove one first.')};tray.append(b)}
   const a=document.createElement('a');a.href='/#atlas/compare?ids='+encodeURIComponent(ids.join(','));a.textContent='Compare selected ('+ids.length+'/4)';tray.append(a);
   if(ids.length){const b=document.createElement('button');b.type='button';b.textContent='Clear selection';b.onclick=()=>write([]);tray.append(b)}
  };
  refresh();window.addEventListener('nda-selection',refresh);
  // Add individual selection buttons beside drug links on research/company/mechanism pages.
  if(!/^\/(?:equity|companies|therapies|evolution|failures|landscape|evidence|readouts)\//.test(location.pathname))return;
  const syncLinks=()=>{
   const ids=read();
   document.querySelectorAll('a[href*="drugs/"]').forEach(a=>{
    let id;try{id=new URL(a.href,location.href).pathname.match(/^\/drugs\/(AD-\d{4,})(?:\/|$)/)?.[1]}catch{return}
    if(!id||new URL(a.href,location.href).origin!==location.origin)return;
    let b=a.nextElementSibling;
    if(b?.dataset.atlasSelection!==id){b=document.createElement('button');b.type='button';b.dataset.atlasSelection=id;b.className='ndaInlinePick';b.onclick=()=>{if(!toggle(id))alert('Choose up to four drugs. Remove one first.')};a.after(b)}
    const label=ids.includes(id)?'Selected':'Select';
    if(b.textContent!==label)b.textContent=label;b.setAttribute('aria-pressed',String(ids.includes(id)));
   })
  };
  syncLinks();window.addEventListener('nda-selection',syncLinks);
  let queued=false;const observer=new MutationObserver(changes=>{if(queued||!changes.some(c=>[...c.addedNodes].some(n=>n.nodeType===1&&!n.matches?.('.ndaInlinePick')&&(n.matches?.('a[href*="drugs/"]')||n.querySelector?.('a[href*="drugs/"]')))))return;queued=true;setTimeout(()=>{queued=false;syncLinks()},50)});observer.observe(document.body,{childList:true,subtree:true});
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
