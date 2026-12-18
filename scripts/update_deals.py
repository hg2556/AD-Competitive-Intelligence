#!/usr/bin/env python3
"""Screen AD business-development leads; never treat extracted terms as verified deals.
Run: python scripts/update_deals.py. Optional SEC_EMAIL enables recent filing text retrieval.
"""
import hashlib
import html
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if ROOT.name == 'scripts':
    ROOT = ROOT.parent
DATA = ROOT / 'data'
NOW = datetime.now(timezone.utc)
STAMP = NOW.isoformat()
PATTERNS = {
    'Potential acquisition': r'\b(?:acquir(?:e[sd]?|ing)|acquisition|merger|takeover)\b',
    'Potential licensing / option': r'\b(?:licen[cs](?:e|es|ed|ing)|option agreement|option to license)\b',
    'Potential collaboration': r'\b(?:co-development|collaboration agreement|strategic partnership|profit.sharing)\b',
    'Potential financing / investment': r'\b(?:series [A-F]|financing round|private placement|strategic investment|venture financing|equity investment)\b',
    'Potential IPO': r'\b(?:initial public offering|IPO)\b',
}
AD = re.compile(r'\balzheimer[\w’\']*\b|\b(?:lecanemab|donanemab|remternetug|trontinemab|diranersen|sabirnetug|VG-3927|ALIA-1758|ACI-24\.060)\b', re.I)
MONEY = re.compile(r'(?:(?:US\$|\$|€|£|USD\s+|EUR\s+|GBP\s+)\s*\d[\d,.]*(?:\s*(?:billion|million|bn|mn|per share))?)', re.I)
STAGE = re.compile(r'\b(?:preclinical|IND.enabling|phase\s*(?:[1234](?:[ab])?(?:\s*/\s*[1234])?|I{1,3}|IV)|regulatory review)\b', re.I)

def load(name, default=None):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else (default or {})

def save(name, obj):
    p = DATA / name
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(p)

def clean(s):
    s = re.sub(r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>', ' ', s, flags=re.I|re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()

def program_aliases():
    p = ROOT / 'index.html'
    if not p.exists(): return []
    m = re.search(r'<script[^>]*id="dataset"[^>]*>(.*?)</script>', p.read_text(), re.S)
    if not m: return []
    sheet = json.loads(m.group(1))['AD Pipeline']
    result = []
    for row in sheet['rows']:
        r = dict(zip(sheet['headers'], row)); name = str(r.get('Candidate / asset') or '')
        aliases = [re.sub(r'\([^)]*\)', '', name).strip(), *re.findall(r'\(([^)]*)\)', name)]
        for a in aliases:
            if len(a.strip()) >= 5 and a.lower() not in {'unknown', 'placebo', 'not disclosed'}:
                result.append((re.compile(r'(?<!\w)'+re.escape(a.strip())+r'(?!\w)', re.I), r.get('Program ID'), name))
    return result

def screen(text, source, company, date, kind, aliases):
    cats = [k for k,v in PATTERNS.items() if re.search(v,text,re.I)]
    if not cats: return None
    matched = {(pid,name) for rx,pid,name in aliases if rx.search(text)}
    if not AD.search(text) and not matched: return None
    # Keep short evidence excerpts around transaction words; not confirmed deal terms.
    snippets = []
    for pattern in PATTERNS.values():
        for m in list(re.finditer(pattern,text,re.I))[:2]:
            snippets.append(text[max(0,m.start()-110):m.end()+170])
    nearby = ' '.join(snippets)
    return dict(id=hashlib.sha256(source.encode()).hexdigest()[:24],
                company=company, title=text[:250] if kind!='SEC filing' else 'SEC filing — potential AD transaction',
                date=date, source=source, source_type=kind, categories=cats,
                possible_programs=[{'program_id':p,'candidate':n} for p,n in sorted(matched,key=str)],
                amount_mentions=list(dict.fromkeys(MONEY.findall(nearby)))[:15],
                stage_mentions=list(dict.fromkeys(STAGE.findall(nearby)))[:15],
                evidence_excerpt=nearby[:1000], review_status='Pending review',
                verified_deal_value=None, verified_stage_at_deal=None,
                first_detected=STAMP, method='Keyword screening; amounts and stages are unassigned mentions')

def main():
    DATA.mkdir(exist_ok=True)
    old = load('deal_intelligence.json'); records={r['id']:r for r in old.get('records',[])}
    seen=set(old.get('screened_sec_sources',[])); aliases=program_aliases(); errors=[]; added=0
    def add(r):
        nonlocal added
        if r and r['id'] not in records:
            records[r['id']]=r; added+=1
    news=load('company_news.json'); sec=load('sec_filings.json')
    for a in news.get('articles',[]):
        if a.get('source') and a.get('title'):
            add(screen(clean(a['title']), a['source'], a.get('company'), a.get('published'), a.get('source_type') or 'Company announcement',aliases))
    email=os.getenv('SEC_EMAIL','').strip(); attempted=0; successful=0
    cutoff=(NOW-timedelta(days=90)).date().isoformat()
    if email:
        for f in sorted(sec.get('filings',[]),key=lambda x:x.get('date') or '',reverse=True):
            url=f.get('source','')
            if attempted>=30: break
            if not url.startswith('https://www.sec.gov/Archives/') or url in seen or (f.get('date') or '')<cutoff or f.get('form') not in ('8-K','6-K','S-1','S-1/A'): continue
            attempted+=1
            try:
                time.sleep(.5)
                req=urllib.request.Request(url,headers={'User-Agent':f'ADIntelligencePlatform {email}','Accept':'text/html'})
                with urllib.request.urlopen(req,timeout=35) as resp:
                    raw=resp.read(4_000_001)
                if len(raw)>4_000_000: raise ValueError('Filing exceeds size limit; manual review needed')
                text=clean(raw.decode('utf-8',errors='replace'))
                if not text: raise ValueError('Empty filing')
                add(screen(text,url,f.get('company'),f.get('date'),'SEC filing',aliases))
                seen.add(url); successful+=1
            except Exception as e:
                errors.append({'source':url,'error':str(e)})
    save('deal_intelligence.json',dict(last_updated=STAMP,total_records=len(records),new_records=added,
         records=sorted(records.values(),key=lambda r:r.get('first_detected',''),reverse=True),
         screened_sec_sources=sorted(seen),source_health={'company_news_available':(DATA/'company_news.json').exists(),
         'sec_filings_available':(DATA/'sec_filings.json').exists(),'sec_fetch_enabled':bool(email),
         'sec_attempted':attempted,'sec_successful':successful,'errors':errors},
         limitations='Company headlines and selected recent SEC primary documents only; not complete deal coverage. No exhibit retrieval. Review all amounts, dates, counterparties, AD relevance and stage at transaction before publication.'))
    print(f'Deal leads: {len(records)} total; {added} new; SEC fetches {successful}/{attempted}')

if __name__=='__main__': main()
