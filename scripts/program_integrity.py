"""Shared presentation and conservative publication eligibility; no approval writes."""
import json, re
from pathlib import Path
from urllib.parse import urlsplit

def config():
    return json.loads(Path('config/program_regulatory.json').read_text())

def cohort():
    return set(json.loads(Path('config/program_corrections.json').read_text()).get('historical_baseline_ids',[]))

def fda_url(url):
    try:
        host=urlsplit(url).hostname or ''
        return url.startswith('https://') and (host=='fda.gov' or host.endswith('.fda.gov'))
    except (ValueError,TypeError):
        return False

def approved_info(program):
    r=config()['records'].get(program['id'])
    # Exact stable ID and documented approval are both required.
    return r if r and program.get('asset')==r['asset'] and program['stage']=='Approved for AD' and fda_url(r['source']) else None

def index_eligible(program,flags,registry_ids,regulatory=None,event=None):
    if regulatory:
        return True
    if not program.get('source','').startswith('https://') or not program.get('target') or not program.get('moa'):
        return False
    # Explicit sponsor event has a primary source; do not treat a trial stopping as an identity mismatch.
    if event:
        return True
    if program.get('baseline') or program.get('evidence')=='Investigate':
        return False
    # Ambiguous identity or unresolved records remain excluded.
    blocked=re.compile(r'identity|unrelated|mismatch|conflict|needs confirmation|check primary|insufficient|baseline',re.I)
    if any(blocked.search(str(f)) for f in flags):
        return False
    # Retain only documented study records or explicit FDA sources. Do not equate URL presence with claim verification.
    return bool(registry_ids) and bool(program.get('posted')) or fda_url(program['source'])

def comparisons_for(program,comparisons):
    names=[program['asset'],*(program.get('aliases') or [])]
    names += [re.split(r'\s*\(',n)[0] for n in names]
    patterns=[re.compile(r'(?<!\w)'+re.escape(n.strip())+r'(?!\w)',re.I) for n in names if len(n.strip())>=5]
    return [c for c in comparisons if c.get('program')==program['id'] or any(p.search(str(c.get(k,''))) for p in patterns for k in ('earlier','later'))]
