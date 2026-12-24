import sys,unittest,json,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from release_contract import canonical_url,feed,unique,valid
class ContractTests(unittest.TestCase):
    def test_trackers_but_not_fragment_or_identity_removed(self):
        self.assertEqual(canonical_url('https://EXAMPLE.org/a/?utm_campaign=q&b=3#x'),'https://example.org/a?b=3#x')
        self.assertFalse(valid('https://u:p@example.org/a'))
    def test_dedup_retains_source_metadata_and_alerts(self):
        a=dict(date='2026-01-01',title='A long headline for a clinical development event',company='Issuer',source='https://a.com/notice',kind='Company news',types=['Company'],families=['Tau'])
        b=dict(a,source='https://b.com/notice',families=['Amyloid'])
        r=feed([a,b],{b['source']})
        self.assertEqual(len(r),1);self.assertEqual(len(r[0]['sources']),2);self.assertTrue(r[0]['alert']);self.assertEqual(set(r[0]['families']),{'Tau','Amyloid'})
        self.assertEqual(len(feed([a,dict(b,date='2026-01-02')],set())),2)
        self.assertEqual(len(feed([a,dict(b,company='Other')],set())),2)
        self.assertEqual(len(feed([a,dict(b,kind='FITE review')],set())),2)
    def test_separate_events_from_same_url(self):
        a=dict(date='2026-01-01',title='One important trial results disclosure',source='https://a.com/notice')
        self.assertEqual(len(feed([a,dict(a,title='Different trial results disclosure')],set())),2)
    def test_duplicate_primary_key_rejected(self):
        with self.assertRaises(ValueError):unique([{'id':'AD1'},{'id':'AD1'}],'id')
if __name__=='__main__':unittest.main()
