'use strict';
(async () => {
  const page = document.currentScript?.dataset.page || document.querySelector('script[data-page]').dataset.page;
  const $ = id => document.getElementById(id);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');

  if (page === 'watch') {
    const query = new URLSearchParams(location.search);
    const rows = [...document.querySelectorAll('#list article')];
    if (query.get('phase')) $('phase').value = query.get('phase');
    if (query.get('mechanism')) $('mechanism').value = query.get('mechanism');
    const draw = () => {
      const least = +$('phase').value, key = $('mechanism').value;
      let shown = 0;
      for (const row of rows) {
        row.hidden = +row.dataset.phase < least || (key && !row.dataset.keys.split(' ').includes(key));
        shown += !row.hidden;
      }
      $('count').textContent = shown ? `${shown} trial${shown === 1 ? "" : "s"}` : 'No trials match. Choose all phases or another mechanism.';
      const next = new URLSearchParams();
      if (least !== 2) next.set('phase', least);
      if (key) next.set('mechanism', key);
      history.replaceState(null, '', location.pathname + (next.size ? '?' + next : '') + location.hash);
    };
    $('phase').onchange = $('mechanism').onchange = draw;
    draw();
  }

  if (page === 'design') {
    let data;
    try {
      const response = await fetch('/data/trial_designs.json', {signal: AbortSignal.timeout(20000)});
      if (!response.ok) throw Error(response.status);
      data = await response.json();
    } catch {
      $('answer').innerHTML = '<p>The comparison could not be loaded. Reload the page to try again.</p>';
      return;
    }
    const words = {RECRUITING: 'recruiting', COMPLETED: 'completed', TERMINATED: 'terminated', WITHDRAWN: 'withdrawn', SUSPENDED: 'suspended', UNKNOWN: 'status unknown',
      ACTIVE_NOT_RECRUITING: 'active, not recruiting', NOT_YET_RECRUITING: 'not yet recruiting', ENROLLING_BY_INVITATION: 'by invitation'};
    const place = (value, list, unit) => {
      if (list.length < 5) return `Only ${list.length} comparable trials report this, too few to compare.`;
      const below = list.filter(x => x < value).length, sorted = [...list].sort((a, b) => a - b);
      const middle = (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.ceil((sorted.length - 1) / 2)]) / 2;
      return `More than ${below} of ${list.length} comparable trials. Their median is ${Math.round(middle).toLocaleString('en-US')} ${unit}.`;
    };
    const name = t => t.page ? `<a href="/drugs/${esc(t.page)}/">${esc(t.drug)}</a>` : esc(t.drug);
    const draw = () => {
      const phase = +$('phase').value, key = $('mechanism').value, measure = $('measure').value, people = +$('people').value, months = +$('months').value;
      const same = data.trials.filter(t => t.phase === phase);
      const near = key ? same.filter(t => t.keys.includes(key)) : same;
      const pool = near.length >= 8 ? near : same;
      const using = same.filter(t => t.measures.includes(measure));
      const shown = [...using].sort((a, b) => (b.keys.includes(key) - a.keys.includes(key)) || (b.people || 0) - (a.people || 0)).slice(0, 8);
      const ended = near.filter(t => ['TERMINATED', 'WITHDRAWN', 'SUSPENDED'].includes(t.status));
      const cases = data.cases.filter(c => key && c.keys.includes(key));
      const scope = pool === same && key ? `There are only ${near.length} Phase ${phase} trials for this mechanism, so size and length are compared with all ${same.length} Phase ${phase} trials.` : `Compared with ${pool.length} Phase ${phase} trials${key ? ' for ' + data.names[key] : ''}.`;
      $('answer').innerHTML = `<p>${esc(scope)}</p><dl class="brief">
        <div><dt>Size</dt><dd>${people > 0 ? place(people, pool.map(t => t.people).filter(Boolean), 'people') : 'Enter the number of people.'}</dd></div>
        <div><dt>Length</dt><dd>${months > 0 ? place(months, pool.map(t => t.months).filter(Boolean), 'months') : 'Enter the number of months.'}</dd></div>
        <div><dt>Primary outcome</dt><dd>${using.length} of ${same.length} Phase ${phase} trials name ${esc(measure)} as a primary outcome.</dd></div>
        <div class="wide"><dt>Stopped early</dt><dd>${ended.length} of ${near.length}${ended.length ? `. Reasons given by the sponsor:<ul>${ended.map(t => `<li>${name(t)}: ${esc(t.reason || 'none given')}</li>`).join('')}</ul>` : ''}</dd></div></dl>
        ${shown.length ? `<h3>Phase ${phase} trials that use ${esc(measure)}</h3><ul>${shown.map(t => `<li>${name(t)} · <a href="https://clinicaltrials.gov/study/${esc(t.id)}" target="_blank" rel="noopener noreferrer">${esc(t.id)}</a> · ${t.people ? t.people.toLocaleString('en-US') + ' people · ' : ''}${esc(words[t.status] || t.status)}${t.results ? ' · results posted' : ''}</li>`).join('')}</ul>` : ''}
        ${key ? `<h3>Setbacks to check for ${esc(data.names[key])}</h3>${cases.length ? `<ul>${cases.map(c => `<li><a href="${esc(c.page)}">${esc(c.earlier)}</a>: ${esc(c.observed)}<br><small>What a later program changed: ${esc(c.difference)}${c.reviewed ? '' : ' · expert review pending'}</small></li>`).join('')}</ul>` : '<p>No comparison is recorded yet.</p>'}` : '<p>Choose a mechanism to see earlier setbacks.</p>'}`;
    };
    $('plan').addEventListener('input', draw);
    $('plan').addEventListener('submit', e => e.preventDefault());
    draw();
  }
})();
