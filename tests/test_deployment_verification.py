import hashlib,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import master_check as m

class Verification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.site=Path(self.tmp.name);(self.site/'data').mkdir()
        (self.site/'index.html').write_text('<html><head></head><body>Atlas</body></html>')
        for n in m.METRICS:(self.site/n).write_text(json.dumps({'runs':[{'id':'123'}]}))
        with patch.dict(os.environ,{'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'2','AD_BASE':'a'*40}):
            m.stamp_release(self.site)
        files={p.relative_to(self.site).as_posix():m.digest(p.read_bytes()) for p in self.site.rglob('*') if p.is_file()}
        (self.site/'manifest.json').write_text(json.dumps(files))
        self.remote={p.relative_to(self.site).as_posix():p.read_bytes() for p in self.site.rglob('*') if p.is_file()}
        self.remote['']=self.remote['index.html']
        self.receipt,self.manifest,self.files=m.local_release(self.site,'123','2')
    def fetch(self,b,p,n):return self.remote[p]
    def once(self):return m.verify_once(m.LIVE,self.receipt,self.manifest,self.files,'nonce',self.fetch)
    def test_exact(self):self.assertEqual(self.once(),'verified')
    def test_minified_html(self):
        self.remote['']=b'<html><head><META content=123-2 name=atlas-release></head></html>'
        self.assertEqual(self.once(),'verified')
    def test_wrong_attempt(self):
        with self.assertRaisesRegex(ValueError,'run/attempt mismatch'):m.local_release(self.site,'123','1')
    def test_stale_receipt(self):
        self.remote['deployment.json']=b'{"release_id":"122-1"}'
        with self.assertRaises(m.ProbeIssue) as ctx:self.once()
        self.assertEqual(ctx.exception.status,'pending')
    def test_integrity(self):
        self.remote['data/master.json']=b'{}'
        with self.assertRaises(m.ProbeIssue) as ctx:self.once()
        self.assertEqual(ctx.exception.status,'integrity_mismatch')
    def test_manifest(self):
        self.remote['manifest.json']=b'{}'
        with self.assertRaises(m.ProbeIssue) as ctx:self.once()
        self.assertEqual(ctx.exception.status,'integrity_mismatch')
    def test_homepage(self):
        self.remote['']=b'<html></html>'
        with self.assertRaises(m.ProbeIssue) as ctx:self.once()
        self.assertEqual(ctx.exception.status,'integrity_mismatch')
    def test_network_recovery(self):
        def fetch(base,path,nonce):
            if not hasattr(self,'tried'):self.tried=True;raise TimeoutError('test')
            return self.fetch(base,path,nonce)
        self.assertTrue(m.probe(m.LIVE,self.site,'123','2',(0,0),fetch,lambda _:None))
    def test_exhaustion_fails(self):
        self.remote['deployment.json']=b'{"release_id":"old"}'
        with self.assertRaisesRegex(RuntimeError,'Publication pending'):
            m.probe(m.LIVE,self.site,'123','2',(0,0),self.fetch,lambda _:None)
    def test_no_receipt(self):
        (self.site/'deployment.json').unlink()
        with self.assertRaises(FileNotFoundError):m.local_release(self.site,'123','2')
    def test_source_retry_respects_server_delay(self):
        import io,urllib.error
        import build_unified_intelligence as u
        transient=urllib.error.HTTPError('https://example.org/rss',503,'Unavailable',{'Retry-After':'2'},None)
        with patch.object(u.urllib.request,'urlopen',side_effect=[transient,io.BytesIO(b'<rss/>')]) as request,patch.object(u.time,'sleep') as pause:
            self.assertEqual(u.fetch_feed('https://example.org/rss'),b'<rss/>')
            self.assertEqual(request.call_count,2);pause.assert_called_once_with(2)
        restricted=urllib.error.HTTPError('https://example.org/rss',403,'Forbidden',{},None)
        with patch.object(u.urllib.request,'urlopen',side_effect=restricted) as request:
            with self.assertRaises(urllib.error.HTTPError):u.fetch_feed('https://example.org/rss')
            self.assertEqual(request.call_count,1)
    def test_workflow_contract(self):
        s=Path('.github/workflows/update_pipeline.yml').read_text()
        self.assertEqual(s.count('group: ad-platform'),2)
        self.assertIn('!inputs.verify_only',s)
        verify=s.split('  verify-existing-release:',1)[1]
        self.assertNotIn('pipeline.py ingestion',verify)
        self.assertNotIn('pages: write',verify)
        self.assertIn('github.triggering_actor',verify)
        self.assertIn('actions: read',verify)

if __name__=='__main__':unittest.main()
