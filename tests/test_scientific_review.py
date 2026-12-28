import sys, unittest
from pathlib import Path
from datetime import date
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import scientific_review as sr
class Review(unittest.TestCase):
    def setUp(self):
        self.day=date(2026,12,28)
        self.tid='NCT01234567'
        self.t=dict(nct_id=self.tid,source='https://clinicaltrials.gov/study/'+self.tid,interventions=['TestDrug'],conditions=['Alzheimer Disease'],status='RECRUITING',phase=['PHASE2'],posted='2026-11-01',checked='2026-12-01')
        self.other=dict(self.t,last_update=self.t['posted'])
        self.row=dict(asset='TestDrug',baseline=True,stage='Phase 2',status='Baseline only',publications=[],open_text=0)
        self.canon=dict(aliases=['TestDrug'],registry=[dict(id=self.tid,conflict=False)])
        self.drug=dict(verification=dict(state='registry_confirmed'))
    def review(self):
        return sr.program_review(self.row,self.canon,self.drug,{self.tid:self.t},{self.tid:self.other} if self.other else {},self.day)
    def test_exact_data_agreement(self):
        a=self.review(); self.assertEqual(a['level'],sr.LABELS[2]);self.assertTrue(a['stage_corroborated']);self.assertFalse(a['program_status_verified'])
    def test_stale_and_future(self):
        for d in ['2025-01-01','2027-01-01','invalid']:
            self.t['posted']=d;self.assertFalse(self.review()['claims'])
    def test_aged_collection(self):
        self.t['checked']='2026-01-01';self.assertFalse(self.review()['claims'])
    def test_conflict(self):
        self.other['status']='TERMINATED';self.assertFalse(self.review()['claims'])
    def test_no_secondary_snapshot(self):
        self.other=None;self.assertEqual(self.review()['level'],sr.LABELS[1])
    def test_wrong_identity_and_combination(self):
        for a in ['OtherDrug','TestDrug + OtherDrug']:
            self.row['asset']=a;self.canon['aliases']=[a];self.assertFalse(self.review()['claims'])
    def test_non_ad(self):
        self.t['conditions']=['Cancer'];self.assertFalse(self.review()['claims'])
    def test_correction_hold(self):
        self.row['publications']=[dict(correction=True,date='2026-12-01')]
        self.assertTrue(self.review()['holds']);self.assertFalse(self.review()['program_status_verified'])
    def test_source_not_direct(self):
        self.t['source']='https://example.com/study';self.assertFalse(self.review()['claims'])
    def test_fite(self):
        c=dict(id='S01',categories=['amyloid'],earlier='Previous',later='Next',observed='Endpoint not met',hypothesis='Exposure',difference='Dose',uncertainty='Population',result='Unknown',review='source-checked',checked='2026-12-24',sources=['https://pubmed.ncbi.nlm.nih.gov/1/','https://clinicaltrials.gov/study/NCT01234567'])
        self.assertEqual(sr.comparison_review(c,None,self.day)['level'],sr.LABELS[3])
        c['sources']*=0;self.assertEqual(sr.comparison_review(c,None,self.day)['level'],sr.LABELS[0])
    def test_counters_and_no_approval(self):
        r=self.review();s=sr.summarize({'p':r},{})
        self.assertEqual(s['baseline_cohort'],1);self.assertEqual(s['baseline_with_checked_trial_facts'],1);self.assertEqual(s['baseline_program_status_unresolved'],1);self.assertEqual(s['new_expert_approvals'],0)
        x=dict(programs={'p':r},comparisons={},summary=s,asof=str(self.day))
        sr.validate(x,{'programs':{'p':{}}})
        x['summary']['new_expert_approvals']=1
        with self.assertRaises(ValueError):sr.validate(x,{'programs':{'p':{}}})
