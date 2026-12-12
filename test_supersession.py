import unittest
import test_validated_handoff as fixtures
from supersession import replace

class SupersessionTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.PilotTests(); f.setUp(); self.addCleanup(f.doCleanups)
        self.f=f
        self.old=f.w.submit('demo',f.base,f.patch,'operator',['a'])
        (f.repo/'b').write_text('unrelated\n')
        f.git('add','b'); f.git('commit','-qm','advance')
        self.base=f.git('rev-parse','HEAD').decode().strip()
    def replace(self,**kw):
        return replace(self.f.w,'demo',self.old,self.base,self.f.patch,['a'],actor='operator',reason='new base',**kw)
    def test_history_and_idempotence(self):
        new=self.replace(); self.assertEqual(self.replace(),new)
        with self.f.w.coordinator('demo') as c:
            states={r['id']:r['state'] for r in c.status()['queue']}
            self.assertEqual(states,{self.old:'SUPERSEDED',new:'QUEUED'})
            self.assertEqual(c.gate.db.execute('SELECT old_id,new_id FROM package_supersessions').fetchone(),(self.old,new))
    def test_active_batch(self):
        with self.f.w.coordinator('demo') as c:
            self.assertTrue(c.gate.acquire('owner',[self.old]))
        with self.assertRaises(ValueError): self.replace()
    def test_dependency(self):
        self.f.w.submit('demo',self.f.base,self.f.patch,'dependent',['a'],[self.old])
        with self.assertRaises(ValueError): self.replace()
    def test_linked_task(self):
        with self.f.w.coordinator('demo') as c:
            c.gate.db.execute('CREATE TABLE ecosystem_links(task_id TEXT,queue_id TEXT)')
            c.gate.db.execute('INSERT INTO ecosystem_links VALUES(?,?)',(self.f.task['id'],self.old))
        with self.assertRaises(ValueError): self.replace()
    def test_invalid_patch(self):
        with self.assertRaises(ValueError):
            replace(self.f.w,'demo',self.old,self.base,b'bad',['a'],actor='operator',reason='new base')
    def test_merged(self):
        with self.f.w.coordinator('demo') as c:
            c.gate.db.execute("UPDATE queue SET state='MERGED' WHERE id=?",(self.old,))
        with self.assertRaises(ValueError): self.replace()
