import copy
import hashlib
import tempfile
import threading
import unittest
from pathlib import Path
from media_prototype import (ROOT, SimulationLedger, OfflineProvider, validate,
                             load_json, write_json, filehash, review_export)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.plan = load_json(ROOT/"fixture.json")
    def test_quote_zero_only(self):
        self.assertEqual(OfflineProvider().quote(self.plan)["max_cents"],0)
        self.assertFalse(OfflineProvider().quote(self.plan)["external"])
    def test_gap_rejected(self):
        self.plan["shots"][1]["start"] = 8
        with self.assertRaises(ValueError): validate(self.plan)
    def test_rights_rejected(self):
        self.plan["source"]["rights"] = "unknown"
        with self.assertRaises(ValueError): validate(self.plan)
    def test_injected_text_rejected(self):
        self.plan["shots"][0]["title"] = "%{evil}:file"
        with self.assertRaises(ValueError): validate(self.plan)
    def test_remote_input_no_provider(self):
        self.plan["source"]["kind"] = "external"
        with self.assertRaises(ValueError): OfflineProvider().quote(self.plan)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.sqlite"
        self.l=SimulationLedger(self.path)
    def tearDown(self):
        self.l.close()
        self.temp.cleanup()
    def test_limit_and_idempotency(self):
        self.assertTrue(self.l.reserve("a",2000,confirmed=True))
        self.assertTrue(self.l.reserve("a",2000,confirmed=True))
        self.assertFalse(self.l.reserve("b",1001,confirmed=True))
        self.assertTrue(self.l.reserve("b",1000,confirmed=True))
        self.assertEqual(self.l.status()["available_cents"],0)
    def test_explicit_and_integer(self):
        for value in (None, 1.0, True, -1):
            with self.assertRaises(ValueError): self.l.reserve("a",value,confirmed=True)
        with self.assertRaises(ValueError): self.l.reserve("a",1)
    def test_conflicting_retry(self):
        self.l.reserve("a",10,confirmed=True)
        with self.assertRaises(ValueError): self.l.reserve("a",11,confirmed=True)
    def test_uncertain_blocks(self):
        self.l.reserve("a",10,confirmed=True)
        self.l.mark_uncertain("a")
        self.assertFalse(self.l.reserve("a",10,confirmed=True))
        self.assertFalse(self.l.reserve("b",1,confirmed=True))
        with self.assertRaises(ValueError): self.l.reconcile("a",10,evidence="")
        self.l.reconcile("a",10,evidence="mock terminal",terminal_confirmed=True)
        self.assertTrue(self.l.reserve("b",1,confirmed=True))
    def test_overcharge_fail_closed(self):
        self.l.reserve("a",1,confirmed=True)
        self.l.reconcile("a",3001,evidence="mock invoice",terminal_confirmed=True)
        self.assertFalse(self.l.reserve("b",0,confirmed=True))
    def test_parallel(self):
        barrier=threading.Barrier(2)
        results=[]
        def attempt(key):
            other=SimulationLedger(self.path)
            try:
                barrier.wait(timeout=5)
                results.append(other.reserve(key,2000,confirmed=True))
            finally: other.close()
        ts=[threading.Thread(target=attempt,args=(str(i),)) for i in range(2)]
        for t in ts: t.start()
        for t in ts: t.join(timeout=10)
        self.assertEqual(sorted(results),[False,True])


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)
        names={"storyboard.json","preview.mp4","captions.vtt","poster.png"}
        for scene in ("arrival","habitat","outlook"):
            names.update({scene+".ppm",scene+"-title.txt",scene+"-subtitle.txt"})
        for name in names: (self.path/name).write_bytes(name.encode())
        self.m={"publication":"blocked-pending-review","rights":{"review":"pending"},
                "artifacts":{name:filehash(self.path/name) for name in names}}
        write_json(self.path/"manifest.json",self.m)
        self.args={"expected_manifest_hash":filehash(self.path/"manifest.json"),"expected_video_hash":self.m["artifacts"]["preview.mp4"],
                   "channel":"instagram","caption":"synthetic concept","confirmed":True}
    def tearDown(self): self.temp.cleanup()
    def test_review_never_publishes(self):
        self.assertFalse(review_export(self.path,**self.args)["publication_allowed"])
        with self.assertRaises(FileExistsError): review_export(self.path,**self.args)
    def test_tamper(self):
        (self.path/"preview.mp4").write_bytes(b"changed")
        with self.assertRaises(ValueError): review_export(self.path,**self.args)
    def test_manifest_tamper(self):
        (self.path/"manifest.json").write_bytes(b"changed")
        with self.assertRaises(ValueError): review_export(self.path,**self.args)
    def test_confirmation(self):
        self.args["confirmed"]=False
        with self.assertRaises(ValueError): review_export(self.path,**self.args)


if __name__=="__main__": unittest.main()
