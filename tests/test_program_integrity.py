import sys, unittest, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import program_integrity as p
from program_change_history import changes,rollback
from curate_programs import trial_status
from datetime import date

class IntegrityTests(unittest.TestCase):
    def test_regulatory_classes_and_ids(self):
        from collections import Counter
        cfg=p.config()['records']
        self.assertEqual(Counter(r['category'] for r in cfg.values()),{'Disease-modifying therapy':2,'Cognitive symptom management':6,'Agitation management':2})
        self.assertEqual(len(p.cohort()),142)
        self.assertTrue(all(p.fda_url(r['source']) for r in cfg.values()))
        self.assertIsNone(p.approved_info({'id':'AD-0014','asset':'wrong drug','stage':'Approved for AD'}))
        self.assertIsNotNone(p.approved_info({'id':'AD-0014','asset':'Donanemab','stage':'Approved for AD'}))
    def test_index_guard(self):
        r={'id':'AD-0014','asset':'Donanemab','stage':'Approved for AD','source':'https://example.org','target':'amyloid','moa':'antibody','posted':'2026-12-01'}
        self.assertTrue(p.index_eligible(r,[],[],p.approved_info(r)))
        self.assertFalse(p.index_eligible(r,['identity mismatch'],['NCT01234567']))
        self.assertFalse(p.index_eligible(dict(r,baseline=True),[],['NCT01234567']))
        self.assertFalse(p.index_eligible(r,[],[]))
    def test_rollback_preserves_newer_fields_and_additions(self):
        headers=['id','stage','status']
        before=[['a','1','old'],['b','2','old']]
        after=[['a','2','new'],['b','3','new'],['c','1','new']]
        journal={'changes':changes(before,after,headers)}
        after[0][1]='newer'
        rollback(after,headers,journal,{('b','status')})
        self.assertEqual(after,[['a','newer','old'],['b','2','new'],['c','1','new']])
    def test_future_registry_observation(self):
        self.assertIsNone(trial_status(['A'],{'A':('RECRUITING','2027-01-01')},date(2026,12,29)))
    def test_comparison_matches_alias(self):
        r={'id':'AD-0014','asset':'Donanemab','aliases':['Kisunla']}
        self.assertEqual(len(p.comparisons_for(r,[{'earlier':'Kisunla','later':'other'},{'earlier':'not related'}])),1)
