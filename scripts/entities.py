"""Entity resolution for companies and drugs. Exact, documented rules only; never fuzzy."""
import json, re, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGAL = ('incorporated inc llc l.l.c ltd limited corp corporation plc sa s.a ag a/s as ab gmbh co company bv b.v nv n.v '
         'spa s.p.a srl kk k.k pty pte kg lp').split()
SUFFIX = re.compile(r'(?:[ ,.]+(?:' + '|'.join(re.escape(x) for x in sorted(LEGAL, key=len, reverse=True)) + r')\.?)+\s*$', re.I)


def core(name):
    """Comparison key: legal suffixes, case and punctuation removed. The words themselves must agree."""
    s = str(name or '').strip().replace('’', "'")
    previous = None
    while previous != s:
        previous, s = s, SUFFIX.sub('', s).strip()
    return re.sub('[^a-z0-9]+', '', s.replace('&', 'and').lower())


def slug(name):
    """Same address rule as the published company pages, so every existing URL keeps working."""
    return (re.sub('[^a-z0-9]+', '-', name.lower()).strip('-')[:58] or 'entry') + '-' + hashlib.sha256(name.encode()).hexdigest()[:9]


def load(name):
    return json.loads((ROOT / 'config' / name).read_text())


class Companies:
    """Maps every recorded organization label to one canonical company."""

    def __init__(self, names, config=None, ownership=None):
        config = config if config is not None else load('entity_aliases.json')
        ownership = ownership if ownership is not None else load('ownership_evidence.json')
        names = [n for n in dict.fromkeys(str(x).strip() for x in names) if n]
        self.link = {}
        explicit = {}
        for group in config['companies']:
            for member in group['members']:
                if member in explicit and explicit[member][0] != group['canonical']:
                    raise ValueError('Company alias assigned twice: ' + member)
                explicit[member] = (group['canonical'], group['relationship'], group['basis'])
        preferred = {}
        # A documented canonical name wins its cluster; otherwise the shortest label does.
        anchors = {core(g['canonical']): g['canonical'] for g in config['companies']}
        for n in sorted(names, key=lambda x: (len(x), x)):
            if n not in explicit:
                preferred.setdefault(core(n), anchors.get(core(n), n))
        for n in names:
            if n in explicit:
                target, relation, basis = explicit[n]
                target = preferred.get(core(target), target)
            else:
                target = preferred[core(n)]
                relation, basis = ('self', '') if target == n else ('alias', 'Same name with a different legal suffix or capitalization')
            self.link[n] = (target, relation, basis)
        self.by_core = {}
        for n, (target, _, _) in self.link.items():
            self.by_core.setdefault(core(n), target)
        for group in config['companies']:
            self.by_core.setdefault(core(group['canonical']), group['canonical'])
        self.renames = config.get('renames', [])
        for r in self.renames:
            self.by_core.setdefault(core(r['former']), self.canonical(r['canonical']))
        self.ownership = [dict(o, sellerName=self.canonical(o['seller']), buyerName=self.canonical(o['buyer'])) for o in ownership]
        for target in {v[0] for v in self.link.values()}:
            if self.link.get(target, (target,))[0] != target:
                raise ValueError('Company alias chain: ' + target)

    def canonical(self, name):
        name = str(name or '').strip()
        if name in self.link:
            return self.link[name][0]
        return self.by_core.get(core(name), name)

    def split(self, label):
        """'A / B' is the dataset's notation for partners."""
        return list(dict.fromkeys(self.canonical(x) for x in str(label or '').split(' / ') if x.strip()))

    def members(self):
        out = {}
        for n, (target, relation, basis) in self.link.items():
            out.setdefault(target, [])
            if n != target:
                out[target].append(dict(name=n, relationship=relation, basis=basis))
        return {k: sorted(v, key=lambda x: x['name']) for k, v in out.items()}


def drug_aliases(config=None):
    """Documented alternate names by program ID, each with a source."""
    out = {}
    for r in (config or load('entity_aliases.json'))['drugs']:
        if not str(r['source']).startswith('https://'):
            raise ValueError('Drug alias needs a source: ' + r['program'])
        out.setdefault(r['program'], []).append(r)
    return out
