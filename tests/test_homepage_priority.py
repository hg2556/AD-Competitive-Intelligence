"""Read-only homepage selection and relocated tools regression checks."""
import sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from therapy_build import homepage_briefing

def event(title,date='2026-12-24',tier='primary',kind='Company',**extra):
    return dict(title=title,date=date,tier=tier,kind=kind,relevant=True,sources=[dict(url='https://example.org/'+str(len(title)),label='Example')],**extra)

class HomepagePriority(unittest.TestCase):
    def test_material_over_routine(self):
        rows=[event('Company files quarterly report'),event('Trial failed to meet primary endpoint'),event('Future outcome',date='2026-12-26'),event('FDA approval',flagged=True)]
        o=homepage_briefing(dict(records=rows),'2026-12-25')
        self.assertEqual(o['development']['category'],'Clinical setback')
        self.assertEqual(o['eligible'],1)
    def test_primary_preferred_and_secondary_labeled(self):
        a=event('Trial results in Phase 2',tier='secondary')
        b=event('Company announces financing',date='2026-12-01')
        self.assertEqual(homepage_briefing(dict(records=[a,b]),'2026-12-25')['development']['tier'],'primary')
        self.assertEqual(homepage_briefing(dict(records=[a]),'2026-12-25')['development']['tier'],'secondary')
    def test_duplicates_and_no_future(self):
        a=event('Phase 3 trial results',event_key=['a','b'])
        b=event('Phase 3 trial results updated',event_key=['a','b'])
        self.assertEqual(homepage_briefing(dict(records=[a,b]),'2026-12-25')['eligible'],1)
        self.assertIsNone(homepage_briefing(dict(records=[event('FDA approval',date='2027-01-01')]),'2026-12-25')['development'])
    def test_catalyst_not_readout(self):
        row=dict(month='2026-12',day='2026-12-30',phase=['Phase 3'],drugs=['AD-0001'],status='Recruiting',trial='NCT001',kind='Estimated primary completion',source='https://clinicaltrials.gov/study/NCT001',title='Trial',company='Sponsor')
        o=homepage_briefing(dict(calendar=[row,row,dict(row,day='2026-12-01',trial='NCT002')]),'2026-12-25')['catalysts']
        self.assertEqual(len(o),1);self.assertIn('not readout',o[0]['basis'])
    def test_navigation_and_workspace_preservation(self):
        e=(ROOT/'scripts/edition.js').read_text();t=(ROOT/'scripts/therapy.html').read_text()
        for route in ['research-tools','trends','workspace','compare','mechanisms']:self.assertIn('#atlas/'+route,e)
        home=e[e.index('function home(){'):e.index('function bars(rows,')]
        self.assertNotIn('startDiscovery(',home);self.assertNotIn('feature()',home)
        self.assertIn('Expert-verified programs',home);self.assertIn('ensureFeed()',e)
        for item in ['id="personal"','id="compare"','id="quiz"','id="recent"','id="category"']:self.assertIn(item,t)
if __name__=='__main__':unittest.main()

class InteractiveHomepage(unittest.TestCase):
    def test_timeline_precision_and_topics(self):
        records=[event('Phase 3 trial results',date='2026-12-25'),event('Alzheimer disease study publication and findings',date='2026-12-24',kind='Publication'),event('Company announces financing',date='2026-12-23')]
        row=dict(month='2027-01',day='',phase=['Phase 3'],drugs=['AD-0001'],status='Recruiting',trial='NCT001',kind='Estimated primary completion',source='https://clinicaltrials.gov/study/NCT001',title='Trial',company='Sponsor')
        o=homepage_briefing(dict(calendar=[row,dict(row,month='2027-06',trial='NCT002')],records=records),'2026-12-25')
        self.assertEqual({r['topic'] for r in o['developments']},{'Clinical','Scientific','Commercial'})
        self.assertEqual(len(o['timeline']),1)
        self.assertEqual(o['timeline'][0]['precision'],'month')
        self.assertEqual(o['timeline'][0]['date'],'2027-01')
        self.assertEqual(o['timeline'][0]['latest'],'2027-01-31')
    def test_linked_controls_and_storage(self):
        e=(ROOT/'scripts/edition.js').read_text()
        for token in ['edModality','edSponsorType','togglePick','openSelected','drawHomeCaps','drawTimeline','drawSearch','homeNextInsight','homeNextQuestion','preferences.remember','preferences.follow']:
            self.assertIn(token,e)
        self.assertIn('research-selection.js',(ROOT/'scripts/launch.py').read_text())
        self.assertIn('research-selection.js',(ROOT/'scripts/shell.py').read_text())
