import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from continuity import history
from evidence_review import match,found
from issuer_evidence import international
from update_companies import date

class EvidenceTests(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(date('18 December 2026'),'2026-12-18')
        self.assertEqual(date('2026.02.30'),'')
        self.assertEqual(date({}),'')
    def test_identity(self):
        self.assertFalse(found('ABC123','ABC1234'))
        self.assertEqual(match('ABC123 + DEF456',{'interventions':['ABC123']}),'Check identity or combination')
    def test_repeat(self):
        a=dict(time='1',companies=list('abcd'),retrieved=4,configured=4)
        b=dict(time='2',companies=['a'],retrieved=1,configured=4)
        h=history([a],b)
        self.assertTrue(h[-1]['regression'])
        self.assertEqual(h[-1]['lost'],list('bcd'))
        self.assertEqual(history(h,b),h)
    def test_accession(self):
        f=dict(accn='x',form='20-F',end='2025-12-31')
        units={'EUR':[dict(f,val=42)],'USD':[dict(f,accn='y',val=77)]}
        rows=international({'facts':{'ifrs-full':{'Assets':{'units':units}}}},[f])
        self.assertEqual([r['currency'] for r in rows],['EUR'])
