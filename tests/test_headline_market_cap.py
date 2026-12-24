import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from filing_news import screening_excerpt
from master_build import filing_news_row
class FilingHeadlineTests(unittest.TestCase):
    def test_excerpt_not_title(self):
        r=dict(company='Acumen Pharmaceuticals',form='8-K',date='2026-10-30',
               accession='0001628280-26-068425',
               source='https://www.sec.gov/Archives/edgar/data/1576885/000162828026068425/abos-20261030.htm',
               excerpt='e Results from Phase 2 ALTITUDE-AD')
        x=filing_news_row(r)
        self.assertIn('missed its primary endpoint',x['title'])
        self.assertEqual(x['screening_excerpt'],r['excerpt'])
    def test_unknown_filing_metadata_only(self):
        x=filing_news_row(dict(company='Other issuer',form='8-K',date='2026-10-30',items='2.05',
          source='https://www.sec.gov/Archives/edgar/data/1/000162828026012345/report.htm',excerpt='e Broken fragment'))
        self.assertIn('Exit or disposal costs',x['title'])
        self.assertNotIn('Broken fragment',x['title'])
        self.assertIn('not established',x['summary'])
    def test_boundaries(self):
        s='alphabetical announcement trial result concludes'
        self.assertEqual(screening_excerpt(s,s.index('trial'),before=8,after=9),'… trial …')
        self.assertEqual(screening_excerpt(s,-1),'')
if __name__=='__main__':unittest.main()
