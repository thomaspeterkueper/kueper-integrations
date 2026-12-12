from contextlib import closing
import tempfile, pathlib, sqlite3, unittest
from backup import snapshot,restore
from workspace import Workspace
class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.p=pathlib.Path(self.tmp.name); self.root=self.p/'state'; w=Workspace(self.root); w.close()
    def test_roundtrip(self):
        snapshot(self.root,self.p/'backup'); restore(self.p/'backup',self.p/'restored'); w=Workspace(self.p/'restored'); self.assertEqual(w.status(),{}); w.close()
    def test_tamper(self):
        snapshot(self.root,self.p/'backup'); (self.p/'backup'/'registry.sqlite').write_bytes(b'bad'); self.assertRaises(ValueError,restore,self.p/'backup',self.p/'restored'); self.assertFalse((self.p/'restored').exists())
    def test_no_overwrite(self):
        snapshot(self.root,self.p/'backup'); self.assertRaises(ValueError,restore,self.p/'backup',self.root)
    def test_missing_project(self):
        with closing(sqlite3.connect(self.root/'registry.sqlite')) as db:
            with db: db.execute('INSERT INTO projects VALUES(?,?,?)',('noxia','/repo','[]'))
        self.assertRaises(ValueError,snapshot,self.root,self.p/'backup')
