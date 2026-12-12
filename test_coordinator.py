import sys, unittest
import test_patch_store
from coordinator import Coordinator

class TestCoordinator(unittest.TestCase):
    def setUp(self):
        self.f=test_patch_store.TestPatchStore(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.c=Coordinator(self.f.path); self.addCleanup(self.c.close)
    def submit(self):
        return self.c.submit(self.f.base,self.f.patch('a','new'),'test',['a'])
    def prepare(self):
        return self.c.prepare(self.f.repo,self.f.base,'operator')
    def test_roundtrip(self):
        key=self.submit(); self.assertEqual(self.submit(),key); r=self.prepare(); self.assertEqual(r['items'],[key]); self.assertTrue(r['token']); self.assertIsNone(self.prepare()['token'])
        ev=self.c.test(self.f.repo,r['token'],[sys.executable,'-c','from pathlib import Path; assert Path("a").read_text().strip()=="new"']);self.assertEqual(ev['exit_code'],0);self.assertEqual(ev['tree'],r['tree']);self.assertEqual(self.c.status()['batches'][0]['state'],'PREPARING')
    def test_failed_local(self):
        self.submit();r=self.prepare();ev=self.c.test(self.f.repo,r['token'],[sys.executable,'-c','raise SystemExit(7)']);self.assertEqual(ev['exit_code'],7);self.assertEqual(self.c.status()['queue'][0]['state'],'QUEUED')
    def test_abandon_recover(self):
        self.submit();r=self.prepare();self.assertTrue(self.c.abandon(r['token']));self.assertNotEqual(self.prepare()['token'],r['token']);self.assertRaises(ValueError,self.c.test,self.f.repo,r['token'],[sys.executable,'-V'])
    def test_timeout(self):
        self.submit();r=self.prepare();ev=self.c.test(self.f.repo,r['token'],[sys.executable,'-c','import time; time.sleep(2)'],timeout=.05);self.assertEqual(ev['exit_code'],124)
