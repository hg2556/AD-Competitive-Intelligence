import sys,unittest,tempfile,os,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import review_center as rc

class Review(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name);(root/'data').mkdir();(root/'config').mkdir()
        for k,v in dict(DATA=root/'data',CONFIG=root/'config',INDEX=root/'index.html',DESK=root/'data/review_desk.json',LOG=root/'data/review_history.json').items():
            scope=patch.object(rc,k,v);scope.start();self.addCleanup(scope.stop)
        env=patch.dict(os.environ,{'GITHUB_ACTIONS':'false'});env.start();self.addCleanup(env.stop)
        table={'headers':['Program ID','Candidate / asset',rc.STAGE,rc.STATUS,rc.DATE,rc.URL],'rows':[['A','Example','Phase 1','Baseline','2024-01-01','https://example.org']]}
        rc.INDEX.write_text('<script id="dataset">'+json.dumps({'AD Pipeline':table})+'</script>')
        rc.put(rc.DATA/'verified_update_history.json',dict(records=[]))
        self.r=dict(key='P-A',version='v1',pid='A',state='pending',title='Example',current=dict(zip(table['headers'][2:],table['rows'][0][2:])),proposal=dict(stage='Phase 1',status='Baseline'))
        self.item=dict(key='P-A',version='v1',action='approved',checked=True,reason='Synthetic test only',reviewer='Unit test',date='2025-01-01',source='https://example.org/study',values=dict(stage='Phase 2',status='Ongoing'),at='2025-01-02T00:00:00Z')
        self.write()
    def write(self,name='review-12345678.json',duplicate=False):
        head=rc.digest(rc.history());rc.put(rc.DESK,dict(head=head,rows=[self.r]))
        rc.put(rc.CONFIG/name,dict(file=name,schema=1,head=head,items=[self.item]*(2 if duplicate else 1)))
    def test_undo_and_replay(self):
        rc.apply();rc.apply()
        self.assertEqual(len(rc.history()['entries']),1)
        self.assertIn('Phase 2',rc.INDEX.read_text())
        self.r['state']='approved';self.item.update(action='undo',reverse=rc.history()['entries'][0]['id'])
        self.write('review-98765432.json');rc.apply()
        self.assertIn('Phase 1',rc.INDEX.read_text())
        self.assertEqual(len(rc.history()['entries']),2)
    def test_duplicate_is_atomic(self):
        self.write(duplicate=True)
        with self.assertRaises(ValueError):rc.apply()
        self.assertNotIn('Phase 2',rc.INDEX.read_text())
    def test_stale(self):
        self.item['version']='old';self.write()
        with self.assertRaises(ValueError):rc.apply()
    def test_owner(self):
        with patch.dict(os.environ,dict(GITHUB_ACTIONS='true',GITHUB_ACTOR='other',GITHUB_EVENT_NAME='push')):
            with self.assertRaises(ValueError):rc.apply()
    def test_confirmation(self):
        self.item['checked']=False;self.write()
        with self.assertRaises(ValueError):rc.apply()
    def test_older(self):
        self.item['date']='2020-01-01';self.write()
        with self.assertRaises(ValueError):rc.apply()
    def test_history(self):
        rc.apply();self.item['reason']='changed after publication';self.write()
        with self.assertRaises(ValueError):rc.apply()
