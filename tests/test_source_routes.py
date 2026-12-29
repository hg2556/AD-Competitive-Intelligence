import sys,unittest,json
from datetime import date
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import source_routes as s,source_dashboard as dashboard, update_companies as news
from source_notes import delta,age
class Tests(unittest.TestCase):
    def test_rules(self):
        dashboard.check_rules()
        self.assertTrue(s.rules['Zaparackas and Knepper LTD']['exclude_commercial'])
        self.assertEqual(s.rules['Araclon Biotech']['parent'],'Grifols')
    def test_retry_paths(self):
        self.assertIn('/kor/',s.apply({'company':'NeuroBiogen'})['pipeline_alternates'][0])
        self.assertEqual(s.apply({'company':'Artery Therapeutics'})['source_page'],'https://www.arterytx.com/')
    def test_discovery(self):
        found=list(s.discover([('/news1','뉴스'),('/data.pdf','Investor presentation'),('/rss','RSS'),('/drug','KDS2010'),('https://other.example/pipeline','Pipeline')],'https://a.example/',lambda u:u.startswith('https://a.example/'),['KDS2010']))
        self.assertEqual([k for k,u in found],['news','document','feed','drug candidate'])
    def test_access(self):
        for a,b in [('403','Restricted'),('404','Missing page'),('402','Possible subscription'),('429','Rate limited')]:self.assertEqual(s.access(a),b)
    def test_dates(self):
        self.assertEqual(age('2025-01-01',date(2026,12,29)),'historical')
        self.assertEqual(age(None,date.today()),'undated')
    def test_evidence(self):
        notes=s.read('config/document_notes.json')
        self.assertFalse(notes['Ionis Pharmaceuticals']['baseline'])
        self.assertTrue(any(x['code']=='ABBV-1758' and x['page']==2 for x in notes['AbbVie']['baseline']))
    def test_change(self):
        d=delta([dict(code='X',phase_hint='I'),dict(code='Y',phase_hint='II')],[dict(code='X',phase_hint='II')])
        self.assertEqual(d['absent'],['Y'])
        self.assertEqual(d['phase_hint_changed'],['X'])
    def test_end_to_end(self):
        def fake(u):
            if u.endswith('robots.txt'):return b'User-agent: *\nAllow: /',u
            if u.endswith('/rss'):return b'<rss><channel><item><title>Alzheimer trial update</title><link>https://a.example/result</link></item></channel></rss>',u
            return b'<a href="/rss">RSS</a>',u
        with patch.object(news,'fetch',fake):
            st,rows=news.collect(dict(company='Example',source_page='https://a.example/'))
        self.assertEqual(st['status'],'Success')
        self.assertEqual(len(rows),1)
if __name__=='__main__':unittest.main()
