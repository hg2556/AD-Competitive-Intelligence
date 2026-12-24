"""Last gate before publication: links, labels, evidence and data loss in the built site."""
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import json, re, subprocess

import shell

SITE = Path('site')
HOST = 'neurodrugatlas.com'
KEEP = 0.9  # refuse to publish if a core collection shrinks by more than 10% in one run
# Addresses that people may have saved. They must keep working.
PERMANENT = ['therapies/', 'evolution/', 'evolution/methods/', 'failures/M01/', 'comparisons/M01/', 'evidence/', 'scorecards/', 'readouts/',
             'releases/', 'library/', 'lab/', 'lab/today.html', 'equity/', 'research/', 'intelligence/', 'health/', 'quality/', 'landscape/', 'watch/', 'design/', 'fite.html', 'methods.html',
             'about.html', 'founder.html', 'contact.html', 'privacy.html', 'terms.html', 'sitemap.xml', 'robots.txt', 'member.js',
             'data/briefing.json', 'data/master.json', 'data/evolution-audit.json', 'data/release-quality.json', 'data/company_profiles.html']


def need(ok, message):
    if not ok:
        raise ValueError(message)


def target(page, link):
    """Local file behind a link, or None when it points elsewhere."""
    parts = urlsplit(urljoin('https://%s/%s' % (HOST, page), link))
    if parts.scheme not in ('http', 'https') or parts.netloc != HOST:
        return None
    path = unquote(parts.path).lstrip('/')
    return path + 'index.html' if path == '' or path.endswith('/') else path


def links(site):
    files = {p.relative_to(site).as_posix() for p in site.rglob('*') if p.is_file()}
    broken = Counter()
    for page in sorted(n for n in files if n.endswith('.html') and not n.startswith('data/')):
        text = re.sub(r'<script\b.*?</script>', '', (site / page).read_text(), flags=re.S)
        for link in set(re.findall(r'\b(?:href|src)="([^"#][^"]*)"', text)):
            if '${' in link or link.startswith(('mailto:', 'data:')):
                continue
            path = target(page, link)
            if path and path not in files and path + '/index.html' not in files:
                broken[path, page.split('/')[0]] += 1
    need(not broken, 'Broken internal links: ' + ', '.join('%s (from %s)' % k for k, _ in broken.most_common(12)))
    return len(files)


def structure(site):
    for path in PERMANENT:
        file = site / (path + 'index.html' if path.endswith('/') else path)
        need(file.is_file(), 'Published address is missing: ' + path)
    labels = [label for _, label, _, _ in shell.SECTIONS]
    need(len(labels) == 6, 'The site has six main sections')
    for page in ('therapies/index.html', 'evidence/index.html', 'equity/index.html', 'intelligence/index.html', 'library/index.html', 'about.html'):
        text = (site / page).read_text()
        need(text.count('id="ndaBar"') == 1, 'Shared header missing on ' + page)
        main = re.search(r'<nav class="ndaMain".*?</nav>', text, re.S)[0]
        need(re.findall(r'>([^<]+)</a>', main) == labels, 'Navigation differs on ' + page)
        need('health/' not in main, 'Platform status belongs outside the main navigation')
    need('content="noindex' in (site / 'health/index.html').read_text(), 'Platform status should not be indexed')


def evidence(site, db, feed):
    """Every public claim keeps its source, and only the owner's workflow can produce "Verified"."""
    approved = {e['key'][2:] for e in read('data/review_history.json')['entries'] if e.get('action') == 'approved' and e.get('authorization')}
    for drug in db['drugs']:
        check = drug['verification']
        need(check['label'] and check['reason'], 'No verification result for ' + drug['id'])
        need(check['state'] != 'verified' or drug['id'] in approved, 'Verified without an authorized review: ' + drug['id'])
    for item in db['comparisons']:
        page = (site / item['page'].strip('/') / 'index.html').read_text()
        need(item['sources'] and all(u.replace('&', '&amp;') in page or u in page for u in item['sources'][:2]), 'Comparison page lost its sources: ' + item['id'])
        need((item['review'] == 'curated') == ('· Expert review pending</p>' not in page), 'Wrong review label on ' + item['id'])
    need(all(r['sources'] for r in feed['records']), 'Update without a source')


def read(path):
    return json.loads(Path(path).read_text())


def saved(path):
    """The version of a data file in the last commit, or None outside a repository."""
    done = subprocess.run(['git', 'show', 'HEAD:' + path], capture_output=True)
    return json.loads(done.stdout) if done.returncode == 0 else None


def loss(before, now, name):
    need(not before or now >= before * KEEP, '%s fell from %s to %s. Publication stopped.' % (name, before, now))


def main():
    db, feed = read('data/atlas_db.json'), read('data/feed.json')
    count = links(SITE)
    structure(SITE)
    evidence(SITE, db, feed)
    old, trials = saved('data/atlas_db.json'), saved('data/clinical_trials.json')
    for name in ('drugs', 'companies', 'comparisons'):
        loss(old and len(old[name]), len(db[name]), name.capitalize())
    loss(trials and len(trials['trials']), len(read('data/clinical_trials.json')['trials']), 'Trials')
    print('Site checks passed:', count, 'files,', len(db['comparisons']), 'comparisons,', len(feed['records']), 'updates')


if __name__ == '__main__':
    main()
