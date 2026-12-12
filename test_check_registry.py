import unittest
from check_registry import plan

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.r={'schema':1,'checks':[
            dict(id='a',events=['pull_request'],paths=['app/a/**','config.ts'],argv=['pnpm','test','a'],setup='node',legacy_context='A'),
            dict(id='b',events=['pull_request','push'],paths=['lib/b*','config.ts'],argv=['pnpm','test','b'],setup='node',legacy_context='B')]}
    def ids(self,event,paths,**kw):
        return [c['id'] for c in plan(self.r,event,paths,**kw)['checks']]
    def test_select(self):
        self.assertEqual(self.ids('pull_request',['app/a/deep/x.ts']),['a'])
    def test_shared_config(self):
        self.assertEqual(self.ids('pull_request',['config.ts']),['a','b'])
    def test_unknown_path(self):
        self.assertEqual(self.ids('pull_request',['unknown.ts']),['a','b'])
    def test_missing_diff(self):
        self.assertEqual(self.ids('pull_request',None),['a','b'])
    def test_main_event(self):
        self.assertEqual(self.ids('push',['config.ts'],branch='main'),['b'])
    def test_unknown_event(self):
        self.assertEqual(self.ids('workflow_dispatch',['config.ts']),['a','b'])
    def test_no_authorization(self):
        self.assertFalse(plan(self.r,'pull_request',['config.ts'])['publication_authorized'])
    def test_unsupported_glob(self):
        self.r['checks'][0]['paths']=['!secret/**']
        with self.assertRaises(ValueError): plan(self.r,'pull_request',['config.ts'])
