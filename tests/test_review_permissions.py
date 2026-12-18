import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import review_center as rc

def event(uid=51,login='example'):
    sender=dict(id=uid,login=login,type='User')
    return dict(action='opened',sender=sender,repository=dict(id=int(rc.REPO_ID),owner=dict(id=int(rc.OWNER_ID)),full_name=rc.REPO),issue=dict(title=rc.ISSUE_TITLE,user=sender.copy(),number=8,created_at='2026-01-02T00:00:00Z'))
class Access(unittest.TestCase):
    def test_owner_default(self):
        a=rc.authorized_issue(event(77214521,'hg2556'),'hg2556','77214521','hg2556','')
        self.assertEqual(a['account_id'],'77214521')
    def test_delegate(self):
        self.assertEqual(rc.authorized_issue(event(),'example','51','example','85,51')['issue'],8)
    def test_denied_and_revoked(self):
        for ids in ('','151','51,','52','51, 85','*'):
            with self.assertRaises(ValueError):rc.authorized_issue(event(),'example','51','example',ids)
    def test_name_is_not_authority(self):
        with self.assertRaises(ValueError):rc.authorized_issue(event(51,'hg2556'),'hg2556','51','hg2556','')
    def test_rerun(self):
        with self.assertRaises(ValueError):rc.authorized_issue(event(),'example','51','other','51')
    def test_wrong_sender(self):
        ev=event();ev['issue']['user']['id']=99
        with self.assertRaises(ValueError):rc.authorized_issue(ev,'example','51','example','51')
    def test_wrong_repo(self):
        ev=event();ev['repository']['id']=99
        with self.assertRaises(ValueError):rc.authorized_issue(ev,'example','51','example','51')
    def test_edited(self):
        ev=event();ev['action']='edited'
        with self.assertRaises(ValueError):rc.authorized_issue(ev,'example','51','example','51')
    def test_injected_reviewer(self):
        payload=dict(schema=1,file='review-123456789-abcd.json',head='demo',items=[dict(label='item',values={},reviewer='hg2556')])
        with self.assertRaises(ValueError):rc.parse_issue('```json\n'+json.dumps(payload)+'\n```')
