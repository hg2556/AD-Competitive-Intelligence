import sys,unittest,datetime as dt
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'lab'))
import sources
from release_contract import evidence_day,verify_recovery
class Recovery(unittest.TestCase):
    def test_valid_date(self):
        self.assertEqual(evidence_day('2026-12-21','2026-12-24'),'2026-12-21')
        self.assertIsNone(evidence_day('2026-12-30','2026-12-24'))
        self.assertIsNone(evidence_day('2026-02-30','2026-12-24'))
    def test_fallback_cannot_claim_fulltext(self):
        with patch.object(sources,'request',side_effect=TimeoutError),patch.object(sources,'pubmed_fallback',return_value=[{'pmid':'123','title':'Lecanemab clinical outcome','abstractText':'Lecanemab reduced biomarker.','metadata_provider':'PubMed'}]),patch.object(sources,'full') as f:
            rid,rows=sources.lookup(('AD-1',['Lecanemab']))
            self.assertEqual(rows['123']['mode'],'Abstract');f.assert_not_called()
    def test_failure_unknown(self):
        with patch.object(sources,'request',side_effect=TimeoutError),patch.object(sources,'pubmed_fallback',side_effect=TimeoutError):
            self.assertEqual(sources.lookup(('AD-1',['Lecanemab'])),('AD-1',None))
    def test_retry_interval(self):
        day=dt.date(2026,12,24)
        self.assertTrue(sources.due({'attempt':'2026-12-22','failed':True},day))
        self.assertFalse(sources.due({'attempt':'2026-12-22','failed':False},day))
    def test_recovery_no_auto_approval(self):
        report={'programs':{'AD1':{}},'baseline':[{'id':'AD1'}],'recovery':{'snapshot':'2026-12-24','summary':{'new_approvals':0},'programs':{'AD1':{'baseline':True,'approval':'No automated approval','publications':[]}}}}
        verify_recovery(report)
        report['recovery']['summary']['new_approvals']=1
        with self.assertRaises(ValueError):verify_recovery(report)
    def test_same_paper_duplicate_rejected(self):
        paper={'source':'https://pubmed.ncbi.nlm.nih.gov/123/','date':'2026-12-03'}
        report={'programs':{'AD1':{}},'baseline':[{'id':'AD1'}],'recovery':{'snapshot':'2026-12-24','summary':{'new_approvals':0},'programs':{'AD1':{'baseline':True,'approval':'No automated approval','publications':[paper,paper]}}}}
        with self.assertRaises(ValueError):verify_recovery(report)
if __name__=='__main__':unittest.main()
