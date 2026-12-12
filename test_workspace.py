import sys, tempfile, unittest, sqlite3
import test_patch_store
from workspace import Workspace

class TestWorkspace(unittest.TestCase):
    def setUp(self):
        self.a=test_patch_store.TestPatchStore(); self.a.setUp(); self.addCleanup(self.a.doCleanups)
        self.b=test_patch_store.TestPatchStore(); self.b.setUp(); self.addCleanup(self.b.doCleanups)
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=tmp.name
        self.w=Workspace(self.root); self.addCleanup(self.w.close)
        self.cmd=[sys.executable,'-c','from pathlib import Path; assert Path("a").read_text().strip()=="new"']
        self.w.register('noxia',self.a.repo,self.cmd); self.w.register('ssf',self.b.repo,self.cmd)
    def submit(self,name,f): return self.w.submit(name,f.base,f.patch('a','new'),'test',['a'])
    def test_isolation_and_roundtrip(self):
        k=self.submit('noxia',self.a); self.assertEqual(self.w.status()['ssf']['queue'],[])
        self.submit('ssf',self.b); a=self.w.prepare('noxia',self.a.base,'agent'); b=self.w.prepare('ssf',self.b.base,'agent'); self.assertEqual(a['items'],[k]); self.assertTrue(b['token']); self.assertNotEqual(a['token'],b['token']); self.assertEqual(self.w.test('noxia',a['token'])['exit_code'],0)
        with self.assertRaises(ValueError): self.w.test('ssf',a['token'])
    def test_global_compute_lock(self):
        other=Workspace(self.root); self.addCleanup(other.close)
        with self.w.compute_slot():
            with self.assertRaises(RuntimeError):
                with other.compute_slot(): pass
        with other.compute_slot(): pass
    def test_registry_persistent(self):
        other=Workspace(self.root); self.addCleanup(other.close); self.assertEqual(other.project('ssf')[1],self.cmd)
    def test_duplicate_repo(self):
        with self.assertRaises(sqlite3.IntegrityError): self.w.register('alias',self.a.repo,self.cmd)
    def test_unknown_project(self):
        with self.assertRaises(KeyError): self.w.prepare('unknown',self.a.base,'agent')
    def test_non_root(self):
        import pathlib
        p=pathlib.Path(self.a.repo)/'nested';p.mkdir()
        with self.assertRaises(ValueError): self.w.register('nested',p,self.cmd)
