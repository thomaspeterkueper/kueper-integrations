import unittest
import uuid
import test_base_resolver as fixtures
from rounds import open_round,join_round,close_round
from base_resolver import resolve_pinned

class RoundTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.BaseTests(); f.setUp(); self.addCleanup(f.doCleanups)
        self.f=f.f; self.task=f.task; self.ref=f.ref
    def open(self):
        return open_round(self.f.w,self.f.reg,'demo','example/demo',self.ref)
    def join(self,r,task=None):
        return join_round(self.f.w,self.f.reg,task or self.task,r['id'])
    def test_shared_base_after_advance(self):
        r=self.open(); self.join(r)
        self.f.git('add','a'); self.f.git('commit','-qm','next')
        self.f.git('update-ref',self.ref,self.f.git('rev-parse','HEAD').decode().strip())
        self.assertEqual(self.open(),r)
        second=dict(self.task,id=str(uuid.uuid4()))
        self.assertEqual(self.join(r,second),r['base_sha'])
        self.assertEqual(resolve_pinned(self.f.w,self.f.reg,second),r['base_sha'])
    def test_idempotent(self):
        r=self.open(); self.assertEqual(self.join(r),self.join(r))
    def test_closed_round(self):
        r=self.open(); self.join(r)
        self.assertTrue(close_round(self.f.w,'demo',r['id']))
        self.assertFalse(close_round(self.f.w,'demo',r['id']))
        with self.assertRaises(ValueError): self.join(r)
        self.assertNotEqual(self.open()['id'],r['id'])
        self.assertEqual(resolve_pinned(self.f.w,self.f.reg,self.task),r['base_sha'])
    def test_declared_conflict(self):
        r=self.open()
        with self.assertRaises(ValueError): self.join(r,dict(self.task,base_sha='b'*40))
    def test_unauthorized(self):
        r=self.open()
        with self.assertRaises(ValueError): self.join(r,dict(self.task,status='pending'))
    def test_no_reassignment(self):
        r=self.open(); self.join(r); close_round(self.f.w,'demo',r['id'])
        with self.assertRaises(ValueError): self.join(self.open())
