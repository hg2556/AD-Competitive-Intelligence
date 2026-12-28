import sys,unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import registry_identity as ri
import fite_evidence as fe
import scientific_review as sr
import test_scientific_review

class EvidenceNavigation(unittest.TestCase):
    def test_dosage_code_and_placebo(self):
        for a,n in [('Piromelatine','Piromelatine 20 mg'),('MLC901','MLC 901'),('Lemborexant','Lemborexant 10 mg')]:
            self.assertTrue(ri.identity(a,[],{'interventions':[n]}))
        for n in ['DrugName placebo','DrugName unrelated compound','DrugNameless','Placebo']:
            self.assertFalse(ri.identity('DrugName',[],{'interventions':[n]}))
    def test_per_arm_alias_and_combination(self):
        t={'intervention_details':[{'name':'Placebo','aliases':['DrugName'],'groups':['control']},{'name':'OtherDrug','aliases':[],'groups':['Arm A']}]}
        self.assertFalse(ri.identity('DrugName',[],t))
        t['intervention_details'][0]={'name':'DevelopmentCode','aliases':['DrugName'],'groups':['Arm B']}
        self.assertTrue(ri.identity('DrugName',[],t))
        self.assertFalse(ri.identity('DrugName + OtherDrug',[],t))
        t['intervention_details'][0]['groups']=['Arm A']
        self.assertTrue(ri.identity('DrugName + OtherDrug',[],t))
        self.assertTrue(ri.identity('DAOIB + AO',[],{'interventions':['DAOIB plus AO']}))
        self.assertFalse(ri.identity('DAOIB + AO',[],{'interventions':['DAOIB plus placebo']}))
    def test_historical_facts_not_current(self):
        r=test_scientific_review.Review();r.setUp();r.t['posted']='2024-01-01';r.other['last_update']='2024-01-01'
        x=r.review();self.assertFalse(x['claims']);self.assertEqual(len(x['historical_trial_facts']),1);self.assertFalse(x['program_status_verified'])
    def test_full_text_claims(self):
        u='https://pubmed.ncbi.nlm.nih.gov/123/'
        m={'url':u,'status':'retrieved','body_sha256':'a'}
        c={'earlier_source':u,'observed':'The intervention reduced plasma biomarker concentrations significantly.'}
        doc=(m,[('Results','p1','The intervention reduced plasma biomarker concentrations significantly.')])
        r=fe.record(c,{u:doc},None)
        self.assertEqual(r['claims'][0]['status'],'exact sentence match')
        self.assertTrue(r['initial']);self.assertFalse(r['changes']);self.assertNotIn('plasma biomarker',str(r))
        changed=fe.record(c,{u:(dict(m,body_sha256='b'),[])},r)
        self.assertTrue(changed['changes']);self.assertEqual(changed['claims'][0]['status'],'no matching passage')
    def test_document_open_access_and_retraction(self):
        u='https://pubmed.ncbi.nlm.nih.gov/123/'
        import json
        payload={'resultList':{'result':[{'pmid':'123','source':'MED','pmcid':'PMC456','isOpenAccess':'Y','isRetracted':'N'}]}}
        xml=b'<article><front><article-meta><article-id pub-id-type="pmc">456</article-id></article-meta></front><body><sec><title>Results</title><p id="p1">A trial measured plasma biomarkers.</p></sec></body></article>'
        with patch.object(fe,'fetch',side_effect=[json.dumps(payload).encode(),xml]):
            meta,pars=fe.document(u)
        self.assertEqual(meta['status'],'retrieved');self.assertEqual(pars[0][1],'p1');self.assertNotIn('A trial measured',str(meta))
        payload['resultList']['result'][0]['isRetracted']='Y'
        with patch.object(fe,'fetch',return_value=json.dumps(payload).encode()):
            self.assertEqual(fe.document(u)[0]['status'],'retraction flagged')
    def test_literature_leads_not_verification(self):
        cfg={'earlier':'DrugABC; old approach','later':'DrugXYZ; test'}
        p={'articles':[{'title':'DrugABC in Alzheimer disease','pmid':'12','date':'2026-12-28'},{'title':'DrugABC in cancer','pmid':'13','date':'2026-12-28'}]}
        self.assertEqual([r['pmid'] for r in fe.literature_leads(cfg,p)],['12'])
    def test_identifiers_and_missing(self):
        self.assertEqual(fe.identifier('https://pmc.ncbi.nlm.nih.gov/articles/PMC123/'),('PMCID','PMC123'))
        self.assertIsNone(fe.identifier('https://evil.example/articles/PMC123/'))
        self.assertEqual(fe.public_record({'records':{}},{'observed':'X'},'S01')['state'],'claim screening pending collection')
    def test_homepage_paths(self):
        e=Path('scripts/edition.js').read_text()
        self.assertLess(e.index('homeSearchForm'),e.index('What matters now'))
        home=e[e.index('function home(){'):e.index('function bars(rows,')]
        self.assertNotIn('Neuroscience researchers',home)
        for token in ('homeMechanismMap','homeTopic','homePeriod','homeHorizon','homeCatalyst','homeInsightType','homeDimension','homeCaps','homeQuestion','homePersonal'):self.assertIn(token,home)
        for token in ('Neuroscience researchers','Healthcare equity analysts','Biotech strategy','Compare drugs side by side','clinical trial registry','overviewBars','failures/M01/','equity/?company=Acumen'):
            self.assertIn(token,e)
        t=Path('scripts/therapy.html').read_text()
        for token in ('filterCompare','findFirst','findSecond','target:\'Target\'','stage:\'Stage\''):
            self.assertIn(token,t)
