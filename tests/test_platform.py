import unittest,sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_platform import catalysts,exposure,fingerprint
from search_order import patch

class Platform(unittest.TestCase):
 def test_news(self):
    a=dict(company='A',title='Update!',published='2025-02-10',source='https://a.test/a')
    self.assertEqual(fingerprint(a),fingerprint(dict(a,source='https://a.test/b')))
    self.assertNotEqual(fingerprint(a),fingerprint(dict(a,company='B')))
    self.assertNotEqual(fingerprint(a),fingerprint(dict(a,published='2025-02-11')))
 def test_calendar(self):
    def event(d,kind='ESTIMATED'):
        return dict(primary_completion=dict(date=d,type=kind),status='RECRUITING',nct_id='NCT00000001')
    self.assertEqual(len(catalysts([event('2026-01'),event('2026-01-01'),event('2026-02','ACTUAL')],[],date(2026,1,15))),1)
 def test_cash(self):
    base=dict(end='2025-12-31',val=240,accn='k')
    flow=dict(base,start='2025-01-01',val=-120)
    d={'balance_sheet':{'facts':{'CashAndCashEquivalentsAtCarryingValue':base}},'annual':{'facts':{'NetCashProvidedByUsedInOperatingActivities':flow}}}
    self.assertAlmostEqual(exposure(base['end'],d)['months'],24,delta=.1)
    flow['accn']='q'
    self.assertIsNone(exposure(base['end'],d))
    flow.update(accn='k',val=0)
    self.assertIsNone(exposure(base['end'],d))
 def test_search_patch(self):
    h=(Path(__file__).resolve().parents[1]/'index.html').read_text()
    self.assertEqual(patch(h),patch(patch(h)))
