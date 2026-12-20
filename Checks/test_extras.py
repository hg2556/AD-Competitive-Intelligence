from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from atlas_extras import segments,quote,TODAY
day='2025-12-31'
issuer=dict(facts=[dict(period='annual',date=day,v=dict(Revenues=[10]))])
r=dict(period='FY',date=day,reportedCurrency='USD',data={'A':4e6,'B':6e6})
assert segments([r],issuer)['items']==dict(A=4,B=6)
for bad in [dict(data={'C':1e6}),dict(reportedCurrency='EUR'),dict(date='2023-12-31'),dict(period='Q4')]:
    assert not segments([{**r,**bad}],issuer)
assert quote([dict(date=TODAY.isoformat(),price=10)])[-1]==10
assert not quote([dict(date='2000-01-01',price=11),dict(date=TODAY.isoformat(),price=-1)])
print('Quote and segmentation checks passed')
