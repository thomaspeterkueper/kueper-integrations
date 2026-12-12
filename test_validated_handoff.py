import unittest, tempfile, subprocess, uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta
from workspace import Workspace
from validated_handoff import submit_validated
from worker_bridge import task_report
from patch_validation import validate

class PilotTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        root=Path(tmp.name); self.repo=root/'repo'; self.repo.mkdir()
        def git(*args):
            return subprocess.check_output(['git','-C',str(self.repo),*args])
        self.git=git
        git('init','-q'); git('config','user.email','test@example.invalid'); git('config','user.name','Test')
        (self.repo/'a').write_text('old\n'); git('add','a'); git('commit','-qm','base')
        self.base=git('rev-parse','HEAD').decode().strip()
        (self.repo/'a').write_text('new\n'); self.patch=git('diff','--binary')
        self.w=Workspace(root/'state'); self.addCleanup(self.w.close)
        self.w.register('demo',self.repo,['true'])
        self.reg={'projects':[{'id':'demo','repository':'example/demo'}]}
        self.token=str(uuid.uuid4())
        self.task=dict(id=str(uuid.uuid4()),target_project='demo',repository='example/demo',
            status='running',requires_owner_decision=False,base_sha=self.base,
            lease_owner='worker',lease_token=self.token,
            lease_expires_at=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat(),
            payload={'allow_repository_changes':True})
    def send(self,paths=None,read=None):
        return submit_validated(self.w,self.reg,self.task['id'],'worker',self.token,
            read or (lambda _:dict(self.task)),self.patch,paths or ['a'])
    def test_pilot(self):
        before=self.git('status','--porcelain')
        result=self.send()
        self.assertEqual(result,self.send())
        self.assertEqual(self.git('status','--porcelain'),before)
        self.assertEqual(task_report(self.w,'demo',self.task['id'])['packages'][0]['state'],'QUEUED')
        batch=self.w.prepare('demo',self.base,'operator')
        self.assertTrue(batch['token'])
        self.assertEqual(self.w.test('demo',batch['token'])['exit_code'],0)
    def test_wrong_path(self):
        with self.assertRaises(ValueError): self.send(['b'])
    def test_missing_base(self):
        with self.assertRaises(ValueError): validate(self.repo,'a'*40,self.patch,['a'])
    def test_changed_task(self):
        calls=[]
        def read(_):
            calls.append(1)
            return dict(self.task,status='cancelled' if len(calls)>1 else 'running')
        with self.assertRaises(ValueError): self.send(read=read)
        self.assertEqual(task_report(self.w,'demo',self.task['id'])['packages'],[])
