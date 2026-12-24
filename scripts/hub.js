'use strict';
(async () => {
  const $ = id => document.getElementById(id);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
  const safe = u => /^https:\/\//i.test(u || '');
  const link = (u, label) => safe(u) ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>` : esc(label);
  const query = new URLSearchParams(location.search);
  let feed, limit = 40;

  try {
    const response = await fetch('/data/feed.json', {signal: AbortSignal.timeout(20000)});
    if (!response.ok) throw Error(response.status);
    feed = await response.json();
  } catch {
    $('count').textContent = 'Updates could not be loaded. Reload the page to try again.';
    return;
  }

  for (const id of ['q', 'kind', 'tier']) $(id).value = query.get(id) || '';
  $('broad').checked = query.get('broad') === '1';

  const words = () => $('q').value.toLowerCase().split(/\s+/).filter(Boolean);
  const has = text => words().every(w => text.toLowerCase().includes(w));
  const view = () => ['week', 'calendar'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'latest';
  const day = text => new Date(text + 'T00:00:00Z');
  const nice = text => day(text).toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'});
  const month = text => day(text + '-01').toLocaleDateString('en-US', {month: 'long', year: 'numeric', timeZone: 'UTC'});

  function selected() {
    const tier = $('tier').value;
    return feed.records.filter(r =>
      (!$('kind').value || r.kind === $('kind').value) &&
      (tier === 'all' || (tier ? r.tier === tier : r.tier === 'primary' || r.tier === 'registry')) &&
      ($('broad').checked || r.relevant) &&
      has([r.title, ...r.companies, ...r.drugs, r.channel, r.kind].join(' ')));
  }

  const entry = r => `<article><time datetime="${esc(r.date)}">${nice(r.date)}</time><div><h3>${link(r.sources[0].url, r.title)}</h3>
    <p><span class="tier ${esc(r.tier)}">${esc(feed.tiers[r.tier])}</span> · ${esc(r.kind)}${r.company ? ' · ' + (r.company === r.channel ? '' : `<a href="/equity/?company=${encodeURIComponent(r.company)}">${esc(r.company)}</a> · `) : ' · '}${esc(r.channel)}${r.drugs.map(d => ` · <a href="/drugs/${esc(d)}/">${esc(d)}</a>`).join('')}</p>
    ${r.sources.length > 1 ? `<p>Also reported by ${r.sources.slice(1, 6).map(s => link(s.url, s.label)).join(', ')}</p>` : ''}</div></article>`;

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
    const rows = feed.calendar.filter(r => has([r.title, r.company, r.trial, ...r.drugs, ...r.phase].join(' ')));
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
        return `<h2>${month(m)}</h2>` + group.map(r => `<article><time>${esc(r.phase.join(', ') || 'Phase not stated')}</time><div><h3>${link(r.source, r.title)}</h3><p>${esc(r.company)} · ${esc(r.trial)} · ${esc(r.status)}${r.drugs.map(d => ` · <a href="/drugs/${esc(d)}/">${esc(d)}</a>`).join('')}</p></div></article>`).join('');
      }).join('');
    $('more').hidden = shown >= rows.length;
  }

  function draw() {
    const now = view();
    document.querySelectorAll('.views a').forEach(a => a.hash === '#' + now ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
    document.querySelectorAll('.updates').forEach(e => { e.hidden = now === 'calendar'; });
    ({latest, week, calendar})[now]();
  }

  function changed() {
    limit = 40;
    const next = new URLSearchParams();
    for (const id of ['q', 'kind', 'tier']) if ($(id).value) next.set(id, $(id).value);
    if ($('broad').checked) next.set('broad', '1');
    history.replaceState(null, '', location.pathname + (next.size ? '?' + next : '') + location.hash);
    draw();
  }

  for (const id of ['q', 'kind', 'tier', 'broad']) $(id).oninput = changed;
  $('more').onclick = () => { limit += 40; draw(); };
  addEventListener('hashchange', () => { limit = 40; draw(); });
  draw();
})();
