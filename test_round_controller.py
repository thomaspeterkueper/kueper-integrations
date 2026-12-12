import unittest
import test_rounds as fixtures
from round_controller import prepare_round,inspect,test_prepared

class ControllerTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.RoundTests(); f.setUp(); self.addCleanup(f.doCleanups)
        self.f=f; self.w=f.f.w; self.round=f.open(); f.join(self.round)
        self.ident=self.round['id']
    def prepare(self):
        return prepare_round(self.w,'demo',self.ident,'operator')
    def enqueue(self):
        return self.w.submit('demo',self.f.f.base,self.f.f.patch,'operator',['a'])
    def test_empty(self):
        result=self.prepare()
        self.assertIsNone(result['token'])
        self.assertTrue(inspect(self.w,'demo',self.ident)['sealed'])
    def test_prepare_and_test(self):
        self.enqueue(); result=self.prepare()
        self.assertTrue(result['token'])
        self.assertFalse(result['publication_authorized'])
        evidence=test_prepared(self.w,'demo',result['token'],trusted_candidate=True)
        self.assertEqual(evidence['evidence']['exit_code'],0)
        self.assertFalse(evidence['publication_authorized'])
    def test_untrusted_denied(self):
        self.enqueue(); result=self.prepare()
        with self.assertRaises(ValueError): test_prepared(self.w,'demo',result['token'])
    def test_second_reservation_denied(self):
        self.enqueue(); self.assertTrue(self.prepare()['token'])
        self.assertIsNone(self.prepare()['token'])
    def test_inspection(self):
        self.enqueue(); self.prepare()
        result=inspect(self.w,'demo',self.ident)
        self.assertEqual(result['members'],1)
        self.assertEqual(result['batches_on_base'][0]['state'],'PREPARING')
    def test_unknown_round(self):
        with self.assertRaises(ValueError): prepare_round(self.w,'demo','missing','operator')
