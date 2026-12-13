import unittest
from actions_runtime import summarize, collect

def job(id=1, **overrides):
    j = dict(id=id, labels=['ubuntu-latest'], runner_name='runner',
             status='completed', conclusion='success',
             started_at='2026-12-13T10:00:00Z', completed_at='2026-12-13T10:01:01Z')
    j.update(overrides)
    return j

class RuntimeTests(unittest.TestCase):
    def test_round_per_job(self):
        r = summarize([('unit', job()), ('unit', job(2, completed_at='2026-12-13T10:01:00Z'))])[0]
        self.assertEqual((r['jobs'],r['minutes']), (2,3))
    def test_skip_and_unknown(self):
        r = summarize([('unit',job(conclusion='skipped')),('unit',job(2,runner_name=None)),('unit',job(3,status='in_progress')),('unit',job(4,completed_at='bad'))])[0]
        self.assertEqual((r['minutes'],r['unknown'],r['not_started']), (0,3,1))
    def test_duplicate(self):
        with self.assertRaises(ValueError): summarize([('x',job()),('x',job())])
    def test_attempts(self):
        class Fake:
            def get(self,path): return dict(run_attempt=2,name='unit')
            def pages(self,path,key):
                return [job(int(path.split('/')[-2]))]
        self.assertEqual(collect(Fake(),[42])[0]['minutes'],4)
    def test_changed_attempt(self):
        class Fake:
            n=0
            def get(self,path):
                self.n+=1
                return dict(run_attempt=self.n,name='unit')
            def pages(self,path,key): return [job()]
        with self.assertRaises(RuntimeError): collect(Fake(),[42])
