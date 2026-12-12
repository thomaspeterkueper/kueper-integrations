import tempfile
import unittest
from unittest.mock import patch
from isolated_runner import command,run

class IsolationTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.source=t.name; self.image='localhost/test@sha256:'+'a'*64
    def test_command(self):
        c=command(self.image,self.source,['python','-m','unittest'],'test')
        for flag in ('--network=none','--read-only','--cap-drop=ALL','--pull=never','--security-opt=no-new-privileges','--userns=keep-id'):
            self.assertIn(flag,c)
        self.assertIn('ro=true',c[c.index('--mount')+1])
        self.assertEqual(c[-3:],['python','-m','unittest'])
    def test_unpinned(self):
        with self.assertRaises(ValueError): command('python:latest',self.source,['true'],'test')
    def test_empty_command(self):
        with self.assertRaises(ValueError): command(self.image,self.source,[],'test')
    def test_root_denied(self):
        with patch('isolated_runner.os.geteuid',return_value=0):
            with self.assertRaises(RuntimeError): run(self.image,self.source,['true'])
    def test_nonrootless_denied(self):
        with patch('isolated_runner.os.geteuid',return_value=1000), patch('isolated_runner.subprocess.run') as proc:
            proc.return_value.stdout='false'
            with self.assertRaises(RuntimeError): run(self.image,self.source,['true'])
            self.assertEqual(proc.call_count,1)
