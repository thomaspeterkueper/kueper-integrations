import unittest
from datetime import datetime, timezone, timedelta
from worker_bridge import handoff, task_report
import test_ecosystem_adapter as fixtures
import uuid

class BridgeTests(unittest.TestCase):
    def setUp(self):
        fixture=fixtures.AdapterTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.w,self.reg,self.task,self.patch=fixture.w,fixture.reg,fixture.task,fixture.patch
        self.now=datetime.now(timezone.utc)
        self.token=str(uuid.uuid4())
        self.task.update(lease_owner='worker',lease_token=self.token,
                         lease_expires_at=(self.now+timedelta(minutes=5)).isoformat(),
                         payload={'allow_repository_changes':True})
    def send(self):
        return handoff(self.w,self.reg,self.task['id'],'worker',self.token,
                       lambda _:self.task,self.patch,['a'],clock=lambda:self.now)
    def test_valid_and_report(self):
        result=self.send()
        self.assertEqual(result,self.send())
        report=task_report(self.w,'demo',self.task['id'])
        self.assertEqual(report['packages'],[{'queue_id':result['queue_id'],'state':'QUEUED'}])
        self.assertFalse(report['completion_authorized'])
        self.assertNotIn(self.token,str(report))
    def test_expired(self):
        self.task['lease_expires_at']=self.now.isoformat()
        with self.assertRaises(ValueError): self.send()
    def test_wrong_owner(self):
        self.task['lease_owner']='other'
        with self.assertRaises(ValueError): self.send()
    def test_wrong_token(self):
        self.task['lease_token']=str(uuid.uuid4())
        with self.assertRaises(ValueError): self.send()
    def test_not_allowed(self):
        self.task['payload']={}
        with self.assertRaises(ValueError): self.send()
    def test_empty_report(self):
        self.assertEqual(task_report(self.w,'demo',self.task['id'])['packages'],[])
    def test_read_failure(self):
        def fail(_): raise OSError('unavailable')
        with self.assertRaises(OSError):
            handoff(self.w,self.reg,self.task['id'],'worker',self.token,fail,self.patch,['a'])
        self.assertEqual(task_report(self.w,'demo',self.task['id'])['packages'],[])
