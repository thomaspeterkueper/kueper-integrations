import tempfile, unittest, uuid, subprocess
from pathlib import Path
from workspace import Workspace
from ecosystem_adapter import submit

class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name); repo=root/'repo'; repo.mkdir(); subprocess.run(['git','init','-q',str(repo)],check=True)
        self.w=Workspace(root/'state'); self.addCleanup(self.w.close); self.w.register('demo',repo,['true'])
        self.reg={'projects':[{'id':'demo','repository':'example/demo'}]}
        self.task=dict(id=str(uuid.uuid4()),target_project='demo',repository='example/demo',status='running',requires_owner_decision=False,base_sha='a'*40)
        self.patch=b'diff --git a/a b/a\n'
    def send(self,task=None,**kw): return submit(self.w,self.reg,task or self.task,self.patch,['a'],**kw)
    def test_duplicate_and_shared_patch(self):
        a=self.send(); self.assertEqual(a,self.send()); b=self.send(dict(self.task,id=str(uuid.uuid4())))
        self.assertEqual(a['queue_id'],b['queue_id'])
        with self.w.coordinator('demo') as c:
            self.assertEqual(c.gate.db.execute('select count(*) from ecosystem_links').fetchone()[0],2)
            self.assertEqual(len(c.status()['queue']),1)
    def test_wrong_project(self):
        with self.assertRaises(ValueError): self.send(dict(self.task,repository='wrong/repo'))
    def test_not_running(self):
        with self.assertRaises(ValueError): self.send(dict(self.task,status='pending'))
    def test_owner_decision(self):
        with self.assertRaises(ValueError): self.send(dict(self.task,requires_owner_decision=True))
    def test_different_policy(self): self.assertNotEqual(self.send()['queue_id'],self.send(isolate=True)['queue_id'])
