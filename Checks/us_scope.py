import json
from pathlib import Path
base=Path('site/equity')
read=lambda f:json.loads((base/f).read_text())
directory=read('directory.json')['companies']; scope=read('scope.json')['companies']
assert set(scope)==set(directory)
listed=[]
for n,row in scope.items():
    x=read(directory[n]+'.json')
    assert bool(x.get('ad_context'))==(row['tier']=='US listed')
    if row['tier']!='US listed':continue
    z=x['market_listing']
    assert row['exchange'] in ('NASDAQ','NYSE') and z['ticker']==x['ticker'] and str(int(x['firm']['finance']['cik']))==z['cik']
    assert not row['parent']
    listed.append(n)
assert listed,'No recent listings. Check SEC retrieval and dates.'
print(len(listed),'US matches in',len(scope),'profiles')
