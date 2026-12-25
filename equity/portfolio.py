"""Portfolio evidence helpers, called by the existing company builder and source monitor.
A registry intervention, company table row, revenue tag and verified commercial right
are different evidence types. No implication of ownership from trial sponsorship.
"""
import re, math, datetime as dt
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urlsplit

AD=re.compile(r'\balzheimer(?:[’\']s|s)?\b',re.I)
AREAS=[
 ('Alzheimer’s',AD),('Oncology',re.compile(r'cancer|neoplasm|tumou?r|carcinoma|leukemia|lymphoma|myeloma|melanoma|sarcoma',re.I)),
 ('Metabolic',re.compile(r'diabet|obes|overweight|metabolic|dyslipid|hyperlipid|lipoprotein|steatohepat|steatotic',re.I)),
 ('Immunology',re.compile(r'psoriasis|arthritis|lupus|crohn|colitis|immune|autoimmune|urticaria|dermatitis',re.I)),
 ('Other neuroscience',re.compile(r'parkinson|multiple sclerosis|amyotrophic|spinal muscular|epilep|ataxia|schizophren|depression|migraine|angelman|huntington|dementia|neuropath',re.I)),
 ('Cardiovascular',re.compile(r'cardio|heart|atherosclero|hypertension|myocard|stroke',re.I)),
 ('Rare / genetic',re.compile(r'rare disease|genetic disorder|duchenne|sickle cell|hemophilia|chylomicronemia',re.I)),
 ('Infectious disease',re.compile(r'infection|viral|hepatitis|influenza|hiv|covid|tuberculosis',re.I))]
ACTIVE={'RECRUITING','ACTIVE_NOT_RECRUITING','NOT_YET_RECRUITING','ENROLLING_BY_INVITATION'}
THERAPY={'DRUG','BIOLOGICAL','GENETIC'}
CONTROL=re.compile(r'\b(placebo|sham|standard of care|usual care|no intervention|vehicle|saline|control group|comparator|questionnaire|counseling|assessment|telephone|training|exercise|imaging|procedure|observation|monitoring)\b',re.I)
def key(v):return ' '.join(str(v or '').strip().casefold().split())
def area(conditions):
    v=[str(x) for x in conditions if x]
    matches={n for n,r in AREAS if any(r.search(c) for c in v)}
    return next(iter(matches)) if len(matches)==1 else 'Multiple areas' if matches else 'Other / unclassified'
def stage(phases):
    s=set(phases or [])
    return 'Late stage' if s&{'PHASE3','PHASE4','PHASE 3','PHASE 4','PHASE 2/3','PHASE2/3'} else 'Early stage' if s&{'EARLY_PHASE1','PHASE1','PHASE2','PHASE 1','PHASE 2','PHASE 1/2','PHASE1/2','PRECLINICAL','DISCOVERY'} else 'Stage unknown'
def valid_url(v):
    try:return urlsplit(v).scheme=='https' and bool(urlsplit(v).hostname) and not urlsplit(v).username
    except (TypeError,ValueError):return False
class PipelineTables(HTMLParser):
    """Conservative explicit column extraction. No free-text guessing."""
    def __init__(self):super().__init__();self.tables=[];self.stack=[];self.row=None;self.cell=None;self.skip=0
    def handle_starttag(self,t,a):
        if t in ('script','style'):self.skip+=1
        if self.skip:return
        if t=='table':self.stack.append([])
        if self.stack and t=='tr':self.row=[]
        if self.row is not None and t in ('td','th'):self.cell=[]
    def handle_data(self,d):
        if not self.skip and self.cell is not None:self.cell.append(d)
    def handle_endtag(self,t):
        if t in ('script','style'):self.skip=max(0,self.skip-1);return
        if self.skip:return
        if t in ('td','th') and self.cell is not None and self.row is not None:
            self.row.append(' '.join(' '.join(self.cell).split())[:400]);self.cell=None
        if t=='tr' and self.row is not None and self.stack:self.stack[-1].append(self.row);self.row=None
        if t=='table' and self.stack:self.tables.append(self.stack.pop())
def pipeline_rows(html):
    p=PipelineTables();p.feed(html);out=[]
    for table in p.tables:
        for i,header in enumerate(table[:5]):
            h=[key(v) for v in header]
            def col(names):return next((j for j,v in enumerate(h) if v in names),None)
            asset=col({'asset','program','drug','candidate','compound','product','molecule','drug candidate','development candidate'})
            indication=col({'indication','indications','disease','disease area','therapeutic area'})
            phase=col({'phase','stage','development stage','clinical phase','status'})
            rights=col({'rights','commercial rights','ownership','partner','collaboration','licensee'})
            if None in (asset,indication,phase):continue
            for r in table[i+1:]:
                if len(r)!=len(h):continue
                name,ind,st=r[asset],r[indication],r[phase]
                if not name or not ind or not re.search(r'phase|preclinical|discovery|approved|marketed|commercial|registration|filing',st,re.I):continue
                if CONTROL.search(name) or key(name) in h:continue
                out.append(dict(name=name,indication=ind,stage=st,rights=r[rights] if rights is not None else None))
            break
    return list({(key(r['name']),key(r['indication']),key(r['stage'])):r for r in out}.values())[:250]

def identity_map(x):
    """Only explicit aliases, nonconflicting names and exact observed dose variants.
    A combination is not rewritten as one component. No fuzzy matching."""
    labels=set(); claims=defaultdict(set); primary={}
    for v in x.get('programs',[]):
        n=str(v.get('name') or '').strip()
        if n: labels.add(key(n));primary[key(n)]=n
    for entries in x.get('intervention_details',{}).values():
        for a in entries:
            n=key(a.get('name'))
            if not n:continue
            labels.add(n);primary.setdefault(n,a['name'])
            for alias in a.get('aliases',[]):
                k=key(alias)
                if k and not CONTROL.search(k) and not re.search(r'\+|\band\b|\bwith\b',k):claims[k].add(n)
    for row in x.get('rows',{}).values():
        if isinstance(row[9],list):
            for v in row[9]:
                k=key(v)
                if k:labels.add(k);primary.setdefault(k,v)
    # Do not use an alias that names a different explicit primary. Reciprocal aliases remain separate.
    m={}
    for alias,targets in claims.items():
        if len(targets)==1 and alias not in primary and alias not in labels:
            target=next(iter(targets));m[alias]=primary[target]
    # For observed dose suffixes, only merge if base label exists and no combination.
    for name in labels:
        base=re.sub(r'\s+(?:dose\s*\d+|\d+(?:\.\d+)?\s*(?:mg|mcg|µg|g))$','',name)
        if base!=name and base in labels and not re.search(r'\+|\band\b|\bwith\b',base):m[name]=primary.get(base,base)
    # Explicit otherName links between observed names only if unique and the target has no reciprocal/competing claim.
    for alias,targets in claims.items():
        if len(targets)==1 and alias in labels and alias not in {key(v.get('name')) for v in x.get('programs',[])}:
            t=next(iter(targets))
            if alias!=t and t not in claims and alias not in m and not re.search(r'\+|\band\b|\bwith\b',alias):m[alias]=primary[t]
    return m

def revenue_evidence(x):
    """Original dimensional rows, no summation across overlapping segments.
    Only an explicit AD-named single segment and matching consolidated total yield a reported share."""
    rev=re.compile(r'^(?:Revenues?|SalesRevenueNet|SalesRevenueGoodsNet|RevenueFromContractWithCustomer(?:Excluding|Including)AssessedTax|NetProductRevenues?|ProductRevenues?|ProductSales(?:Net)?)$')
    docs=sorted(x.get('docs',{}).values(),key=lambda d:d.get('end',''),reverse=True)
    output=[];exposure=None
    for d in docs:
        if not valid_url(d.get('url')):continue
        totals=defaultdict(set)
        for r in d.get('rows',[]):
            if len(r)<8 or not rev.fullmatch(r[1]) or not isinstance(r[6],(int,float)) or not math.isfinite(r[6]) or r[6]<0:continue
            if not r[2]:totals[(r[3],r[4],r[5])].add(r[6])
        candidates=[]
        for r in d.get('rows',[]):
            if len(r)<8 or r[0]!='Products & partners' or len(r[2])!=1 or not rev.fullmatch(r[1]) or not isinstance(r[6],(int,float)) or not math.isfinite(r[6]) or r[6]<0:continue
            axis,member=r[2][0]
            if not re.search(r'Product|Drug|Brand|Service',axis,re.I):continue
            if re.fullmatch(r'ProductMember|OtherMember|ProductAndServiceOtherMember',member,re.I):continue
            record=dict(label=member,axis=axis,amount=r[6],currency=r[3],start=r[4],end=r[5],source=d['url'],form=d.get('form'),concept=r[1])
            if record not in output:output.append(record)
            # Only explicit AD aggregate or AD collaboration; product-specific is not total AD revenue.
            if re.search(r'Alzheimer',member,re.I) or re.search(r'LEQEMBI|KISUNLA|DONANEMAB|LECANEMAB',member,re.I):
                den=totals[(r[3],r[4],r[5])]
                if len(den)==1 and next(iter(den))>0 and r[6]<=next(iter(den)):
                    candidates.append(dict(record,denominator=next(iter(den)),share=r[6]/next(iter(den)),scope='Reported AD-related line, not total AD exposure'))
        if exposure is None:
            uniq={(c['label'],c['amount'],c['denominator']):c for c in candidates}
            if len(uniq)==1:exposure=next(iter(uniq.values()))
    return output[:150],exposure

def build_intel(x,official,reviewed,asof):
    mapping=identity_map(x);groups={};typed=0;upcoming=[]
    seedclaims=defaultdict(set)
    for rec in reviewed:
        if valid_url(rec.get('source')) and rec.get('rights')!='Not disclosed' and rec.get('name'):
            for alias in rec.get('aliases',[]):seedclaims[key(alias)].add(rec['name'])
    for k,targets in seedclaims.items():
        if len(targets)==1:mapping[k]=next(iter(targets))
    for tid,row in x.get('rows',{}).items():
        if row[0]!='Lead':continue
        details=x.get('intervention_details',{}).get(tid,[])
        if any(a.get('type') for a in details):typed+=1
        if row[5] not in ACTIVE:continue
        if row[6] and re.fullmatch(r'\d{4}-\d{2}(?:-\d{2})?',str(row[6])) and str(row[6])[:7]>=asof[:7] and any(a.get('type') in THERAPY and 'EXPERIMENTAL' in (a.get('arms') or []) for a in details):
            upcoming.append(dict(nct=tid,date=row[6],title=row[2],area=area(row[3] or [])))

        for a in details:
            if a.get('type') not in THERAPY or 'EXPERIMENTAL' not in (a.get('arms') or []) or CONTROL.search(a.get('name','')):continue
            n=mapping.get(key(a['name']),a['name']);g=groups.setdefault(key(n),dict(name=n,conditions=set(),phases=set(),trials=set()))
            g['conditions'].update(row[3] or []);g['phases'].update(row[4] if isinstance(row[4],list) else [row[4]] if row[4] else []);g['trials'].add(tid)
    registry=[dict(name=g['name'],area=area(g['conditions']),stage=stage(g['phases']),trials=sorted(g['trials']),conditions=sorted(g['conditions']),rights='Unverified') for g in groups.values()]
    reported=[]
    if official and valid_url(official.get('source')):
        for r in official.get('portfolio_rows',[]):
            if not all(r.get(k) for k in ('name','indication','stage')):continue
            reported.append(dict(r,area=area([r['indication']]),source=official['source'],checked_at=official.get('checked_at'),source_status=official.get('status'),rights_status='Company table text; not independently verified'))
    # Source-confirmed assertions are deliberately explicit and date-bounded, not inferred from sponsorship.
    verified=[];seen=set()
    for r in reviewed:
        if not all(r.get(k) for k in ('name','indication','stage','rights','source','date','evidence_note')) or not valid_url(r['source']):continue
        try:
            if dt.date.fromisoformat(r['date'])>dt.date.fromisoformat(asof):continue
        except (ValueError,TypeError):continue
        if r.get('rights')=='Not disclosed':
            reported.append(dict(r,area=area([r['indication']]),checked_at=r['date'],source_status='Dated official disclosure',rights_status='Not disclosed'));continue
        k=(key(r['name']),key(r['indication']))
        if k in seen:continue
        seen.add(k);verified.append(dict(r,area=area([r['indication']])))
    products,exposure=revenue_evidence(x)
    return dict(alias_map=mapping,registry=registry,official=reported,verified=verified,revenue_lines=products,ad_reported_line=exposure,typed_studies=typed,registry_catalysts=sorted(upcoming,key=lambda r:r['date'])[:100],asof=asof)
