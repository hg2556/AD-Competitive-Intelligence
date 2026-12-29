import sys,unittest,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import source_notes,source_dashboard as dash,update_company_pipelines as pipeline,fite_evidence as literature
from update_companies import Page,published
from source_routes import discover
class Quality(unittest.TestCase):
    def test_pdf_noise(self):
        for code in ['VS 2024','LTC 41','MMSE 20','NCT99332211','FY2026','CD20']:
            self.assertFalse(source_notes.credible(dict(code=code,context=code+' clinical trial',phase_hint='Phase 1')))
    def test_pdf_program(self):
        self.assertTrue(source_notes.credible(dict(code='ABBV-1758',context='ABBV-1758 Alzheimer disease')))
    def test_missing_context(self):
        self.assertFalse(source_notes.credible(dict(code='ABC123',context='ABC123')))
    def test_dedup(self):
        self.assertEqual(len(dash.dedup({'First':'https://a.example/','Second':'https://a.example/?utm_source=test'})),1)
    def test_generic_identity(self):
        self.assertFalse(list(discover([('/araclon/home','Araclon'),('/','Pipeline')],'https://a.example/',lambda x:True,['Araclon'])))
    def test_stopped(self):
        r=dash.split_status([dict(name='A',status='Discontinued'),dict(name='B',status='Status not confirmed'),dict(name='C',status='In development')])
        self.assertEqual([r[k] for k in ['active','stopped','uncertain']],[['C'],['A'],['B']])
    def test_challenge(self):
        for raw in ['please prove that you are human','<title>Project | GitLab</title>']:
            with self.assertRaises(ValueError):pipeline.usable(raw,'a'*400)
    def test_pipeline(self):
        self.assertFalse(pipeline.qualified('','Our corporate pipeline'))
        self.assertTrue(pipeline.qualified('','Pipeline Phase 2'))
    def test_release_date(self):
        self.assertEqual(published(Page(b'<p>Zaragoza, Spain, October 25, 2023 - Company</p>'),'','https://a.example/news/announcement'),'2023-10-25')
    def test_xml(self):
        with patch.object(literature,'fetch',side_effect=[TimeoutError(),b'<article><body/></article>']):
            self.assertEqual(literature.open_xml('PMC1234').tag,'article')
    def test_ambiguous_xml(self):
        with patch.object(literature,'fetch',return_value=b'<pmc-articleset><article/><article/></pmc-articleset>'):
            with self.assertRaises(ValueError):literature.open_xml('PMC1234')
    def test_observations(self):
        obs=literature.load(Path('config/fite_observation.json'))
        self.assertEqual(len(obs['records']),18)
        ids={m['url'] for r in obs['records'].values() for m in r['sources'] if m['status']=='retrieved'}
        self.assertEqual(len(ids),obs['health']['retrieved_articles'])
