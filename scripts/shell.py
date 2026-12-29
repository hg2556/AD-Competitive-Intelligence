"""One header for every page: six sections, and the pages that belong to each.

launch.py runs apply() last, so builders do not write their own navigation.
The homepage application draws the same six sections in edition.js.
"""
from html import escape
from pathlib import Path
import hashlib, re, shutil

LOGO = '<img src="/mark.svg" alt="" width="34" height="34">'
# key, label, address, then the pages inside the section
SECTIONS = [
    ('home', 'Home', '/#atlas/home', []),
    ('atlas', 'Therapeutic Atlas', '/#atlas/therapies', [
        ('Pathways', '/therapies/'), ('Mechanism explorer', '/#atlas/mechanisms'), ('Landscape', '/landscape/'), ('Comparisons', '/evolution/'), ('Design risks', '/scorecards/'),
        ('About FITE', '/fite.html'), ('Evidence labels', '/evolution/methods/')]),
    ('pipeline', 'Drug Pipeline', '/#atlas/programs', [
        ('Programs', '/#atlas/programs'), ('Compare drugs', '/#atlas/compare'), ('Evidence directory', '/evidence/'), ('Trial design check', '/design/'), ('Readout ledger', '/readouts/')]),
    ('companies', 'Companies', '/#atlas/developers', [
        ('Directory', '/#atlas/developers'), ('Company research', '/equity/'), ('Valuation worksheet', '/research/')]),
    ('intelligence', 'Intelligence', '/intelligence/', [
        ('Updates and calendar', '/intelligence/'), ('Trends', '/#atlas/trends'), ('Readouts to watch', '/watch/'),
        ('Changes since last run', '/lab/today.html')]),
    ('research', 'Research', '/library/', [
        ('Library', '/library/'), ('Field notes & tools', '/#atlas/research-tools'), ('Research lab', '/lab/'), ('Datasets', '/releases/'), ('Methods', '/methods.html'),
        ('User guide', '/#atlas/guide')]),
]
# The first match decides the section of a page. Pages outside the list show no active section.
PLACES = [
    (r'lab/today\.html', 'intelligence'), (r'intelligence/|watch/', 'intelligence'),
    (r'therapies/|landscape/|evolution/|failures/|scorecards/|mechanisms/|fite\.html', 'atlas'),
    (r'drugs/|design/|trials/|evidence/|readouts/', 'pipeline'), (r'companies/|equity/|research/', 'companies'),
    (r'library/|lab/|releases/|methods\.html', 'research'),
]
# Headers written by the older page templates.
OLD = [r'<header id="mast">.*?</header>', r'<nav><a href="/">NeuroDrug Atlas</a>.*?</nav>',
       r'<header><a href="/">NeuroDrug Atlas</a>.*?</header>',
       r'<header><div><strong><a href="https://neurodrugatlas.com/">NeuroDrug Atlas</a>.*?</header>',
       r'<div class="subnav">.*?</div>', r'<header><a href="\.\./">NeuroDrug <em>Atlas</em></a>.*?</header>',
       r'<a href="/">← NeuroDrug Atlas</a>', r'<a href="https://neurodrugatlas.com/">← NeuroDrug Atlas</a>',
       r'<a href="/">← Home</a> <a href="/lab/">Research Lab</a> <a href="/fite.html">FITE</a>']


def section(path):
    return next((key for pattern, key in PLACES if re.match(pattern, path)), '')


def header(path):
    here = section(path)
    page = '/' + re.sub(r'index\.html$', '', path)
    link = lambda label, href, on: '<a href="%s"%s>%s</a>' % (href, ' aria-current="page"' if on else '', escape(label))
    inside = next((pages for key, _, _, pages in SECTIONS if key == here), [])
    main = ''.join(link(label, href, key == here) for key, label, href, _ in SECTIONS)
    sub = ''.join(link(label, href, href == page) for label, href in inside)
    return ('<div class="ndaBar" id="ndaBar"><a class="ndaSkip" href="#ndaContent">Skip to content</a><div class="ndaBarIn">'
            '<a class="ndaLogo" href="/#atlas/home">' + LOGO + '<span>NeuroDrug <em>Atlas</em></span></a>'
            '<nav class="ndaMain" aria-label="Main">' + main + '</nav></div>'
            + ('<nav class="ndaSub" aria-label="In this section"><div>' + sub + '</div></nav>' if sub else '')
            + '</div><div id="ndaContent" tabindex="-1"></div>')


def insert(text, path, version, selection_version=None):
    """Replace an old template header with the shared one."""
    for pattern in OLD:
        text = re.sub(pattern, '', text, count=1, flags=re.S)
    css = '<link rel="stylesheet" href="/shell.css?v=%s">' % version
    if selection_version:
        css += '<script defer src="/research-selection.js?v=%s"></script>' % selection_version
    if '</head>' in text:
        text = text.replace('</head>', css + '</head>', 1)
        start = re.search(r'<body[^>]*>', text).end()
    else:
        # Short templates without head and body tags: the page starts at the first header or main element.
        start = re.search(r'<(?:header|main|body)\b', text).start()
        text = text[:start] + css + text[start:]
        start += len(css)
    return text[:start] + header(path) + text[start:]


def apply(site):
    shutil.copy(Path(__file__).with_name('shell.css'), site / 'shell.css')
    version = hashlib.sha256((site / 'shell.css').read_bytes()).hexdigest()[:12]
    selection_version = hashlib.sha256((site / "research-selection.js").read_bytes()).hexdigest()[:12] if (site / "research-selection.js").exists() else None
    done = 0
    for page in sorted(site.rglob('*.html')):
        path = page.relative_to(site).as_posix()
        text = page.read_text()
        if path in ('index.html','equity/market-chart.html') or path.startswith('data/') or 'http-equiv="refresh"' in text or 'id="ndaBar"' in text:
            continue
        page.write_text(insert(text, path, version, selection_version))
        done += 1
    print('Shared header on', done, 'pages')
