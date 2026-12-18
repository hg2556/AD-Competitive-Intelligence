"""Fail publication on data loss, malformed navigation or incorrect result ordering."""
from ad_common import ROOT,DATA,drugs
import json,re,subprocess

def require(ok,problem):
    if not ok:raise ValueError(problem)
def main():
    h=(ROOT/'index.html').read_text()
    d=json.loads((DATA/'platform.json').read_text())
    require(len(d['queue'])==len(drugs())>0,'Review coverage mismatch')
    require(len({r['id'] for r in d['queue']})==len(d['queue']),'Repeated program IDs')
    require(h.count('/* AD-UPGRADE-START */')==1 and 'data/company_profiles.html' in h,'Missing app integration')
    require((DATA/'company_profiles.html').stat().st_size>10000,'Empty explorer')
    health=d['health']
    require(0<=health['retrieved']<=health['configured']<=health['monitored'] and health['monitored']>0,'Inconsistent coverage counts')
    src=h[h.index('function adSortDate('):h.index('function pfIndex()')]+h[h.index('function pfSearchMatches('):h.index('function pfSearchDraw(')]
    js=src+"""
const pfNorm=x=>String(x).toLowerCase();
let rows=[['Voya',null],['Voya alpha','2025-03-01'],['Voyager beta','2025-11-01'],['Voyager trial','2025-12-14']].map(([title,dt],i)=>({title,when:adSortDate(dt),type:i===3?'Trial':'Intelligence'}));
for(let kind of ['','Intelligence']){
 let names=pfSearchMatches('voya',kind,rows).map(x=>x.title);
 if(names.at(-1)!=='Voya'||names[0]!== (kind?'Voyager beta':'Voyager trial'))throw Error('Newest-first search failed');
}
if(adSortDate('2025-02-30')||adSortDate('2099-01-01'))throw Error('Invalid date ranking');
"""
    subprocess.run(['node','-'],input=js,text=True,check=True)
    for item in re.findall(r'<script>(.*?)</script>',h,re.S):
        subprocess.run(['node','--check','-'],input=item,text=True,check=True)
    print('Release checks passed. Optional source outcomes:',health['jobs'])
    for task,result in health['jobs'].items():
        if result!='success':print('::warning::Partial refresh for '+task+' ('+result+')')
if __name__=='__main__':main()
