"""Regression checks for comparable observations, missing data, and signed bars."""
import shutil, subprocess, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
@unittest.skipUnless(shutil.which('node'),'Node not installed')
class CompanyComparison(unittest.TestCase):
    def test_comparison_rules(self):
        s=(ROOT/'equity/view.html').read_text()
        timeline=s[s.index('const tlDate='):s.index('function mountTimeline')]
        comp=s[s.index('const cmpMetrics='):s.index('function updateComparison')]
        fixture=r"""
const assert=require('node:assert/strict'),fmt=String,esc=String,link=()=>'',companyURL=n=>'?company='+encodeURIComponent(n),studies=x=>Object.entries(x.rows||{}),facts=x=>x.testFacts||[],list=x=>x||'',pretty=x=>x,count=()=>[];
const x={rows:{},programs:[],facts:{},testFacts:[['Consolidated','NetIncomeLoss',[],'USD','2026-07-01','2026-09-30',-3000000,null,'10-Q','source'],['Consolidated','NetIncomeLoss',[],'USD','2025-01-01','2025-12-31',4000000,null,'10-K','source'],['Consolidated','NetIncomeLoss',[],'USD','2026-01-01','2026-09-30',9000000,null,'10-Q','source'],['Consolidated','Revenues',[],'EUR','2026-07-01','2026-09-30',5500000,null,'10-Q','source']], cap:{cap:200,date:'2026-09-30'}};
assert.equal(cmpSeries(x,'net','quarter')[0].value,-3);
assert.equal(cmpSeries(x,'net','annual')[0].value,4);
assert.equal(cmpSeries(x,'revenue','quarter').length,0);
assert.equal(cmpSeries(x,'cap','annual')[0].value,200);
assert.equal(cmpSeries(null,'net','annual').length,0);
const bars=cmpBars([{name:'A',point:{value:-2}},{name:'B',point:{value:4}},{name:'C'}],'USD m');
assert(bars.includes('cmp-zero')&&bars.includes('Not available')&&bars.includes('$-2m'));
"""
        p=subprocess.run(['node','-'],input=timeline+comp+fixture,text=True,capture_output=True)
        self.assertEqual(p.returncode,0,p.stderr)
if __name__=='__main__':unittest.main()
