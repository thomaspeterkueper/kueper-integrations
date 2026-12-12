import unittest,tempfile,os
from dataclasses import replace
from unittest.mock import patch
from test_cache import Context,TestCache,review_plan
class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=os.path.join(self.tmp.name,'db');self.c=TestCache(self.path)
        self.ctx=Context('a'*40,*(['b'*64]*6));self.ev={'executed':True,'log_sha256':'c'*64}
    def tearDown(self): self.c.close();self.tmp.cleanup()
    def test_exact_persistent_hit(self):
        self.c.record(self.ctx,0,self.ev); other=TestCache(self.path)
        try: self.assertEqual(other.lookup(self.ctx)['scope'],'local-only')
        finally: other.close()
    def test_every_dimension_invalidates(self):
        self.c.record(self.ctx,0,self.ev)
        for field in self.ctx.__dataclass_fields__:
            with self.subTest(field=field): self.assertIsNone(self.c.lookup(replace(self.ctx,**{field:'d'*(40 if field=='tree' else 64)})))
    def test_failure_revokes_success(self):
        self.c.record(self.ctx,0,self.ev);self.assertFalse(self.c.record(self.ctx,1,self.ev));self.assertIsNone(self.c.lookup(self.ctx))
    def test_no_skipped_evidence(self):
        with self.assertRaises(ValueError): self.c.record(self.ctx,0,{'executed':False,'log_sha256':'c'*64})
    def test_unknown_fingerprint(self):
        with self.assertRaises(ValueError): self.c.lookup(replace(self.ctx,schema='unknown'))
    def test_expiry_and_clock_rollback(self):
        with patch('test_cache.time.time',return_value=100): self.c.record(self.ctx,0,self.ev)
        for now in (99,86501):
            with patch('test_cache.time.time',return_value=now): self.assertIsNone(self.c.lookup(self.ctx))
    def test_plan_deduplicates(self):
        self.c.record(self.ctx,0,self.ev);new=replace(self.ctx,suite='d'*64)
        self.assertEqual([x['action'] for x in review_plan([self.ctx,self.ctx,new],self.c)],['REUSE_LOCAL','RUN_LOCAL'])
    def test_boolean_exit_not_success(self):
        self.assertFalse(self.c.record(self.ctx,False,self.ev));self.assertIsNone(self.c.lookup(self.ctx))
