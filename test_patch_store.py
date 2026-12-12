import tempfile, subprocess, pathlib, unittest
from patch_store import PatchStore, consolidate
class TestPatchStore(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.repo=pathlib.Path(self.tmp.name)/'repo'; self.repo.mkdir()
        self.git('init','-q'); self.git('config','user.email','test@example.invalid'); self.git('config','user.name','Test')
        for n in ('a','b'): (self.repo/n).write_text('old\n')
        self.git('add','.'); self.git('commit','-qm','base'); self.base=self.git('rev-parse','HEAD').decode().strip()
        self.path=pathlib.Path(self.tmp.name)/'store.db'; self.store=PatchStore(self.path); self.addCleanup(lambda:self.store.close())
    def git(self,*a): return subprocess.check_output(['git','-C',str(self.repo),*a])
    def patch(self,n,value):
        (self.repo/n).write_text(value+'\n'); p=self.git('diff','--binary'); self.git('restore',n); return p
    def test_persistent_dedup(self):
        p=self.patch('a','new'); k=self.store.put(self.base,p); self.assertEqual(k,self.store.put(self.base,p))
        other=PatchStore(self.path); self.assertEqual(other.get(k),(self.base,p)); other.close()
    def test_combine_isolated(self):
        keys=[self.store.put(self.base,self.patch(n,'new')) for n in ('a','b')]
        result=consolidate(self.repo,self.store,self.base,keys)
        self.assertIn(b'diff --git a/a b/a',result['patch']); self.assertIn(b'diff --git a/b b/b',result['patch'])
        self.assertEqual(self.git('status','--porcelain'),b''); self.assertEqual(self.git('rev-parse','HEAD').decode().strip(),self.base)
        self.assertEqual(result['tree'],consolidate(self.repo,self.store,self.base,keys)['tree'])
    def test_conflict(self):
        keys=[self.store.put(self.base,self.patch('a',v)) for v in ('one','two')]
        with self.assertRaises(ValueError): consolidate(self.repo,self.store,self.base,keys)
        self.assertEqual(self.git('status','--porcelain'),b'')
    def test_wrong_base(self):
        k=self.store.put('0'*40,self.patch('a','new'))
        with self.assertRaisesRegex(ValueError,'different base'): consolidate(self.repo,self.store,self.base,[k])
    def test_corruption(self):
        k=self.store.put(self.base,self.patch('a','new'))
        with self.store.db: self.store.db.execute('UPDATE patches SET content=? WHERE id=?',(b'bad',k))
        with self.assertRaisesRegex(ValueError,'integrity'): self.store.get(k)
