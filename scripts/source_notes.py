"""Extract candidate rows only. No inferred clinical state or AD abbreviation expansion."""
import re,subprocess,hashlib
from datetime import date
def credible(row):
    code=row.get('code','')
    if not re.fullmatch(r'[A-Z]{2,8}-?\d{2,6}[A-Za-z]?',code):return False
    if re.match(r'^(?:NCT|PMID|PMC|ISBN|ISSN|COVID|ICD|HIV|IL|CD|APOE|MMSE|LTC|VS|QTR|USD|FY|FIG|ARIA|EUDRACT)-?\d',code):return False
    text=row.get('context','')
    after=text[len(code):]
    if not text.startswith(code) or re.match(r'\s*[%$]',after):return False
    # A second development cue is mandatory even for a plausible asset code.
    return bool(re.search(r'\b(?:phase|clinical|preclinical|trial|candidate|inhibitor|antibody|agonist|indication|Alzheimer|disease|therapy|cancer|treatment|sclerosis|diabetes|disorder|vaccine|Parkinson)\b',after,re.I) or
                (row.get('phase_hint') and re.search(r'[a-zA-Z]{3,}',after)))
def extract(path):
    text=subprocess.run(['pdftotext','-layout','-f','1','-l','100',str(path),'-'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,check=True).stdout.decode('utf8','replace')
    rows=[]
    for page,body in enumerate(text.split('\f'),1):
        cols=[]
        for line in body.splitlines():
            matches=list(re.finditer(r'Phase\s+(?:[1-3]|I{1,3})\b',line,re.I))
            if len(matches)>1:
                cols=[(m.start(),m.group()) for m in matches]; continue
            for m in re.finditer(r'\b[A-Z]{2,8}[- ]?\d{2,6}[A-Za-z]?\b',line):
                start=m.start()
                phase=min(cols,key=lambda c:abs(c[0]-start))[1] if cols else (matches[0].group() if matches else '')
                cell=re.split(r'\s{3,}|■',line[start:])[0].strip()
                if len(cell)>120:cell=cell[:120]
                row=dict(code=m.group(),page=page,phase_hint=phase,context=cell)
                if credible(row):rows.append(row)
                if len(rows)>=500:return rows
    return rows
def delta(old,new):
    def bycode(rows):
        d={}
        for r in rows:d.setdefault(r['code'],set()).add(r['phase_hint'])
        return d
    a,b=map(bycode,(old,new))
    return dict(appeared=sorted(b.keys()-a.keys()),absent=sorted(a.keys()-b.keys()),phase_hint_changed=sorted(k for k in a.keys()&b.keys() if a[k]!=b[k]))
def age(d,today):
    if not d:return 'undated'
    days=(today-date.fromisoformat(d)).days
    return 'future' if days<0 else 'historical' if days>180 else 'dated snapshot'
