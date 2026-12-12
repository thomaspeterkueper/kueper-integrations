import tempfile, unittest
from unittest.mock import patch
from publication import Publication
from cost import configure
from github_evidence import Policy
H='a'*40; B='b'*40
class Client:
    def __init__(self,repo): pass
    def collect(self,pr,sha):
        p={'head':{'sha':H},'base':{'sha':B},'state':'open','draft':False,'mergeable':True}
        return p,[{'name':'ci','app':{'id':1},'head_sha':H,'status':'completed','conclusion':'success'}],[],p
class Tests(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory();self.p=Publication(self.tmp.name);configure(self.p.db,10000000,0);self.p.set_billing_hold(False,'test fixture',operator_confirmed=True)
    def tearDown(self): self.p.close();self.tmp.cleanup()
    def reserve(self): return self.p.reserve('a/b',1,H,B,approved=True,estimate=100)
    def test_requires_approval(self):
        with self.assertRaises(ValueError): self.p.reserve('a/b',1,H,B)
    def test_cross_project_lock(self):
        self.reserve(); other=Publication(self.tmp.name)
        try: self.assertIsNone(other.reserve('c/d',2,H,B,approved=True,estimate=100))
        finally: other.close()
    def test_rolling_limit(self):
        with patch('publication.time.time',return_value=10000):
            t=self.reserve();self.p.reconcile(t,operator_confirmed_terminal=True,reason='terminal checked')
        with patch('publication.time.time',return_value=13599): self.assertIsNone(self.reserve())
        with patch('publication.time.time',return_value=13600): self.assertIsNotNone(self.reserve())
    def test_no_expiry_on_unknown_remote(self):
        with patch('publication.time.time',return_value=10000): self.reserve()
        with patch('publication.time.time',return_value=20000): self.assertIsNone(self.reserve())
    def test_verified(self):
        t=self.reserve();self.assertTrue(self.p.verify(t,Policy(((1,'ci'),)),Client)['eligible_for_review']);self.assertEqual(self.p.candidate(t)[-1],'VERIFIED')
    def test_missing_check(self):
        t=self.reserve();self.assertFalse(self.p.verify(t,Policy(((1,'other'),)),Client)['eligible_for_review']);self.assertEqual(self.p.candidate(t)[-1],'RESERVED')
    def test_manual_close_required(self):
        t=self.reserve()
        with self.assertRaises(ValueError): self.p.reconcile(t)
