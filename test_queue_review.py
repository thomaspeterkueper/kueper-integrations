import unittest
import test_ecosystem_adapter as fixtures
from queue_review import review

class ReviewTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.AdapterTests(); f.setUp(); self.addCleanup(f.doCleanups)
        self.w=f.w
    def add(self,base,patch,paths):
        return self.w.submit('demo',base,patch,'test',paths)
    def test_empty(self):
        self.assertEqual(review(self.w,'demo')['groups'],{})
    def test_overlap_and_bases(self):
        a=self.add('a'*40,b'first',['a','b'])
        b=self.add('b'*40,b'second',['b'])
        r=review(self.w,'demo')
        self.assertEqual(len(r['groups']),2)
        self.assertEqual(set((r['overlaps'][0]['left'],r['overlaps'][0]['right'])),{a,b})
        self.assertEqual(r['overlaps'][0]['paths'],['b'])
        self.assertFalse(r['overlaps'][0]['same_base'])
        self.assertFalse(r['publication_authorized'])
    def test_disjoint(self):
        self.add('a'*40,b'first',['a'])
        self.add('a'*40,b'second',['b'])
        r=review(self.w,'demo')
        self.assertEqual(len(r['groups']),1)
        self.assertEqual(r['overlaps'],[])
