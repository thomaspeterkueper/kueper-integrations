import unittest, copy
from github_evidence import Policy, assess, GitHub
class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.sha='a'*40;self.base='b'*40
        self.pr={'head':{'sha':self.sha},'base':{'sha':self.base},'state':'open','draft':False,'mergeable':True}
        self.check={'id':1,'name':'unit','app':{'id':42},'head_sha':self.sha,'status':'completed','conclusion':'success'}
        self.status={'id':2,'context':'Vercel','creator':{'login':'vercel[bot]'},'state':'success'}
        self.policy=Policy(((42,'unit'),),(('vercel[bot]','Vercel'),))
    def run_check(self,checks=None,statuses=None,after=None):
        return assess((self.pr,[self.check] if checks is None else checks,[self.status] if statuses is None else statuses,self.pr if after is None else after),self.sha,self.base,self.policy)['eligible_for_review']
    def test_green(self): self.assertTrue(self.run_check())
    def test_bad_conclusions(self):
        for c in ('skipped','neutral','failure','cancelled',None):
            with self.subTest(c=c): self.assertFalse(self.run_check([dict(self.check,conclusion=c)]))
    def test_missing(self): self.assertFalse(self.run_check([]))
    def test_wrong_sha(self): self.assertFalse(self.run_check([dict(self.check,head_sha='c'*40)]))
    def test_wrong_app(self): self.assertFalse(self.run_check([dict(self.check,app={'id':43})]))
    def test_ambiguous(self): self.assertFalse(self.run_check([self.check,dict(self.check,id=3)]))
    def test_head_changed(self): self.assertFalse(self.run_check(after=dict(self.pr,head={'sha':'c'*40})))
    def test_base_changed(self): self.assertFalse(self.run_check(after=dict(self.pr,base={'sha':'c'*40})))
    def test_draft(self): self.assertFalse(self.run_check(after=dict(self.pr,draft=True)))
    def test_status_latest(self): self.assertFalse(self.run_check(statuses=[dict(self.status,state='pending'),self.status]))
    def test_status_spoof(self): self.assertFalse(self.run_check(statuses=[dict(self.status,creator={'login':'other'})]))
    def test_empty_policy(self):
        with self.assertRaises(ValueError): Policy(())
    def test_pagination(self):
        g=GitHub('owner/repo');g.get=lambda path: list(range(100)) if path.endswith('page=1') else [100]
        self.assertEqual(len(g.pages('/test')),101)
