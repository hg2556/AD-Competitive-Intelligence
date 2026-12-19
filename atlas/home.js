function atlasHome(h,d){
 const root=h.parentNode, hero=root.querySelector('.dh-hero');
 if(!hero||root.querySelector('.nda'))return;
 const extra=document.createElement('details');
 extra.className='ndaMore';extra.innerHTML='<summary>More dashboards and data coverage</summary>';
 for(const el of [...root.children])if(el!==h&&el!==hero)extra.append(el);
 root.append(extra);
 hero.querySelector('p').textContent='Snapshot '+d.updated.slice(0,10)+' UTC  ·  Includes historical programs and records awaiting review';
 const board=document.createElement('div');board.className='nda';h.after(board);
 const button=(name,text)=>'<button data-nda="'+esc(name)+'">'+esc(text)+' →</button>';
 const group=(a,k)=>{let m=new Map();for(let x of a){let v=x[k]||'Unknown';m.set(v,(m.get(v)||0)+1)}return [...m].sort((a,b)=>b[1]-a[1])};
 const bars=(key)=>{let rows=group(d.science,key);if(key==='stage')rows.sort((a,b)=>stageRank(a[0])-stageRank(b[0]));
 return rows.map(([v,n])=>'<div class="ndaRow"><span>'+esc(v)+'</span><i><b style="width:'+100*n/Math.max(...rows.map(r=>r[1]))+'%"></b></i><strong>'+n+'</strong></div>').join('')};
 const seen=new Set(),latest=d.news.filter(x=>x.title&&/^\d{4}-\d\d-\d\d/.test(x.date)&&x.date.slice(0,10)<=d.updated.slice(0,10)).sort((a,b)=>b.date.localeCompare(a.date)).filter(x=>{let k=x.title.split(' - ')[0].toLowerCase().replace(/\W/g,'');if(!k||seen.has(k))return false;seen.add(k);return true}).slice(0,3);
 const links=rows=>rows.map(x=>'<div class="ndaItem"><small>'+esc(x.date)+'　'+esc(x.kind||'Headline')+'</small>'+(/^https:\/\//i.test(x.source)?'<a rel="noopener noreferrer" target="_blank" href="'+esc(x.source)+'">'+esc(x.title||x.name)+' ↗</a>':esc(x.title||x.name))+'</div>').join('')||'<p>No dated records in this snapshot.</p>';
 const points=group(d.sites,'country').filter(([c])=>d.centers[c]).map(([c,n])=>{const [x,y]=d.centers[c];return '<circle cx="'+Number(x)+'" cy="'+Number(y)+'" r="'+(1.4+Math.sqrt(n)*.32)+'" fill="#087f8c" opacity=".73"><title>'+esc(c)+' · '+n+'</title></circle>'}).join('');
 const f=F.rows[0];
 board.innerHTML=`<article><small>01　 /　 PORTFOLIO</small><h3>Drug development</h3><div class="ndaSwitch"><button aria-pressed="true">Stage</button><button aria-pressed="false">Mechanism family</button></div><div class="ndaBars">${bars('stage')}</div>${button('Portfolio atlas','Explore programs')}</article>
 <article><small>02　 /　 INTELLIGENCE</small><h3>Latest headlines</h3><p>Automated matches · verify at source</p>${links(latest)}${button('News radar','All news')}</article>
 <article><small>03　 /　 REGISTRY</small><h3>Trial geography</h3><svg role="img" aria-label="Trial counts by country, detailed view below" viewBox="0 0 360 180"><path fill="#c5deda" fill-rule="evenodd" d="${esc(d.land)}"/>${points}</svg><p>One count per trial per country · country centers</p>${button('World map','Explore map')}</article>
 <article><small>04　 /　 CALENDAR</small><h3>Upcoming milestones</h3>${links(d.events.filter(x=>x.date&&x.date>=d.updated.slice(0,Math.min(10,x.date.length))).sort((a,b)=>a.date.localeCompare(b.date)).slice(0,3))}${button('Catalyst planner','View calendar')}</article>
 <article class="ndaF"><small>05　 /　 FAILURE-INFORMED THERAPEUTIC EVOLUTION</small><h3>${f?esc(f[3])+'　→　'+esc(f[8]):'Explore FITE'}</h3><p>${f?esc(f[10]):''}</p><p>Design comparison only. A shared target does not establish causation or clinical benefit.</p>${button('FITE','Compare approaches')}</article>`;
 board.onclick=e=>{let b=e.target.closest('button');if(!b)return;if(b.dataset.nda)return go(b.dataset.nda);for(let t of board.querySelectorAll('.ndaSwitch button'))t.setAttribute('aria-pressed',String(t===b));board.querySelector('.ndaBars').innerHTML=bars(b===b.parentNode.firstElementChild?'stage':'family')};
}
