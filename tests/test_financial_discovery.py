import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import update_financials as f
def identity(name='Voyager Therapeutics',ticker='',origin='monitored'):
    return dict(company=name,tickers=[ticker] if ticker else [],origins=[origin],parent='',classification='',listing='')
idx={'0':dict(cik_str=1640266,ticker='VYGR',title='Voyager Therapeutics, Inc.'),'1':dict(cik_str=4,ticker='ZZ',title='Other Pharmaceuticals Inc.')}
class TestDiscovery(unittest.TestCase):
    def test_voyager(self):
        p=f.resolve([identity(),identity('Voyager Pharmaceutical Corporation')],idx)
        self.assertEqual(p[0]['cik'],'1640266')
        self.assertNotIn('cik',p[1])
    def test_conflicts(self):
        for p in [identity(ticker='ZZ'),identity('Other Pharmaceuticals',origin='registry'),dict(identity('Other Pharmaceuticals'),parent='Parent')]:
            self.assertEqual(f.resolve([p],idx)[0]['status'],'review')
    def test_ambiguous(self):
        more={**idx,'2':dict(cik_str=5,ticker='MO',title='Other Pharmaceuticals Ltd.')}
        self.assertEqual(f.resolve([identity('Other Pharmaceuticals')],more)[0]['status'],'review')
    def test_stale(self):
        self.assertFalse(f.aligned({},[{'end':'2001-01-01'}])[0])
    def test_failed(self):
        r=f.collect(f.resolve([identity()],idx)[0],lambda u:{'cik':'4'},{'reported_facts':{'old':1}})
        self.assertEqual((r['reported_facts'],r['prior_snapshot']),({},{'old':1}))
    def test_ambiguous_facts(self):
        x=dict(end='2025-12-31',filed='2026-02-02',val=1)
        self.assertIsNone(f.choose([x,dict(x,val=2)],'instant'))
    def test_period(self):
        x=dict(end='2025-09-30',filed='2025-11-02',val=1,start='2025-01-01')
        self.assertIsNone(f.choose([x],'quarter'))
        self.assertEqual(f.choose([x],'ytd')['val'],1)
