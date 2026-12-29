'use strict';
(async () => {
  const $ = id => document.getElementById(id);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
  const safe = u => /^https:\/\//i.test(u || '');
  const link = (u, label) => safe(u) ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>` : esc(label);
  const query = new URLSearchParams(location.search);
  let feed, limit = 40;
  const picked = new Set();
  const name = id => feed.drug_names?.[id] || id;

  try {
    const response = await fetch('/data/feed.json', {signal: AbortSignal.timeout(20000)});
    if (!response.ok) throw Error(response.status);
    feed = await response.json();
  } catch {
    $('count').textContent = 'Updates could not be loaded. Reload the page to try again.';
    return;
  }

  for (const id of ['q', 'kind', 'tier', 'period']) $(id).value = query.get(id) || '';
  $('broad').checked = query.get('broad') === '1';

  const words = () => $('q').value.toLowerCase().split(/\s+/).filter(Boolean);
  const has = text => words().every(w => text.toLowerCase().includes(w));
  const view = () => ['week', 'calendar'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'latest';
  const day = text => new Date(text + 'T00:00:00Z');
  const nice = text => day(text).toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'});
  const month = text => day(text + '-01').toLocaleDateString('en-US', {month: 'long', year: 'numeric', timeZone: 'UTC'});

  const dateFloor = days => new Date(day(feed.updated.slice(0,10)) - (days-1)*864e5).toISOString().slice(0,10);
  function selected() {
    const tier = $('tier').value;
    return feed.records.filter(r => (!query.get('event') || r.id===query.get('event')) &&
      (!$('period').value || r.date >= dateFloor(Number($('period').value))) &&
      (!$('kind').value || r.kind === $('kind').value) &&
      (tier === 'all' || (tier ? r.tier === tier : r.tier === 'primary' || r.tier === 'registry')) &&
      ($('broad').checked || r.relevant) &&
      has([r.title, ...r.companies, ...r.drugs, ...r.drugs.map(name), r.channel, r.kind].join(' '))).sort((a,b)=>String(b.date).localeCompare(String(a.date))||Number(a.tier==='secondary')-Number(b.tier==='secondary'));
  }

  const question = {Company:'What changed in development? Check the underlying announcement.',Regulatory:'Check jurisdiction, indication and label before interpreting impact.',Financial:'Check reporting period, cash use and other products.',Deal:'Check deal terms, closing conditions and rights.',Publication:'Check methods, study population and limitations.', 'Clinical trial':'Check intervention, design and registry change.'};
  const entry = r => `<article><time datetime="${esc(r.date)}">${nice(r.date)}</time><div><h3>${link(r.sources[0].url, r.title)}</h3>
    <p><span class="tier ${esc(r.tier)}">${esc(feed.tiers[r.tier])}</span> · ${esc(r.kind)}${r.company ? ' · ' + (r.company === r.channel ? '' : `<a href="/equity/?company=${encodeURIComponent(r.company)}">${esc(r.company)}</a> · `) : ' · '}${esc(r.channel)}${r.drugs.map(d => ` · <a href="/drugs/${esc(d)}/">${esc(name(d))}</a>`).join('')}</p>
    ${(r.reported_facts||[]).length?'<details><summary>Reported financial facts (period-specific)</summary>'+r.reported_facts.map(f=>'<p>'+esc(f.concept)+' · '+esc(f.unit)+' '+esc(Number(f.value).toLocaleString('en-US'))+' · '+esc([f.start,f.end].filter(Boolean).join(' to '))+' · '+link(f.source,'Filing')+'</p>').join('')+'</details>':''}
    ${r.summary?'<p>'+esc(r.summary)+'</p>':''}${r.implication?'<p><strong>Equity analyst implications:</strong> '+esc(r.implication)+'</p>':''}
    ${r.status_signal?'<p>'+esc(r.status_signal)+'</p>':''}${r.evidence_state?'<p class="note">'+esc(r.evidence_state)+'</p>':''}
    ${(r.related_events||[]).map(id=>{const other=feed.records.find(e=>e.id===id);return other?'<p>Related development: <a href="?event='+encodeURIComponent(id)+'">'+esc(other.title)+'</a></p>':''}).join('')}
    <p class="note">${esc(question[r.kind]||'Inspect the cited source.')}</p><label class="brief-pick"><input type="checkbox" data-event="${esc(r.id)}" ${picked.has(r.id)?'checked':''}> Add to research brief</label>
    ${r.sources.length > 1 ? `<p>Also reported by ${r.sources.slice(1, 6).map(s => link(s.url, s.label)).join(', ')}</p>` : ''}</div></article>`;

  function eventRows(){
    const rows=selected();
    return view()==='week'?rows.filter(r=>r.date>=dateFloor(7)):rows;
  }
  function calendarRows(){
    return feed.calendar.filter(r=>has([r.title,r.company,r.trial,...r.drugs,...r.drugs.map(name),...r.phase].join(' ')));
  }
  function guidanceRows(){return feed.guidance.filter(r=>has([r.title,r.company].join(' ')));}
  function download(content,name,type){
    const url=URL.createObjectURL(new Blob([content],{type})),a=document.createElement('a');
    a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const cell=x=>{let s=String(x??'');if(/^[\s]*[=+@-]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';};
  const csv=rows=>'\ufeff'+rows.map(row=>row.map(cell).join(',')).join('\r\n');
  function exports(){
    const cal=view()==='calendar';
    $('brief-export').hidden=cal;$('brief-clear').hidden=cal;
    $('brief-export').disabled=!picked.size;$('brief-clear').disabled=!picked.size;
    $('csv-export').disabled=cal?!(calendarRows().length+guidanceRows().length):!eventRows().length;
    $('brief-note').textContent=cal?'Export company guidance and registry estimates with timing type, source links and trial IDs. Estimates are not promised results dates.':'Select events below to include dates, evidence labels and original sources. No login required; selection stays in this page.';
    $('brief-status').textContent=cal?'Calendar exports include the entire filtered result, not just visible rows.':picked.size+' selected across filters · CSV exports all filtered results.';
  }
  $('brief-export').onclick=()=>{
    const rows=feed.records.filter(r=>picked.has(r.id));
    const lines=['# NeuroDrug Atlas research brief','Snapshot: '+feed.updated,'Selected events: '+rows.length,'Source labels identify provenance, not independent verification. Registry dates are not guaranteed readouts.',''];
    for(const r of rows){
      lines.push('## '+r.title,r.date+' | '+r.kind+' | '+(feed.tiers[r.tier]||r.tier)+' | '+(r.company||'Attribution unresolved'),'Programs: '+r.drugs.map(name).join(', '),'Research question: '+(question[r.kind]||'Inspect original source.'),r.summary||'',r.implication||'',r.evidence_state||'','Sources:');
      for(const s of r.sources)if(safe(s.url))lines.push('- '+s.label+': '+s.url);
      lines.push('');
    }
    download(lines.join('\n'),'neurodrug-atlas-brief-'+feed.updated.slice(0,10)+'.md','text/markdown;charset=utf-8');
  };
  $('csv-export').onclick=()=>{
    const cal=view()==='calendar';
    const rows=cal?[['Timing type','Date or window','Company','Title','Trial ID','Phase','Status','Source','Dataset date'],...guidanceRows().map(r=>['Company guidance',r.window,r.company,r.title,'','','',r.source,feed.updated]),...calendarRows().map(r=>['Registry estimated primary completion',r.day||r.month,r.company,r.title,r.trial,r.phase.join('; '),r.status,r.source,feed.updated])]:[['Event ID','Date','Title','Type','Provenance','Company','Programs','Source URLs','Snapshot'],...eventRows().map(r=>[r.id,r.date,r.title,r.kind,feed.tiers[r.tier]||r.tier,r.company,r.drugs.map(name).join('; '),r.sources.map(s=>s.url).filter(safe).join(' | '),feed.updated])];
    download(csv(rows),'neurodrug-atlas-'+(cal?'calendar':'events')+'-'+feed.updated.slice(0,10)+'.csv','text/csv;charset=utf-8');
  };
  $('brief-clear').onclick=()=>{picked.clear();document.querySelectorAll('[data-event]').forEach(x=>x.checked=false);exports();};
  $('list').addEventListener('change',e=>{
    const id=e.target.dataset.event;
    if(id){if(e.target.checked)picked.add(id);else picked.delete(id);exports();}
  });
  function latest() {
    const rows = selected();
    $('count').textContent = `${rows.length} updates · data as of ${nice(feed.updated.slice(0, 10))}`;
    $('list').innerHTML = rows.slice(0, limit).map(entry).join('') || '<p>No updates match. Clear a filter or include news coverage.</p>';
    $('more').hidden = rows.length <= limit;
  }

  function week() {
    const end = feed.updated.slice(0, 10), start = new Date(day(end) - 6 * 864e5).toISOString().slice(0, 10);
    const rows = selected().filter(r => r.date >= start);
    $('count').textContent = `${rows.length} updates from ${nice(start)} to ${nice(end)}`;
    $('list').innerHTML = feed.kinds.map(kind => {
      const group = rows.filter(r => r.kind === kind);
      return group.length ? `<h2>${esc(kind)} · ${group.length}</h2>` + group.slice(0, 12).map(entry).join('') +
        (group.length > 12 ? `<p><a href="?kind=${encodeURIComponent(kind)}#latest">All ${group.length}</a></p>` : '') : '';
    }).join('') || '<p>No updates match this week.</p>';
    $('more').hidden = true;
  }

  function calendar() {
    const rows = feed.calendar.filter(r => has([r.title, r.company, r.trial, ...r.drugs, ...r.drugs.map(name), ...r.phase].join(' ')));
    const guided = feed.guidance.filter(r => has([r.title, r.company].join(' ')));
    const months = [...new Set(rows.map(r => r.month))];
    let shown = 0;
    $('count').textContent = `${guided.length} company guidance items and ${rows.length} registry estimates`;
    $('list').innerHTML = (guided.length ? '<h2>Company guidance</h2><p class="note">Timing a company has announced. It can change.</p>' + guided.map(r =>
      `<article><time>${esc(r.window)}</time><div><h3>${link(r.source, r.title)}</h3><p><a href="/equity/?company=${encodeURIComponent(r.company)}">${esc(r.company)}</a> · announced ${nice(r.date)}</p></div></article>`).join('') : '') +
      '<h2>Registry estimates</h2><p class="note">Expected primary completion of data collection. Results usually follow later.</p>' + months.map(m => {
        if (shown >= limit) return '';
        const group = rows.filter(r => r.month === m);
        shown += group.length;
        return `<h2>${month(m)}</h2>` + group.map(r => `<article><time>${esc(r.phase.join(', ') || 'Phase not stated')}</time><div><h3>${link(r.source, r.title)}</h3><p>${esc(r.company)} · ${esc(r.trial)} · ${esc(r.status)}${r.drugs.map(d => ` · <a href="/drugs/${esc(d)}/">${esc(name(d))}</a>`).join('')}</p></div></article>`).join('');
      }).join('');
    $('more').hidden = shown >= rows.length;
  }

  function draw() {
    const now = view();
    document.querySelectorAll('.views a').forEach(a => a.hash === '#' + now ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
    document.querySelectorAll('.updates').forEach(e => { e.hidden = now === 'calendar'; });
    ({latest, week, calendar})[now]();exports();
  }

  function changed() {
    limit = 40;
    const next = new URLSearchParams();
    for (const id of ['q', 'kind', 'tier', 'period']) if ($(id).value) next.set(id, $(id).value);
    if ($('broad').checked) next.set('broad', '1');
    history.replaceState(null, '', location.pathname + (next.size ? '?' + next : '') + location.hash);
    draw();
  }

  for (const id of ['q', 'kind', 'tier', 'period', 'broad']) $(id).oninput = changed;
  $('more').onclick = () => { limit += 40; draw(); };
  addEventListener('hashchange', () => { limit = 40; draw(); });
  draw();
})();
