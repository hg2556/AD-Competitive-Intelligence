from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from master_build import effect,unique,amount,pattern
from master_sources import europe,headlines
class Master(unittest.TestCase):
    def test_interval(self):
        a=dict(ciLowerLimit='-1',paramValue='0',ciUpperLimit='1',ciPctValue='95',ciNumSides='TWO_SIDED')
        self.assertEqual(effect(a),[-1,0,1])
        for k,v in [('ciLowerLimit','2'),('paramValue','nan'),('ciPctValue','90'),('ciNumSides','ONE_SIDED')]:
            self.assertIsNone(effect(dict(a,**{k:v})))
    def test_duplicates(self):
        with self.assertRaises(ValueError):unique([1,1],lambda n:n)
    def test_money(self):
        self.assertEqual(amount('Up to $1.4B'),1400)
        self.assertIsNone(amount('Not disclosed'))
    def test_asset(self):
        self.assertFalse(pattern('VY7523').search('VY75230'))
        self.assertTrue(pattern('VY7523').search('Voyager VY7523'))
    def test_registry(self):
        self.assertEqual(list(europe('EudraCT Number:</span>Full Title:</span> Study</td><a href="/ctr-search/trial/2001-000000-01/DE">'))[0]['id'],'2001-000000-01')
    def test_feed(self):
        data='<rss><channel><item><title>Alzheimer news</title><link>https://example.org</link><pubDate>Mon, 01 Jan 2024 00:00:00 GMT</pubDate></item></channel></rss>'
        self.assertEqual(len(list(headlines(data,'Company'))),1)
        self.assertFalse(list(headlines(data.replace('Alzheimer','Business'),'Company')))
