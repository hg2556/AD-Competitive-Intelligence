import unittest,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import launch
class Atlas(unittest.TestCase):
    def test_token(self):
        with patch.dict('os.environ',CLOUDFLARE_WEB_ANALYTICS_TOKEN='<script>'):
            with self.assertRaises(ValueError):launch.build()
    def test_backup_changes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(launch,'site',Path(tmp)):
            p=Path(tmp)/'index.html'
            p.write_text('old')
            first=launch.hashes()
            p.write_text('new')
            self.assertNotEqual(first,launch.hashes())
    def test_owner(self):
        s=Path('.github/workflows/restore_atlas.yml').read_text()
        for t in ['github.actor_id == \'77214521\'','github.triggering_actor','refs/heads/main','sha256sum','launch.py --verify']:
            self.assertIn(t,s)
