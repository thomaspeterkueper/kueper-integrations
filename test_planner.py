import unittest
from gate import Gate
from planner import plan,reserve
import test_patch_store

class TestPlanner(unittest.TestCase):
    def setUp(self):
        self.fixture=test_patch_store.TestPatchStore(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        f=self.fixture; self.g=Gate(f.path); self.addCleanup(self.g.db.close)
        self.args=(self.g,f.store,f.repo,f.base)
    def add(self,n='a',value='new',deps=None,**extra):
        f=self.fixture; ref=f.store.put(f.base,f.patch(n,value))
        return self.g.enqueue(dict(source=n,base_sha=f.base,patch_ref=ref,paths=[n],tests=[],depends_on=deps or [],**extra))
    def test_dependency_order(self):
        a=self.add(); b=self.add('b',deps=[a]); r=plan(*self.args); self.assertEqual(r['items'],[a,b]); self.assertEqual(len(r['combined']['items']),2)
    def test_missing_dependency(self):
        a=self.add(deps=['missing']); r=plan(*self.args); self.assertEqual(r['items'],[]); self.assertIn(a,r['deferred'])
    def test_conflict(self):
        a=self.add(value='one'); b=self.add(value='two'); r=plan(*self.args); self.assertEqual(len(r['items']),1); self.assertEqual(len(r['deferred']),1)
    def test_limit(self):
        a=self.add(); b=self.add('b',deps=[a]); r=plan(*self.args,limit=1); self.assertEqual(r['items'],[a]); self.assertIn(b,r['deferred'])
    def test_isolation(self):
        self.add(isolate=True); self.add('b'); self.assertEqual(len(plan(*self.args)['items']),1)
    def test_reserve_once(self):
        self.add(); self.assertIsNotNone(reserve(*self.args,'worker')['token']); self.assertIsNone(reserve(*self.args,'other')['token'])
    def test_duplicate_patch(self):
        self.add(); self.add(tag='another'); r=plan(*self.args); self.assertEqual(len(r['items']),2); self.assertEqual(len(r['combined']['items']),1)
# Do not discover imported fixture tests a second time.
