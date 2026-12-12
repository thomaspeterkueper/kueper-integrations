import tempfile, unittest, threading
from gate import Gate
class TestGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=self.tmp.name+'/gate.db'; self.g=Gate(self.path)
        self.payload=dict(source='test',base_sha='a'*40,patch_ref='patch',paths=['a'],tests=[]); self.item=self.g.enqueue(self.payload)
    def tearDown(self): self.g.db.close(); self.tmp.cleanup()
    def test_duplicate(self): self.assertEqual(self.item,self.g.enqueue(self.payload)); self.assertEqual(1,self.g.db.execute('select count(*) from queue').fetchone()[0])
    def test_race(self):
        barrier=threading.Barrier(2); results=[]
        def worker():
            g=Gate(self.path); barrier.wait(); results.append(g.acquire('agent',[self.item])); g.db.close()
        ts=[threading.Thread(target=worker) for _ in range(2)]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertEqual(1,sum(x is not None for x in results))
    def test_rate(self):
        t=self.g.acquire('agent',[self.item]); self.assertTrue(self.g.start(t,'a'*40)); self.assertTrue(self.g.record_result(t,'a'*40,False,'run failed')); self.assertIsNone(self.g.acquire('agent',[self.item]))
    def test_fence(self):
        t=self.g.acquire('agent',[self.item]); self.g.db.execute('update batches set expires=0'); u=self.g.acquire('other',[self.item]); self.assertFalse(self.g.start(t,'a'*40)); self.assertTrue(self.g.start(u,'a'*40))
    def test_merge(self):
        t=self.g.acquire('agent',[self.item]); self.assertTrue(self.g.start(t,'a'*40)); self.assertFalse(self.g.merged(t,'a'*40)); self.assertFalse(self.g.record_result(t,'b'*40,True,'run')); self.assertTrue(self.g.record_result(t,'a'*40,True,'run')); self.assertTrue(self.g.merged(t,'a'*40))
    def test_active_ci(self):
        t=self.g.acquire('agent',[self.item]); self.g.start(t,'a'*40); self.g.db.execute('update batches set expires=0,started=0'); self.assertIsNone(self.g.acquire('other',[self.item]))
if __name__=='__main__': unittest.main()
