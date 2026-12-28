"""Conservative registry identity reconciliation; no fuzzy matching."""
import re

def key(s):
    return ' '.join(re.findall(r'[a-z0-9]+',str(s or '').lower()))

def details(arms):
    return [dict(name=x.get('name',''),type=x.get('type',''),aliases=x.get('otherNames',[]),groups=x.get('armGroupLabels',[])) for x in arms.get('interventions',[])]

# Only administrative/dose/formulation suffixes; not arbitrary prefix matches.
CONTROL=re.compile(r'\b(placebo|sham|vehicle|control|dummy|comparator)\b',re.I)
DOSE=r'(?:\d+(?:\.\d+)?\s*(?:mg|mcg|μg|µg|ug|g|ml|iu)(?:\s*/\s*(?:kg|ml))?|(?:low|high|medium)\s+dose)'
TAIL=r'(?:\s*[-–:]?\s*(?:'+DOSE+r'|(?:at\s+)?dose\s+[a-z0-9]+(?:\s+in\s+study\s+part\s+[a-z0-9]+)?|(?:controlled.release|extended.release|immediate.release|ir)\s+tablets?|tablets?|capsules?|granules|injection|infusion|oral\s+solution|active|formulation\s+\d+))+$'
def forms(s):
    s=str(s or '').strip()
    if CONTROL.search(s):return set()
    values={key(s)}
    stripped=re.sub(TAIL,'',s,flags=re.I).strip()
    stripped=re.sub(r'^(?:low|high|medium)\s+dose\s+','',stripped,flags=re.I)
    # Unambiguous protocol descriptors and formulation labels only.
    stripped=re.sub(r'^'+DOSE+r'\s+','',stripped,flags=re.I)
    stripped=re.sub(r'\s*[-–]\s*MCI/AD$','',stripped,flags=re.I)
    stripped=re.sub(r'\s*\((?:SAD|MAD|Abeta vaccine|reference formula/formulation \d+|test formula/formulation \d+)\)$','',stripped,flags=re.I)
    stripped=re.sub(r'\s+(?:gene therapy|product)$','',stripped,flags=re.I)
    values.add(key(stripped))
    # Only a source explicitly identifying an International Nonproprietary Name.
    inn=re.search(r'\(INN:\s*([a-z][a-z -]{3,60})\)',s,re.I)
    if inn:values.add(key(inn[1]))
    # Punctuation/spacing normalization only for alphanumeric development codes.
    for v in list(values):
        if re.fullmatch(r'[a-z]{2,10} ?\d{2,8}[a-z]?',v):values.add(v.replace(' ',''))
    return values-{''}

def identity(asset, aliases, trial):
    if trial.get('error'):return False
    parts=[p.strip() for p in asset.split('+')]
    records=trial.get('intervention_details') or [dict(name=n,aliases=[],groups=[]) for n in trial.get('interventions',[])]
    active=[r for r in records if r.get('name') and not CONTROL.search(r['name'])]
    # Exact combined label is evidence of one named intervention; unlike separate
    # interventions, it does not require inferred co-assignment.
    if len(parts)>1:
        expected=sorted(key(p) for p in parts)
        for r in active:
            components=re.split(r'\s*(?:\+|\bplus\b)\s*',r['name'],flags=re.I)
            if len(components)==len(parts) and sorted(key(p) for p in components)==expected:return True
    candidates=[]
    for part in parts:
        options=[part.split('(')[0],*re.findall(r'\(([^)]+)\)',part)]
        if len(parts)==1:options += [a for a in aliases if isinstance(a,str)]
        target=set().union(*(forms(o) for o in options if len(key(o))>=4 or re.fullmatch(r'[A-Za-z]\d{1,3}',o.strip())))
        hits=[r for r in active if target & set().union(*(forms(a) for a in [r['name'],*r.get('aliases',[])]))]
        if not hits:return False
        candidates.append(hits)
    if len(parts)==1:return True
    # Combination claims require both components in the same explicit arm.
    common=None
    for hits in candidates:
        groups={g for r in hits for g in r.get('groups',[]) if g and not CONTROL.search(g)}
        common=groups if common is None else common & groups
    return bool(common)
