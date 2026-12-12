import unittest
import test_validated_handoff as fixtures
from base_resolver import pin_base, resolve_pinned
from pinned_handoff import submit_pinned

class BaseTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.PilotTests(); f.setUp(); self.addCleanup(f.doCleanups)
        self.f=f; self.task=dict(f.task,base_sha=None)
        f.git('remote','add','origin','https://github.com/example/demo.git')
        self.ref='refs/remotes/origin/main'
        f.git('update-ref',self.ref,f.base)
    def pin(self):
        return pin_base(self.f.w,self.f.reg,self.task,self.ref)
    def test_missing_base_pilot(self):
        self.assertEqual(self.pin(),self.f.base)
        result=submit_pinned(self.f.w,self.f.reg,self.task['id'],'worker',self.f.token,
            lambda _:dict(self.task),self.f.patch,['a'])
        self.assertTrue(result['queue_id'])
    def test_ref_advance_keeps_pin(self):
        self.pin()
        self.f.git('add','a'); self.f.git('commit','-qm','next')
        self.f.git('update-ref',self.ref,self.f.git('rev-parse','HEAD').decode().strip())
        self.assertEqual(self.pin(),self.f.base)
    def test_missing_pin(self):
        with self.assertRaises(ValueError): resolve_pinned(self.f.w,self.f.reg,self.task)
    def test_wrong_remote(self):
        self.f.git('remote','set-url','origin','https://github.com/example/other.git')
        with self.assertRaises(ValueError): self.pin()
    def test_declared_conflict(self):
        self.pin(); self.task['base_sha']='a'*40
        with self.assertRaises(ValueError): self.pin()
    def test_not_allowed(self):
        self.task['payload']={}
        with self.assertRaises(ValueError): self.pin()
