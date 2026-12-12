import unittest
from check_groups import group

class GroupTests(unittest.TestCase):
    def setUp(self):
        self.r={'schema':1,'checks':[
            dict(id='a',events=['pull_request'],paths=['config.ts'],argv=['pnpm','test','a'],setup='node24-pnpm10',legacy_context='A',share_setup=True,deduplicate=True),
            dict(id='b',events=['pull_request'],paths=['config.ts'],argv=['pnpm','test','b'],setup='node24-pnpm10',legacy_context='B',share_setup=True,deduplicate=True)]}
    def group(self):
        return group(self.r,'pull_request',['config.ts'])
    def test_share(self):
        g=self.group(); self.assertEqual(g['planned_setups'],1); self.assertEqual(g['planned_commands'],2)
    def test_dedup(self):
        self.r['checks'][1]['argv']=self.r['checks'][0]['argv']
        g=self.group(); self.assertEqual(g['avoided_commands'],1)
        self.assertEqual(g['groups'][0]['commands'][0]['legacy_contexts'],['A','B'])
    def test_distinct_setup(self):
        self.r['checks'][1]['setup']='node24-pnpm10.28.0'
        self.assertEqual(self.group()['planned_setups'],2)
    def test_no_default_sharing(self):
        del self.r['checks'][1]['share_setup']
        self.assertEqual(self.group()['planned_setups'],2)
    def test_no_default_dedup(self):
        self.r['checks'][1]['argv']=self.r['checks'][0]['argv']
        del self.r['checks'][1]['deduplicate']
        self.assertEqual(self.group()['planned_commands'],2)
    def test_unknown_diff(self):
        g=group(self.r,'pull_request',None)
        self.assertTrue(g['conservative_fallback']); self.assertEqual(g['selected_checks'],2)
    def test_not_authorized(self):
        self.assertFalse(self.group()['publication_authorized'])
    def test_invalid_setup(self):
        self.r['checks'][0]['setup']=''
        with self.assertRaises(ValueError): self.group()
