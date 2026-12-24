import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from corporate_events import accession, project
from unified_db import same_story
class FilingTests(unittest.TestCase):
    def entry(self,acc,day,company='Acumen Pharmaceuticals',form='8-K'):
        return dict(accession=acc,date=day,company=company,form=form,source='https://www.sec.gov/Archives/edgar/data/1576885/'+acc.replace('-','')+'/report.htm')
    def test_two_distinct_events(self):
        a=self.entry('0001628280-26-068425','2026-10-30');b=self.entry('0001628280-26-070987','2026-11-05')
        rows=project([a,b,a],[],[],lambda x:x)
        self.assertEqual(len(rows),2)
        self.assertIn('23.3 million',rows[0]['summary'])
        self.assertIn('primary endpoint',rows[1]['title'])
        self.assertEqual(rows[0]['related_accessions'],[rows[1]['accession']])
    def test_no_company_specific_guess(self):
        a=self.entry('0001628280-26-068425','2026-10-30','Other issuer')
        r=project([a],[],[],lambda x:x)[0]
        self.assertNotIn('Sabirnetug',r['title'])
    def test_metadata_and_unknown(self):
        a=self.entry('0001628280-26-012345','2026-10-30','Other issuer')
        r=project([a],[],[dict(accession=a['accession'],items='2.05,9.01')],lambda x:x)[0]
        self.assertIn('Exit or disposal',r['title'])
        self.assertIn('not established',r['summary'])
    def test_do_not_merge_different_accessions(self):
        def e(acc):
            return dict(self.entry(acc,'2026-10-30','Other issuer'),kind='Financial',title='Other issuer financial results and business highlights')
        self.assertFalse(same_story(e('0001628280-26-012345'),e('0001628280-26-012346')))
    def test_duplicate_exhibit_group(self):
        a=self.entry('0001628280-26-068425','2026-10-30')
        f=project([a],[],[],lambda x:x)[0]
        s=dict(a,title=f['title'],kind='Company',filing=f)
        t=dict(a,source='https://example.com/release',kind='Company',title='Sabirnetug ALTITUDE-AD did not meet primary endpoint')
        self.assertTrue(same_story(s,t))
        self.assertFalse(same_story(s,dict(t,company='Unrelated issuer')))
if __name__=='__main__':unittest.main()
