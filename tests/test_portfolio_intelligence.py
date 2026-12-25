"""Test source parsing, identity, financial scope and gated publication semantics."""
import json,sys, unittest, subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'equity'))
from portfolio import pipeline_rows,identity_map,revenue_evidence,build_intel
class TestPortfolioIntel(unittest.TestCase):
 def test_pipeline_strict_columns(self):
    h='<table><tr><th>Asset</th><th>Indication</th><th>Stage</th><th>Rights</th></tr><tr><td>Example A</td><td>Breast cancer</td><td>Phase 2</td><td>Co-development</td></tr><tr><td>Example B</td><td>Cancer</td><td>Unknown</td><td>None</td></tr></table>'
    self.assertEqual(pipeline_rows(h),[dict(name='Example A',indication='Breast cancer',stage='Phase 2',rights='Co-development')])
    self.assertEqual(pipeline_rows('<table><tr><td>Example</td><td>Phase 3</td></tr></table>'),[])
 def test_dose_alias_and_combo(self):
    r=lambda names:['Lead','X','T',['Cancer'],['PHASE2'],'RECRUITING','2027-01-01','2026-10-01',[],names]
    x=dict(rows={'a':r(['Example','Example Dose 1','Example + Y','Example Brand'])},intervention_details={'a':[{'name':'Example','type':'DRUG','arms':['EXPERIMENTAL'],'aliases':['Example Brand']}]})
    m=identity_map(x);self.assertEqual(m['example dose 1'],'Example');self.assertEqual(m['example brand'],'Example');self.assertNotIn('example + y',m)
 def test_scoped_revenue(self):
    total=['Consolidated','Revenues',[],'USD','2026-01-01','2026-03-31',100,None]
    ad=['Products & partners','Revenues',[['ProductOrServiceAxis','AlzheimersCollaborationMember']],'USD','2026-01-01','2026-03-31',20,None]
    x={'docs':{'10-Q':{'url':'https://www.sec.gov/report','end':'2026-03-31','form':'10-Q','rows':[total,ad]}}}
    rows,e=revenue_evidence(x);self.assertEqual(e['share'],.2);self.assertIn('not total',e['scope']);self.assertEqual(len(rows),1)
    x['docs']['10-Q']['rows'].append([*total[:6],110,None]);self.assertIsNone(revenue_evidence(x)[1])
 def test_registry_not_ownership(self):
    x={'rows':{'NCT00000001':['Lead','X','A study',['Cancer'],['PHASE2'],'RECRUITING','2027-01-01','2026-10-01',[],['A','B']]},'intervention_details':{'NCT00000001':[{'name':'A','type':'DRUG','arms':['EXPERIMENTAL']},{'name':'B','type':'DRUG','arms':['ACTIVE_COMPARATOR']}]}}
    o=build_intel(x,None,[],'2026-12-25');self.assertEqual(len(o['registry']),1);self.assertEqual(o['registry'][0]['rights'],'Unverified');self.assertEqual(o['verified'],[]);self.assertEqual(len(o['registry_catalysts']),1)
 def test_official_only_not_verified(self):
    o=build_intel({},dict(source='https://example.com',portfolio_rows=[dict(name='X',indication='Cancer',stage='Phase 2',rights='Partner')]),[],'2026-12-25')
    self.assertEqual(len(o['official']),1);self.assertEqual(o['verified'],[])
 @unittest.skipUnless(shutil.which('node'),'Node not installed')
 def test_chart_deduplication(self):
    s=(ROOT/'equity/view.html').read_text();code=s[s.index('function portfolioStage'):s.index('function mountPortfolioIntel')]
    p=subprocess.run(['node','-'],input=code+"""
const assert=require('node:assert/strict');
const r=portfolioChartRows([{name:'A',area:'Oncology',stage:'Phase 2'},{name:'A',area:'Oncology',stage:'Phase 3'},{name:'B',area:'Metabolic',stage:'Approved'},{name:'C',area:'Metabolic',stage:'Phase 1'}]);
assert.deepEqual(r,[{area:'Metabolic',early:1,late:0},{area:'Oncology',early:0,late:1}]);assert.equal(portfolioChartRows([]).length,0);
""",text=True,capture_output=True);self.assertEqual(p.returncode,0,p.stderr)
if __name__=='__main__':unittest.main()
