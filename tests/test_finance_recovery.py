import sys,unittest,json
from pathlib import Path
from datetime import date,timedelta
from unittest.mock import patch
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import update_financials as f
import update_companies as news
import build_unified_intelligence as unified

class Recovery(unittest.TestCase):
    today=date(2026,12,26)
    def row(self,age=181,ident='1'):
        end=str(self.today-timedelta(days=age))
        return dict(id=ident,company='Test issuer',ticker='TEST',issuer='Test issuer',
                    source_status='retrieved',latest_report={'end':end},
                    reported_facts={'Cash':{'val':1,'end':end,'filed':end}},
                    history=[{'end':end,'periods':{'instant':{'Cash':{'val':1,'end':end}}}}])
    def test_expiration_boundary_and_archive(self):
        r=self.row(180); self.assertEqual(f.withhold(r,self.today),[])
        r=self.row(); fact=deepcopy(r['reported_facts']['Cash']); history=deepcopy(r['history'])
        payload={'last_updated':'original','records':[r]}
        self.assertEqual(f.recover_payload(payload,self.today)['withheld'],1)
        self.assertEqual(r['reported_facts'],{}); self.assertEqual(r['withheld_financial_facts'][0]['fact'],fact)
        self.assertEqual(r['history'],history); self.assertEqual(payload['last_updated'],'original')
        self.assertEqual(f.recover_payload(payload,self.today)['withheld'],0)
        self.assertEqual(len(r['withheld_financial_facts']),1)
    def test_invalid_mismatched_and_future_not_masked(self):
        for change in [{'end':'2020-01-01'},{'val':float('nan')},{'end':'2027-01-01'}]:
            r=self.row(); r['reported_facts']['Cash'].update(change)
            self.assertEqual(f.withhold(r,self.today),[]); self.assertTrue(r['reported_facts'])
    def test_failed_refresh_preserves_history(self):
        r=self.row(); old=deepcopy(r)
        with patch.object(f,'collect',side_effect=RuntimeError('offline')):
            report=f.recover_payload({'records':[r]},self.today,lambda u:None)
        self.assertEqual(report['attempted'],1); self.assertEqual(report['refreshed'],0)
        self.assertEqual(r['history'],old['history']); self.assertFalse(r['reported_facts'])
    def test_unvalidated_and_targeted_refresh(self):
        r=self.row(2,'2');r['source_status']='not_revalidated'
        fresh=self.row(10); stale=self.row()
        payload={'records':[stale,r]}
        with patch.object(f,'collect',return_value=fresh) as collect:
            report=f.recover_payload(payload,self.today,lambda u:None)
        self.assertEqual(report['refreshed'],1); self.assertEqual(collect.call_count,1)
        self.assertEqual(payload['records'][0]['reported_facts'],fresh['reported_facts'])
        self.assertFalse(r['reported_facts'])
        self.assertEqual(len(payload['records'][0]['history']),2)
    def test_twelve_stale_facts_and_limit(self):
        rows=[self.row(181,str(i+1)) for i in range(12)]
        with patch.object(f,'collect',side_effect=RuntimeError('offline')):
            report=f.recover_payload({'records':rows},self.today,lambda u:None,limit=3)
        self.assertEqual(report['withheld'],12); self.assertEqual(report['attempted'],3)
        self.assertTrue(all(not r['reported_facts'] for r in rows))
    def test_reviewed_dates_exact_match(self):
        cfg=json.loads((Path(__file__).resolve().parents[1]/'config/source_recovery.json').read_text())
        rows=[{'source':u,'published':None} for u in cfg['publication_dates']]
        rows.extend([{'source':rows[0]['source'],'published':'2026-01-01'},{'source':'https://example.org/','published':None}])
        self.assertEqual(news.restore_reviewed_dates(rows,cfg,str(self.today)),4)
        self.assertEqual(rows[-2]['published'],'2026-01-01'); self.assertIsNone(rows[-1]['published'])
    def test_feed_fallback(self):
        import io
        xml=b'<rss><channel><item><title>Alzheimer research</title><link>https://example.org/story</link><pubDate>Fri, 25 Dec 2026 00:00:00 GMT</pubDate></item></channel></rss>'
        cfg={'secondary_feeds':[dict(enabled=True,publisher='Test',url='https://example.org/fail',alternates=['https://example.org/rss'])]}
        with patch.object(unified.urllib.request,'urlopen',side_effect=[OSError('unavailable'),io.BytesIO(xml)]):
            rows,health=unified.collect_feeds(cfg,lambda t:['test'],'now')
        self.assertEqual(len(rows),1); self.assertTrue(health[0]['fallback_used']); self.assertEqual(len(health[0]['attempts']),2)
