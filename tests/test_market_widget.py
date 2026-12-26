import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from market_listing import exchange_index,match,choose_listing,key,INDEX

class TestMarketListing(unittest.TestCase):
    def setUp(self):
        self.p={'ticker':'ABOS','firm':{'finance':{'cik':'0001576885'}}}
        self.seeds={key(r['cik'],r['ticker']):r for r in json.loads((ROOT/'config/market_widget_reference.json').read_text())}
        self.k=('1576885','ABOS')
        self.today='2026-12-25'
    def test_exact_match(self):
        i=exchange_index({'fields':['ticker','exchange','name','cik'],'data':[['ABOS','Nasdaq','Acumen',1576885],['ABOS','NYSE','Another issuer',123]]})
        r=match(i,*self.k,self.today);self.assertEqual(r['exchange'],'NASDAQ')
        self.assertEqual(choose_listing(self.p,{self.k:r},self.seeds,self.today),r)
    def test_conflict_and_negative_supersede_seed(self):
        i=exchange_index({'fields':['ticker','exchange','cik'],'data':[['ABOS','Nasdaq',1576885],['ABOS','NYSE',1576885]]})
        r=match(i,*self.k,self.today);self.assertIsNone(r['exchange'])
        self.assertIsNone(choose_listing(self.p,{self.k:r},self.seeds,self.today))
        self.assertIsNone(choose_listing(self.p,{self.k:match({},*self.k,self.today)},self.seeds,self.today))
    def test_seed_and_expiry(self):
        self.assertEqual(choose_listing(self.p,{},self.seeds,self.today)['exchange'],'NASDAQ')
        self.assertIsNone(choose_listing(self.p,{},self.seeds,'2027-05-01'))
        self.assertIsNone(choose_listing(self.p,{},self.seeds,'2026-01-01'))
    def test_identity_guard(self):
        self.p['firm']['finance']['cik']='123'
        self.assertIsNone(choose_listing(self.p,{},self.seeds,self.today))
    def test_malformed(self):
        with self.assertRaises(ValueError):exchange_index({'fields':['cik','ticker','exchange'],'data':[]})
        with self.assertRaises(ValueError):exchange_index({'fields':['cik','ticker','exchange'],'data':[[1,'ABOS']]})
    def test_widget_boundary(self):
        h=(ROOT/'equity/view.html').read_text()
        self.assertIn("allow-scripts allow-popups allow-popups-to-escape-sandbox",h)
        self.assertNotIn('allow-same-origin',h[h.index('function mountMarketWidget'):h.index('function mountPriceHistory')])
        self.assertIn('Atlas does not receive its prices',h)
        self.assertIn('Financial Modeling Prep',h)
        self.assertIn('phCSV',h)
        self.assertIn('equity/market-chart.html',(ROOT/'scripts/shell.py').read_text())
if __name__=='__main__':unittest.main()
