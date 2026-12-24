"""Test the existing-profile timeline projection without network or browser."""
import shutil
import subprocess
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which("node"), "Node not installed")
class CompanyTimelineTest(unittest.TestCase):
    def test_projection_and_financial_periods(self):
        template = (ROOT / "equity/view.html").read_text()
        code = template.split("// One company chronology", 1)[1].split("function mountTimeline", 1)[0]
        code = code[code.index("const tlCategories"):]
        fixture = r"""
const assert=require('node:assert/strict'),fmt=v=>String(v),studies=x=>Object.entries(x.rows||{}),facts=x=>x.testFacts||[],list=x=>Array.isArray(x)?x.join(', '):x||'',pretty=x=>x;
const x={events:[{id:'a',date:'2026-10-30',title:'Trial outcome',category:'Clinical outcome',kind:'Company',filings:[{accession:'A'}],sources:[{url:'https://example.org/a'}]},{id:'b',date:'2026-11-05',title:'Corporate restructuring and debt payoff',category:'Corporate restructuring',kind:'Financial',sources:[]}],filing_register:[{accession:'A',date:'2026-10-30',title:'Duplicate'}],rows:{},calendar:[],cap:{cap:160.5,date:'2026-09-30'},testFacts:[
['Consolidated','ResearchAndDevelopmentExpense',[],'USD','2025-01-01','2025-12-31',100,null,'10-K','https://example.org/annual'],
['Consolidated','ResearchAndDevelopmentExpense',[],'USD','2026-07-01','2026-09-30',20,['2025-07-01','2025-09-30',22],'10-Q','https://example.org/quarter'],
['Consolidated','ResearchAndDevelopmentExpense',[],'USD','2026-01-01','2026-09-30',70,null,'10-Q','https://example.org/ytd'],
['Consolidated','CashAndCashEquivalentsAtCarryingValue',[],'USD','','2026-09-30',50,null,'10-Q','https://example.org/cash']
]};
const result=tlCollect(x);assert.equal(result.length,3);assert(!result.some(r=>r.title==='Duplicate'));assert(result.find(r=>r.key==='event:b').tags.includes('Financial'));assert(result.find(r=>r.key==='event:b').tags.includes('Corporate'));assert(result.find(r=>r.key==='event:a').tags.includes('Clinical'));
assert.deepEqual(tlSeries(x,'rd','quarter').map(v=>v.value),[22,20]);assert.deepEqual(tlSeries(x,'rd','annual').map(v=>v.value),[100]);assert.deepEqual(tlSeries(x,'cash','quarter').map(v=>v.value),[50]);assert.equal(tlSeries(x,'cap','quarter').length,1);assert.equal(tlSeries(x,'price','quarter').length,0);assert.equal(tlSeries(x,'revenue','quarter').length,0);
"""
        proc = subprocess.run(["node", "-"], input=code + fixture, text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
if __name__ == "__main__":
    unittest.main()
