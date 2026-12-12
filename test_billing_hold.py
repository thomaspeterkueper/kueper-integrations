import tempfile
import unittest
from publication import Publication
from cost import configure

class HoldTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Publication(self.tmp.name)
        self.addCleanup(self.p.close)
        configure(self.p.db,1000000,0)
    def reserve(self):
        return self.p.reserve('example/demo',1,'a'*40,'b'*40,approved=True,estimate=100)
    def test_default_hold(self):
        self.assertTrue(self.p.billing_status()['held'])
        self.assertIsNone(self.reserve())
    def test_release_requires_confirmation(self):
        with self.assertRaises(ValueError):
            self.p.set_billing_hold(False,'release')
    def test_release_and_rehold(self):
        self.p.set_billing_hold(False,'owner approved',operator_confirmed=True)
        self.assertFalse(self.p.billing_status()['held'])
        self.p.set_billing_hold(True,'freeze',operator_confirmed=True)
        self.assertIsNone(self.reserve())
    def test_release_allows_reservation(self):
        self.p.set_billing_hold(False,'owner approved',operator_confirmed=True)
        self.assertIsNotNone(self.reserve())
    def test_persistent(self):
        self.p.set_billing_hold(False,'owner approved',operator_confirmed=True)
        other=Publication(self.tmp.name)
        try: self.assertFalse(other.billing_status()['held'])
        finally: other.close()
