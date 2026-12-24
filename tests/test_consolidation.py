"""Entity resolution, verification labels, the unified feed, the six services and the shared header."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import json, os, re, sys, tempfile, unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import check_site, entities, pipeline, shell, unified_db, verification


class Entities(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = json.loads((ROOT / 'config/entity_aliases.json').read_text())

    def companies(self, names):
        return entities.Companies(names)

    def test_legal_forms_share_one_company(self):
        c = self.companies(['Eisai', 'Eisai Co., Ltd.', 'Eisai Inc.'])
        self.assertEqual({c.canonical(n) for n in ('Eisai', 'Eisai Co., Ltd.', 'Eisai Inc.')}, {'Eisai'})

    def test_different_companies_stay_apart(self):
        c = self.companies(['Merck', 'Merck KGaA', 'Alector', 'Alnylam Pharmaceuticals'])
        self.assertNotEqual(c.canonical('Merck'), c.canonical('Merck KGaA'))
        self.assertNotEqual(c.canonical('Alector'), c.canonical('Alnylam Pharmaceuticals'))

    def test_every_rename_has_a_source(self):
        for row in self.db['renames']:
            self.assertTrue(row['source'].startswith('https://'), row)

    def test_slug_matches_existing_company_addresses(self):
        self.assertRegex(entities.slug('Biogen'), r'^biogen-[0-9a-f]{9}$')


class Verification(unittest.TestCase):
    TODAY = date(2026, 12, 24)
    PROGRAM = dict(id='AD-0001', asset='Drugmab', stage='Phase 2', status='Recruiting', baseline=True, source='https://example.org', company='X',
                   posted='', trials=['NCT00000001'], studyLinks=['https://clinicaltrials.gov/study/NCT00000001'], context='', target='', moa='')

    def assess(self, **study):
        trial = dict(dict(nct_id='NCT00000001', title='Drugmab in Alzheimer’s disease', status='RECRUITING', phase=['PHASE2'], phases=['PHASE2'],
                          interventions=['Drugmab'], conditions=['Alzheimer Disease'], last_update='2026-11-01', posted='2026-11-01',
                          source='https://clinicaltrials.gov/study/NCT00000001'), **study)
        return verification.assess(self.PROGRAM, {'NCT00000001': trial}, ['Drugmab'], self.TODAY)

    def test_states(self):
        self.assertEqual(self.assess()['state'], 'registry_confirmed')
        self.assertEqual(self.assess(status='TERMINATED')['state'], 'registry_stopped')
        self.assertEqual(self.assess(status='COMPLETED')['state'], 'registry_completed')
        self.assertEqual(self.assess(last_update='2024-01-01', posted='2024-01-01')['state'], 'registry_stale')

    def test_registry_never_yields_verified(self):
        for status in ('RECRUITING', 'COMPLETED', 'TERMINATED', 'UNKNOWN'):
            self.assertNotIn(self.assess(status=status)['state'], ('verified', 'recheck'))

    def test_future_date_and_other_dementia_not_confirmed(self):
        self.assertNotEqual(self.assess(posted='2027-01-01')['state'], 'registry_confirmed')
        self.assertNotEqual(self.assess(conditions=['Vascular dementia'])['state'], 'registry_confirmed')
    def test_all_combination_components_required(self):
        self.assertFalse(verification.identity('Drugmab + DrugTwo', {'interventions':['Drugmab']}, []))
        self.assertTrue(verification.identity('Drugmab + DrugTwo', {'interventions':['Drugmab','DrugTwo']}, []))

    def test_every_state_is_explained(self):
        self.assertEqual(set(verification.LABELS), set(verification.MEANING))


class LiveFindings(unittest.TestCase):
    """Errors found on the published site on 24 December 2026."""

    def test_runway_counts_short_term_securities(self):
        money = lambda value, end='2026-09-30': dict(value=value, end=end)
        use = dict(burn=10, months=5.0, start='2026-01-01', end='2026-09-30')
        self.assertEqual(unified_db.runway(money(50), money(30), use)['months'], 8.0)
        self.assertFalse(unified_db.runway(money(50), money(30, '2025-12-31'), use)['securities_included'])
        self.assertEqual(unified_db.runway(money(50), None, use)['months'], 5.0)
        self.assertIsNone(unified_db.runway(None, money(30), use))

    def test_study_title_can_name_the_drug_and_the_disease(self):
        trial = dict(title='Safety of GSK4527226 [AL101] in Early Alzheimer’s Disease', interventions=['GSK4527226'], conditions=['Agitation'])
        self.assertTrue(verification.identity('AL101', trial, []))
        self.assertTrue(verification.alzheimer(trial))
        self.assertFalse(verification.identity('AL101 + donanemab', trial, []))
        self.assertFalse(verification.alzheimer(dict(title='Healthy participants', conditions=['Healthy'])))

    def test_calendar_leaves_out_unrelated_studies(self):
        self.assertTrue(unified_db.on_topic('A study of X', ['Alzheimer Disease']))
        self.assertFalse(unified_db.on_topic('Daratumumab in AL amyloidosis', ['AL Amyloidosis']))
        self.assertFalse(unified_db.on_topic('Heart failure outcomes', None))


class Feed(unittest.TestCase):
    def test_guidance_windows(self):
        for text, end in [('Q4 2026', '2026-12-31'), ('First Quarter 2027', '2027-03-31'), ('mid-2027', '2027-06-30'), ('H2 2026', '2026-12-31'), ('soon', None)]:
            self.assertEqual(unified_db.window_end(text), end)

    def test_cut_quotes_are_marked(self):
        self.assertEqual(unified_db.whole('educed Tau in people'), '… Tau in people')
        self.assertEqual(unified_db.whole('Reduced tau'), 'Reduced tau')


class Comparisons(unittest.TestCase):
    ROWS = json.loads((ROOT / 'config/therapy_comparisons.json').read_text())['records']

    def test_sources_and_review_state(self):
        for r in self.ROWS:
            self.assertTrue(r['earlier_source'].startswith('https://'), r['id'])
            self.assertTrue(r['later_source'].startswith('https://') or r['later'].startswith('No confirmed'), r['id'])
            if r['review_status'] == 'approved':
                self.assertTrue(r.get('reviewer') and r.get('reviewed_on'), r['id'])

    def test_no_forbidden_claims(self):
        for r in self.ROWS:
            self.assertIsNone(re.search(r'\b(?:cures?|proves|guaranteed|price target|probability of success)\b', json.dumps(r), re.I), r['id'])


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'data').mkdir()
        (self.root / 'index.html').write_text('page')
        (self.root / 'data/a.json').write_text('"good"')
        self.patches = [patch.object(pipeline, 'ROOT', self.root), patch.dict(os.environ, AD_RETRY_DELAY='0', AD_MODE='rebuild')]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def script(self, code):
        (self.root / 'job.py').write_text(code)
        return dict(pipeline.collect('job', 'job.py'))

    def test_failed_collection_keeps_previous_data(self):
        item = self.script("open('data/a.json','w').write('bad')\nopen('data/new.json','w').write('x')\nraise SystemExit('source offline')")
        state = dict(steps={}, runs=[])
        self.assertFalse(pipeline.run_step(item, state))
        self.assertEqual((self.root / 'data/a.json').read_text(), '"good"')
        self.assertFalse((self.root / 'data/new.json').exists())
        self.assertEqual(state['steps']['job']['attempts'], 2)
        self.assertIn('source offline', state['steps']['job']['error'])

    def test_mass_outage_is_a_failure(self):
        rows = lambda n: json.dumps(dict(source_status=[dict(items_retrieved=i < n) for i in range(10)]))
        (self.root / 'data/company_news.json').write_text(rows(8))
        item = dict(self.script("import json\nd=json.load(open('data/company_news.json'))\nfor r in d['source_status']:r['items_retrieved']=0\njson.dump(d,open('data/company_news.json','w'))"), name='announcements')
        self.assertFalse(pipeline.run_step(item, dict(steps={}, runs=[])))
        self.assertEqual(pipeline.answered('announcements'), 8)

    def test_invalid_successful_output_rolls_back(self):
        path = self.root / 'data/pubmed.json'
        path.write_text(json.dumps({'articles':[1,2,3,4]}))
        item = dict(self.script("open('data/pubmed.json','w').write('invalid')"), name='pubmed')
        self.assertFalse(pipeline.run_step(item, dict(steps={}, runs=[])))
        self.assertEqual(pipeline.output_count('pubmed'), 4)

    def test_retry_starts_from_original_snapshot(self):
        item = self.script("""from pathlib import Path
if not Path('marker').exists():
 Path('marker').touch();Path('data/a.json').write_text('invalid');raise SystemExit(1)
assert Path('data/a.json').read_text() == '"good"'
""")
        self.assertTrue(pipeline.run_step(item, dict(steps={}, runs=[])))

    def test_rebuild_reuses_fresh_data(self):
        item = self.script('pass')
        fresh = dict(status='ok', last_success=pipeline.now().isoformat(), fingerprint=pipeline.fingerprint(item))
        old = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
        due = lambda **k: pipeline.due(item, dict(steps=dict(job=dict(fresh, **k))))
        self.assertIsNone(due())
        self.assertTrue(due(status='failed') and due(last_success=old) and due(fingerprint='x'))
        self.assertTrue(pipeline.due(item, dict(steps={})))

    def test_grouped_sources_run_together(self):
        with patch.object(pipeline, 'due', lambda item, state: 'changed' if item['name'] == 'company pages' else None):
            plan = pipeline.plan('rebuild', dict(steps={}))
        self.assertTrue(all(plan[n] for n in ('source discovery', 'announcements', 'company pages', 'source coverage')))
        self.assertFalse(plan['trials'])

    def test_group_goes_back_to_one_complete_set(self):
        (self.root / 'one.py').write_text("open('data/a.json','w').write('new')")
        (self.root / 'two.py').write_text("raise SystemExit('offline')")
        steps = [pipeline.collect('one', 'one.py', group='g'), pipeline.collect('two', 'two.py', group='g'), pipeline.collect('three', 'one.py', group='g')]
        with patch.object(pipeline, 'STEPS', steps):
            self.assertTrue(pipeline.run_service('ingestion', 'full'))
        self.assertEqual((self.root / 'data/a.json').read_text(), '"good"')
        state = pipeline.load()['steps']
        self.assertEqual({v['status'] for v in state.values()}, {'failed'})
        self.assertIsNone(state['one']['last_success'])

    def test_alert_after_three_days(self):
        def state(days):
            stamp = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            pipeline.save(dict(runs=[], steps=dict(trials=dict(status='failed', last_success=stamp, error='offline'))))
        state(1)
        self.assertTrue(pipeline.alert())
        state(4)
        self.assertFalse(pipeline.alert())


class Shell(unittest.TestCase):
    def test_six_sections(self):
        self.assertEqual([s[1] for s in shell.SECTIONS], ['Home', 'Therapeutic Atlas', 'Drug Pipeline', 'Companies', 'Intelligence', 'Research'])
        self.assertEqual(shell.section('drugs/AD-0001/index.html'), 'pipeline')
        self.assertEqual(shell.section('lab/today.html'), 'intelligence')

    def test_old_header_is_replaced(self):
        page = shell.insert('<html><head></head><body><header><a href="/">NeuroDrug Atlas</a> / x</header><main>Text</main></body></html>', 'library/index.html', '1')
        self.assertNotIn('/ x</header>', page)
        self.assertEqual(page.count('id="ndaBar"'), 1)
        self.assertIn('<main>Text</main>', page)

    def test_homepage_uses_the_same_labels(self):
        app = (ROOT / 'scripts/edition.js').read_text()
        for label in ('Therapeutic Atlas', 'Drug Pipeline', 'Companies', 'Intelligence', 'Research'):
            self.assertIn(label, app)


class Gate(unittest.TestCase):
    def test_data_loss_stops_publication(self):
        check_site.loss(100, 95, 'Trials')
        with self.assertRaises(ValueError):
            check_site.loss(100, 80, 'Trials')

    def test_broken_link_stops_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'index.html').write_text('<a href="/missing/">x</a>')
            with self.assertRaises(ValueError):
                check_site.links(Path(tmp))


if __name__ == '__main__':
    unittest.main()
