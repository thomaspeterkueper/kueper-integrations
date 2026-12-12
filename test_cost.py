import tempfile, unittest
from publication import Publication
from cost import configure,status,settle
from workspace import Workspace
from backup import snapshot,restore
from pathlib import Path
class CostTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Publication(self.tmp.name);self.addCleanup(lambda: self.p.close());self.p.set_billing_hold(False,'test fixture',operator_confirmed=True)
    def reserve(self,n=100):return self.p.reserve('a/b',1,'a'*40,'b'*40,approved=True,estimate=n)
    def test_unconfigured(self): self.assertIsNone(self.reserve())
    def test_budget(self):
        configure(self.p.db,1000,950);self.assertIsNone(self.reserve());self.assertEqual(status(self.p.db)['pending'],0)
    def test_atomic(self):
        configure(self.p.db,1000,0);t=self.reserve();self.assertIsNotNone(t);self.assertEqual(status(self.p.db)['pending'],100);self.assertIsNone(self.reserve());self.assertEqual(status(self.p.db)['pending'],100)
    def test_settlement(self):
        configure(self.p.db,1000,0);t=self.reserve();self.assertRaises(ValueError,settle,self.p.db,t,150,'invoice');self.p.reconcile(t,operator_confirmed_terminal=True,reason='terminal');settle(self.p.db,t,150,'invoice');self.assertEqual(status(self.p.db)['available'],850);self.assertRaises(ValueError,settle,self.p.db,t,150,'duplicate')
    def test_bad_values(self):
        for n in (-1,True,0,1.5):
            with self.assertRaises(ValueError): self.reserve(n)
    def test_backup(self):
        configure(self.p.db,1000,0);self.reserve();w=Workspace(self.tmp.name);w.close();self.p.close()
        # no writers during snapshot
        with tempfile.TemporaryDirectory() as d:
            snapshot(self.tmp.name,Path(d)/'backup');restore(Path(d)/'backup',Path(d)/'restored');q=Publication(Path(d)/'restored')
            try:self.assertEqual(status(q.db)['pending'],100)
            finally:q.close()
        self.p=Publication(self.tmp.name)
