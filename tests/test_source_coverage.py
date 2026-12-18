import unittest, tempfile, sys, json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import source_coverage as sc
class TestSourceCoverage(unittest.TestCase):
 def test_links(self):
    rows=sc.links(b'<link type="application/rss+xml" href="/feed"><a href="/p">Pipeline</a><a href="https://ir.example.org/news">News</a><a href="javascript:bad">News</a>','https://example.org/')
    self.assertEqual([r['same_host'] for r in rows],[True,True,False])
 def test_cycle(self):
    with tempfile.TemporaryDirectory() as td,patch.object(sc,'ROOT',Path(td)),patch.object(sc,'D',Path(td)/'data'):
        sc.D.mkdir();(sc.ROOT/'config').mkdir()
        def config(name,obj):(sc.ROOT/'config'/name).write_text(json.dumps(obj))
        config('company_sources.json',[{'company':'X'},{'company':'Y','canonical_company':'X'}])
        config('source_discovery.json',{'aliases':{},'homepages':{'X':'https://example.org/'},'sources':{},'reviews':[],'website_lookups_per_run':0})
        sc.save('company_universe.json',{'records':[{'company':'X'},{'company':'Z'}]})
        with patch.object(sc,'inspect',return_value={'status':'checked','links':sc.links(b'<a href="/drugs">Pipeline</a><a href="https://ir.example.org/">Investors</a>','https://example.org/')}):sc.prepare(False)
        c=sc.read('data/source_directory.json')['records']
        self.assertEqual(len(c),1);self.assertEqual(c[0]['pipeline_url'],'https://example.org/drugs');self.assertNotIn('https://ir.example.org/',c[0]['news_sources'])
        sc.save('company_pipeline_monitor.json',{'last_updated':sc.now(),'records':[{'company':'X','status':'Page checked'}]})
        for n,status in [(0,'no items'),(4,'retrieved')]:
            sc.save('company_news.json',{'last_checked':sc.now(),'source_status':[{'company':'X','status':'Success','items_retrieved':n}]})
            sc.report(False); rows=sc.read('data/source_coverage.json')['records']
            self.assertEqual(rows[0]['news_status'],status);self.assertEqual(rows[1]['news_status'],'unconfigured')
        sc.save('company_news.json',{'last_checked':'2000','source_status':[]})
        with self.assertRaises(ValueError):sc.report(False)
 def test_retry(self):
    lag=(b'{"error":{"code":"maxlag"}}','')
    with patch.object(sc,'get',side_effect=[lag,(b'{"search":[]}',''),(b'{"pages":[]}','')]),patch.object(sc.time,'sleep') as sleep:
        self.assertEqual(sc.lookup('X')['status'],'no match')
        sleep.assert_any_call(5)
 def test_fallback(self):
    lag=(b'{"error":{"code":"maxlag"}}','')
    with patch.object(sc,'get',side_effect=[lag]*3+[(b'{"pages":[{"key":"X","title":"X"}]}','')]),patch.object(sc.time,'sleep') as sleep:
        r=sc.lookup('X')
        self.assertEqual((r['status'],r['fallback_status'],r['suggestions']),('unavailable','review',[]))
        sleep.assert_any_call(10)
if __name__=='__main__':unittest.main()
