import unittest,sys
from test_policy import select,run_plan
import test_coordinator

class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.p={'suites':{'docs':[sys.executable,'-V'],'full':[sys.executable,'-V'],'guard':[sys.executable,'-V']},'full':['full'],'always':['guard'],'rules':{'docs/':['docs']}}
    def test_docs(self): self.assertEqual(select(['docs/a.md'],self.p),['docs','guard'])
    def test_unknown(self): self.assertEqual(select(['docs/a.md','package.json'],self.p),['full','guard'])
    def test_empty(self): self.assertEqual(select([],self.p),['guard'])
    def test_bad_rule(self):
        self.p['rules']['docs/']=['missing']; self.assertRaises(ValueError,select,['docs/a'],self.p)
    def test_real_cache(self):
        f=test_coordinator.TestCoordinator();f.setUp();self.addCleanup(f.doCleanups);f.submit();r=f.prepare();ctx={k:'a'*64 for k in ('lockfiles','configuration','runtime','schema','security')}
        a=run_plan(f.c,f.f.repo,r['token'],self.p,ctx);self.assertEqual(a['paths'],['a']);self.assertTrue(a['passed']);self.assertTrue(all(x['action']=='RUN_LOCAL' for x in a['results']))
        b=run_plan(f.c,f.f.repo,r['token'],self.p,ctx);self.assertTrue(all(x['action']=='REUSE_LOCAL' for x in b['results']))
        ctx['runtime']='b'*64;c=run_plan(f.c,f.f.repo,r['token'],self.p,ctx);self.assertTrue(all(x['action']=='RUN_LOCAL' for x in c['results']))
    def test_failure(self):
        f=test_coordinator.TestCoordinator();f.setUp();self.addCleanup(f.doCleanups);f.submit();r=f.prepare();self.p['suites']['full']=[sys.executable,'-c','raise SystemExit(2)'];a=run_plan(f.c,f.f.repo,r['token'],self.p);self.assertFalse(a['passed']);self.assertEqual(len(a['results']),1)
