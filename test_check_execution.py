import unittest
import tempfile
import sys
from pathlib import Path
from check_execution import execute,estimate,Timings
from check_groups import group

class ExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.t=Timings(self.root/'timings.sqlite'); self.addCleanup(self.t.close)
        self.setup=[sys.executable,'-c','from pathlib import Path; Path("setup").write_text("ok")']
        self.cmd=[sys.executable,'-c','from pathlib import Path; assert Path("setup").read_text()=="ok"; Path("ran").write_text("ok")']
        self.r={'schema':1,'checks':[dict(id=i,events=['pull_request'],paths=['a'],argv=self.cmd,setup='python',legacy_context=i,share_setup=True,deduplicate=True) for i in ('a','b')]}
        self.p={'python':dict(trusted_local=True,environment_id='synthetic-python',setup_argv=self.setup,allowed_argv=[self.setup,self.cmd])}
    def run_checks(self,**kw):
        return execute(self.r,self.p,'pull_request',['a'],self.root,self.t,**kw)
    def test_real_execution(self):
        r=self.run_checks(trusted=True)
        self.assertTrue(r['success']); self.assertEqual(len(r['results']),1)
        self.assertEqual((self.root/'ran').read_text(),'ok')
        self.assertEqual(r['results'][0]['check_ids'],['a','b'])
        self.assertFalse(r['publication_authorized'])
    def test_measurement(self):
        g=group(self.r,'pull_request',['a'])
        self.assertIsNone(estimate(g,self.p,self.t)['grouped_ms'])
        self.run_checks(trusted=True)
        e=estimate(g,self.p,self.t)
        self.assertEqual(e['separate_ms'],2*e['grouped_ms'])
    def test_denied(self):
        with self.assertRaises(ValueError): self.run_checks()
    def test_allowlist(self):
        self.p['python']['allowed_argv']=[]
        with self.assertRaises(ValueError): self.run_checks(trusted=True)
        self.assertFalse((self.root/'setup').exists())
    def test_failed_setup(self):
        fail=[sys.executable,'-c','raise SystemExit(2)']
        self.p['python']['setup_argv']=fail; self.p['python']['allowed_argv'].append(fail)
        r=self.run_checks(trusted=True)
        self.assertFalse(r['success']); self.assertFalse(r['results'][0]['executed'])
