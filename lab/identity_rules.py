"""Deterministic single-study identity checks. No inferred ownership."""
import re
import unicodedata

def clean(v):
    return ' '.join(unicodedata.normalize('NFC',v).casefold().replace('–','-').replace('‑','-').split())

def token(name):
    # Retain Greek characters, decimal points, salts, stereochemistry and formulation.
    s=clean(name)
    if not s or any(c in s for c in '+/,;()') or s.startswith('-'):
        return ''
    if re.fullmatch(r'[a-z]{1,10}[- ]?\d+[a-z]?',s):
        s=re.sub('[- ]','',s)
    if len(s)<4 or not any(c.isalpha() for c in s) or s in {'active','control','placebo','experimental','drug','treatment','study drug','high dose','low dose','unknown','saline','vehicle','none','test','other'}:
        return ''
    return s

def names(asset):
    s=clean(asset)
    pair=re.fullmatch(r'([^()]+?)\s+\(([^()]+)\)',s)
    if pair and token(pair[1]) and token(pair[2]) and re.fullmatch(r'[a-z]+[- ]?\d+[a-z0-9.-]*',pair[2]):
        return [token(pair[1]),token(pair[2])]
    return [token(s)] if token(s) else []

def base(label):
    s=re.sub(r'^experimental:\s*','',clean(label))
    return token(re.sub(r'\s+\d+(?:\.\d+)?\s*(?:mg|mcg|µg|g|ug)$','',s))

def sponsor(s):
    s=clean(s).replace('&',' and ').replace('.','').replace(',',' ')
    s=' '.join(s.replace('-',' ').split())
    s=re.sub(r' (?:co ?ltd|incorporated|inc|ltd|limited|llc|gmbh|plc|corp|corporation|sa|ag)$','',s)
    return s if len(s)>=4 and s not in {'academic investigator','academic consortium','unknown','industry','sponsor','university','hospital','generic drug'} else ''

def match(p,f,t,ambiguous):
    asset=names(p['asset'])
    if not asset or any(a in ambiguous for a in asset):
        return False,'Ambiguous or insufficient drug identity'
    placebo={'placebo','matching placebo','placebo comparator'}
    local=[base(i) for i in t['interventions'] if clean(i) not in placebo]
    arms=[a for a in f['drugs'] if clean(a['name']) not in placebo]
    if not arms or '' in local or len(set(local))!=1 or sorted(local)!=sorted(base(a['name']) for a in arms):
        return False,'Interventions or comparator need reconciliation'
    primary=local[0]
    if primary in ambiguous:
        return False,'Ambiguous registry identity'
    if primary in asset:
        route='Atlas alternate name' if primary!=asset[0] else 'Intervention name'
    elif all(set(asset).intersection(token(x) for x in a['aliases']) for a in arms):
        route='Registry alias'
    else:
        return False,'No exact drug or study alias match'
    if any(clean(a['name'])!=primary for a in arms):
        route+=' (normalized)'
    lead=sponsor(f['sponsor'])
    if not lead or sponsor(t['company'])!=lead:
        return False,'Lead sponsor unresolved across snapshots'
    parties=re.split(r'\s+/\s+',p['company'])
    if sum(sponsor(x)==lead for x in parties)!=1:
        return False,'Sponsor needs reconciliation'
    method='listed partner' if len(parties)>1 else ('exact sponsor' if clean(p['company'])==clean(f['sponsor']) else 'normalized sponsor')
    return True,route+' · '+method

def indication(value):
    from html import unescape
    s=clean(unescape(value)).replace('’',"'").replace("' s","'s")
    return bool(re.fullmatch(r"(?:(?:early|mild|moderate|late|early-onset|late-onset|prodromal|preclinical) )?alzheimer(?:'s|s)? disease(?: \(ad\)|, (?:early|late) onset)?",s))
