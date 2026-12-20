"""Build private-input-free research data from the Atlas public snapshot."""
import json,shutil,math
from pathlib import Path
def build(site):
    out=site/'research'
    out.mkdir()
    for f in ['economics.js','research.js','research.html']:
        shutil.copy(Path('scripts')/f,out/('index.html' if f.endswith('html') else f))
    def data(name):return json.loads(Path('data',name+'.json').read_text())
    issuers=[]
    for r in data('company_financials')['records']:
        rows=[];warnings=list(r.get('warnings') or [])
        for h in r.get('history',[]):
            for period,facts in h['periods'].items():
                if period not in ['instant','annual','quarter','ytd']:continue
                values={}
                for k,f in facts.items():
                    if not isinstance(f,dict) or f.get('unit')!='USD' or h['end']!=f.get('end') or not isinstance(f.get('val'),(int,float)) or not math.isfinite(f['val']):
                        warnings.append('Omitted invalid or non-USD fact '+k);continue
                    values[k]=[f['val']/1e6,f.get('filing_url') or r.get('source'),f.get('duration_days'),f.get('start')]
                if values:rows.append(dict(date=h['end'],period=period,v=values))
        issuers.append(dict(company=r['company'],ticker=r.get('ticker'),facts=sorted(rows,key=lambda x:x['date'],reverse=True),warnings=list(dict.fromkeys(map(str,warnings))),source=r.get('source')))
    filings={r['accession']:r for r in data('sec_filings')['filings'] if r.get('accession')}
    for issuer in data('company_financials')['records']:
        for f in (issuer.get('filings') or [])+(issuer.get('current_reports') or []):
            accession=f.get('accn') or f.get('accession')
            if not accession:continue
            record=dict(company=issuer['company'],ticker=issuer.get('ticker'),form=f.get('form'),date=f.get('filed') or f.get('date'),source=f.get('url') or f.get('source'),items=f.get('items'),accession=accession)
            if accession not in filings or filings[accession].get('ticker')==issuer.get('ticker'):
                filings[accession]={**filings.get(accession,{}),**{k:v for k,v in record.items() if v}}
    for r in data('filing_evidence')['records']:
        if r.get('accession') in filings and r.get('excerpt'):filings[r['accession']]['excerpt']=r['excerpt'][:420]
    if not issuers:raise ValueError('Empty financial input')
    from atlas_extras import expand,diagnostics
    directory=expand(issuers)
    diagnostics()
    data_ownership=json.loads(Path('config/ownership_evidence.json').read_text())
    (out/'facts.json').write_text(json.dumps(dict(ownership=data_ownership,directory=directory,issuers=issuers,filings=list(filings.values())),allow_nan=False,ensure_ascii=False))
