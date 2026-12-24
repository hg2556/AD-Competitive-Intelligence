"""Regression tests from the December 24 live audit (offline, no production mutation)."""
import sys,unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import unified_db as u, search_order
class Quality(unittest.TestCase):
    def test_calendar(self):
        self.assertFalse(u.ad_trial({'title':'Daratumumab in AL amyloidosis','conditions':['Amyloid'],'status':'RECRUITING'}))
        self.assertFalse(u.ad_trial({'title':'A Study in Healthy Participants','conditions':["Alzheimer's Disease"]}))
        self.assertTrue(u.ad_trial({'title':"Stem Cell Therapy for Early Alzheimer's Disease",'conditions':['Cognitive Dysfunction']}))
        self.assertFalse(u.ad_trial({'title':"Alzheimer disease trial",'status':'TERMINATED'}))
    def item(self,title,source='https://example.org/a',company=''):
        return dict(title=title,source=source,date='2026-12-24',company=company,companies=[company] if company else [],kind='Company',tier='secondary',channel='news',drugs=[],flagged=False)
    def test_kisunla_cross_publisher(self):
        a=self.item("Korea approves Lilly's Alzheimer's drug Kisunla")
        b=self.item("More options for dementia treatment… Kisunra approved in South Korea",'https://example.net/b')
        self.assertTrue(u.same_story(a,b))
        rows=u.cluster([a,b])
        self.assertEqual(len(rows),1);self.assertEqual(len(rows[0]['sources']),2)
        self.assertFalse(u.same_story(a,self.item('Kisunla approval in Japan','https://example.net/j')))
        self.assertFalse(u.same_story(a,self.item('Kisunla not approved in Korea','https://example.net/n')))
    def test_voyager_cross_publisher(self):
        a=self.item('Voyager discontinues VY7523 after key secondary tau PET endpoint was not met')
        b=self.item("Voyager jettisons Alzheimer's drug over failure to reduce tau build-up in phase 1",'https://example.net/b')
        self.assertEqual(u.event_signature(a['title']),u.event_signature(b['title']))
        self.assertTrue(u.same_story(a,b))
        self.assertFalse(u.same_story(a,self.item('Voyager VY1706 trial starts','https://example.net/c')))
    def test_distinct_publications(self):
        a=self.item('Abstract Supplement: Drug Development.')
        b=self.item(a['title'],'https://example.net/b')
        a['kind']=b['kind']='Publication'
        self.assertFalse(u.same_story(a,b))
    def test_search_uses_common_event_and_preserves_legacy(self):
        h=(ROOT/'index.html').read_text()
        out=search_order.canonical_search(h)
        self.assertIn('const key=r.eventId||',out)
        self.assertIn("Attribution unresolved · syndicated lead",out)
        self.assertIn('members.push',out)
    def test_homepage_both_counts(self):
        t=(ROOT/'scripts/therapy.html').read_text()
        self.assertIn("+' curated · '+proposed+' proposed",t)
        self.assertIn("cases.filter(x=>!x.pending)",t)
if __name__=='__main__':unittest.main()
