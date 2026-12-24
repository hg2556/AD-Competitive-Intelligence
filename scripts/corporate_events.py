"""Shared SEC filing projection. Facts and inference stay distinct; originals are retained."""
import re
from collections import defaultdict

ITEMS={'1.01':'Material agreement','1.02':'Agreement termination','2.01':'Acquisition or disposition','2.02':'Financial results','2.03':'Financial obligation','2.04':'Debt acceleration','2.05':'Exit or disposal costs','2.06':'Material impairment','3.01':'Listing compliance','3.02':'Unregistered equity sales','4.01':'Auditor change','5.02':'Leadership or compensation change','5.03':'Charter or bylaws change','7.01':'Regulation FD disclosure','8.01':'Other events','9.01':'Exhibits'}
FORMS={'10-Q':'Quarterly report','10-K':'Annual report','20-F':'Annual report','6-K':'Foreign issuer report','8-K':'Current report'}
QUESTIONS={'2.02':'Update revenue, operating cash use and balance-sheet inputs for the reported period.',
'2.05':'Review one-time costs, recurring spending and post-restructuring cash runway.',
'2.03':'Update debt obligations, maturities and liquidity assumptions.',
'3.01':'Check listing compliance deadlines and financing implications.',
'3.02':'Review share count, proceeds and potential dilution.',
'5.02':'Assess management continuity; no financial impact is assumed.',
'1.01':'Check contractual economics, obligations and rights.',
'2.01':'Review transaction price, closing conditions and consolidation scope.'}
# Exact accession and primary document anchors. These are source notes, not automatic program approvals.
NOTES={
'0001628280-26-068425':dict(title='Acumen: Sabirnetug Phase 2 ALTITUDE-AD missed its primary endpoint', event_day='2026-10-30',category='Clinical outcome',summary='The Phase 2 trial did not demonstrate the required clinical benefit on its primary iADRS endpoint; the company stated it planned to cease development of sabirnetug.',implication='Reassess the asset-specific probability of success and AD revenue assumptions. Plaque reduction does not establish clinical efficacy. Do not extrapolate this outcome to other antibodies.',status_signal='Company-reported plan to cease sabirnetug development; reconcile separately with registry and authorized program review.',asset='sabirnetug',related_accessions=['0001628280-26-070987'],source='https://www.sec.gov/Archives/edgar/data/1576885/000162828026068425/abos-20261030xexx991.htm'),
'0001628280-26-070987':dict(title='Acumen: Workforce reduction, restructuring costs and debt payoff',event_day='2026-11-01',category='Corporate restructuring',summary='The board approved a workforce reduction on November 1; approximately 52 employees (about 90%) were affected. The company estimated restructuring charges of $7.75 million and reported a November 5 loan payoff of approximately $23.3 million.',implication='Model the one-time costs and debt repayment separately from recurring cash burn. Reassess the remaining pipeline and strategic options; the filing is not a second trial failure. Do not treat September cash as current liquidity.',related_accessions=['0001628280-26-068425'],source='https://www.sec.gov/Archives/edgar/data/1576885/000162828026070987/abos-20261101.htm')}
def accession(url):
    m=re.search(r'/edgar/data/\d+/(\d{18})/',str(url or ''),re.I)
    return m[1][:10]+'-'+m[1][10:12]+'-'+m[1][12:] if m else ''
def item_codes(value):
    return sorted(set(re.findall(r'\b[1-9]\.\d{2}\b',str(value or ''))))
def title_from_text(value):
    # Headline is present only when extracted as such, not a middle-of-sentence hit.
    s=' '.join(str(value or '').split())
    return s if 20<=len(s)<=240 and s[0].isupper() and not s.endswith(('…','...')) else ''
def classify(f, detail, company):
    acc=f.get('accession') or accession(f.get('source'))
    codes=item_codes(detail.get('items') or f.get('items'))
    form=f.get('form','SEC filing')
    topics=[ITEMS.get(i,'Item '+i) for i in codes if i!='9.01']
    headline=title_from_text(detail.get('headline'))
    title=company+' · '+(headline or ('; '.join(topics) if topics else FORMS.get(form,form)))+' ('+form+')'
    note=NOTES.get(acc)
    # Exact document path protects against a mismatched accession.
    if note and accession(note['source'])==acc and accession(f.get('source'))==acc and company=='Acumen Pharmaceuticals':
        return dict(title=note['title'],date=f['date'],company=company,form=form,accession=acc,items=codes,category=note['category'],summary=note['summary'],implication=note['implication'],status_signal=note.get('status_signal',''),event_day=note['event_day'],related_accessions=note['related_accessions'],source=f['source'],detail_source=note['source'],asset=note.get('asset',''),evidence_state='Source-specific evidence note; not an authorized program review',review_status='Source note available')
    return dict(title=title,date=f['date'],company=company,form=form,accession=acc,items=codes,category=topics[0] if topics else FORMS.get(form,form),summary='Item metadata: '+', '.join(topics)+'. Full outcome not established.' if topics else 'Filing indexed; contents not established.',implication=' '.join(QUESTIONS[i] for i in codes if i in QUESTIONS) or 'Read the original filing before changing clinical or valuation assumptions.',status_signal='',event_day=detail.get('event_day',''),related_accessions=[],source=f['source'],detail_source=detail.get('link') or f['source'],asset='',headline=headline,evidence_state='Headline and item metadata; contents require review' if headline else 'Item metadata only; contents require review',review_status='Pending review')
def project(raw, finance, evidence, canonical):
    details={r['accession']:dict(r) for r in evidence if r.get('accession')}
    financial=defaultdict(list)
    for firm in finance:
        for k,v in firm.get('reported_facts',{}).items():
            if k in ('CashAndCashEquivalentsAtCarryingValue','ShortTermInvestments','Revenue','Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','NetCashProvidedByUsedInOperatingActivities','NetIncomeLoss','ResearchAndDevelopmentExpense','ShortTermBorrowings','LongTermDebt') and v.get('accn') and v.get('filing_url') and isinstance(v.get('val'),(int,float)):
                financial[v['accn']].append(dict(concept=k,value=v['val'],unit=v.get('unit'),start=v.get('start'),end=v.get('end'),source=v['filing_url']))
        for f in firm.get('current_reports',[]):
            if f.get('accession'):
                details[f['accession']]={**f,**details.get(f['accession'],{})}
    by={}
    for f in raw:
        if not f.get('source') or not f.get('date'):continue
        acc=f.get('accession') or accession(f['source'])
        if not acc:continue
        row=classify(f,details.get(acc,{}),canonical(f['company']))
        row['reported_facts']=financial.get(acc,[])
        by[acc]=row
    return sorted(by.values(),key=lambda r:(r['date'],r['accession']),reverse=True)
