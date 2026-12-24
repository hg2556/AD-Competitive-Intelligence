"""Validate price ingestion, public gating and date-only event measurements."""
import os, shutil, subprocess, sys, unittest, tempfile, json, io
from pathlib import Path
from datetime import date
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from release_contract import price_history_rows, price_history_selection, publish_price_history

class PriceHistoryTests(unittest.TestCase):
 def test_validate_provider_rows(self):
    a,b=date(2026,10,1),date(2026,10,31)
    rows=[dict(symbol='ABOS',date='2026-10-30',close=12),dict(symbol='ABOS',date='2026-10-01',close=15)]
    self.assertEqual(price_history_rows(rows,'ABOS',a,b),[['2026-10-01',15],['2026-10-30',12]])
    for bad in [dict(symbol='OTHER',date='2026-10-30',close=12),dict(symbol='ABOS',date='2026-10-30',close=-1),dict(symbol='ABOS',date='2026-10-30',close=13)]:
       with self.assertRaises(ValueError):price_history_rows(rows+[bad],'ABOS',a,b)
 def test_allowlist(self):
    self.assertEqual(price_history_selection('ABOS:1576885, BIIB:875045'),{'ABOS':'1576885','BIIB':'875045'})
    for bad in ['ABOS','ABOS:1,ABOS:2','../../:1']:
       with self.assertRaises(ValueError):price_history_selection(bad)
 def test_offline_gate(self):
    with patch.dict(os.environ,{'ATLAS_PUBLISH_FMP_HISTORY':'true','FMP_API_KEY':'test-only','ATLAS_OFFLINE':'1'},clear=False),patch('urllib.request.urlopen') as call:
       publish_price_history(Path('/not-a-real-path'),{'a':'b'})
       call.assert_not_called()
 def test_authorized_mock_provider_only_public_points(self):
    with tempfile.TemporaryDirectory() as td:
       p=Path(td)/'acumen.json'
       p.write_text(json.dumps({'ticker':'ABOS','firm':{'ticker':'ABOS','finance':{'cik':'1576885','issuer':'Acumen Pharmaceuticals'}}}))
       from datetime import timedelta
       rows=[dict(symbol='ABOS',date=str(date.today()-timedelta(days=i)),close=10+i) for i in (3,2)]
       with patch.dict(os.environ,{'ATLAS_PUBLISH_FMP_HISTORY':'true','FMP_API_KEY':'synthetic-secret','ATLAS_OFFLINE':'0','ATLAS_FMP_HISTORY_ISSUERS':'ABOS:1576885'},clear=False),patch('urllib.request.urlopen',return_value=io.BytesIO(json.dumps(rows).encode())),patch('release_contract.time.sleep'):
          publish_price_history(Path(td),{'Acumen Pharmaceuticals':'acumen'})
       out=p.read_text()
       self.assertNotIn('synthetic-secret',out)
       self.assertEqual(len(json.loads(out)['price_history']['points']),2)
 @unittest.skipUnless(shutil.which('node'),'Node not installed')
 def test_event_calculation_and_local_csv(self):
    s=(ROOT/'equity/view.html').read_text()
    code=s[s.index('const phDay='):s.index('function mountPriceHistory')].replace('ASOF','2026-12-24')
    fixture=r"""
const assert=require('node:assert/strict');
const rows=phCSV('symbol,date,close\nABOS,2026-10-29,10\nABOS,2026-10-30,8\nABOS,2026-11-02,7\nABOS,2026-11-03,7.5\nABOS,2026-11-04,7.2\nABOS,2026-11-05,7.1\nABOS,2026-11-06,8','ABOS');
const r=phReaction(rows,'2026-10-30');
assert.equal(r.before[0],'2026-10-29');assert.equal(r.first[0],'2026-11-02');assert(Math.abs(r.firstChange+30)<1e-10);assert(Math.abs(r.fifthChange+20)<1e-10);
assert.equal(phReaction(rows,'2026-12-01'),null);
assert.throws(()=>phCSV('symbol,date,close\nBIIB,2026-10-29,10\nABOS,2026-10-30,8','ABOS'));
assert.throws(()=>phValidate([['2026-11-01',1],['2027-01-01',2]]));
assert.throws(()=>phValidate([['2026-10-31',1],['2026-10-31',2]]));
"""
    p=subprocess.run(['node','-'],input=code+fixture,text=True,capture_output=True)
    self.assertEqual(p.returncode,0,p.stderr)
if __name__=='__main__':unittest.main()
