"""Synthetic operational tests; no actual archive, choices, or private corpus."""
import copy
import tempfile
import unittest
from pathlib import Path
from time import perf_counter

from worldroot import turn_execution_candidate as t
import test_r34_experience
from test_r35_longform import plan

HEAD = {"episode_id": "SYNTHETIC_HEAD", "sequence": 1}
CHOICE = {"schema": "worldroot-author-choice-v1", "author_source": "USER_MESSAGE",
          "episode_id": "SYNTHETIC_HEAD", "option": 4, "free_text": "synthetic fixture only"}
PIN = "1"*40
H = "a"*64

def fixture():
    r = test_r34_experience.R34Tests().request()
    p = plan()["r35_plan"]
    p["references"] = ["hist", "hist2"]
    r["requirements"].append({"id":"hist2","domain":"identity","critical":True,"query":"Synthetic second reference"})
    r["reviewed"]["hist2"] = {"source":"synthetic"}
    r["scene_plan"][0]["ids"].append("hist2")
    r.update(schema="worldroot-r33-request-v1", project="CRONICAS_DE_UM_NOVO_MUNDO",
             head=HEAD, choice_sha256=t.native_digest(CHOICE),
             delivery_id="LVI-C09-PI-D579-TEST-SYNTHETIC", r35_plan=p)
    return r

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"journal.sqlite"
        self.j = t.Journal(self.path)
        self.addCleanup(lambda: self.j.close())
    def turn(self, episode="SYNTHETIC_A"):
        return self.j.enqueue(archive="fixture",episode=episode,head_sha=H,
            choice_sha=H,engine=PIN,policy_sha=H)
    def finish(self, ident, phase, n):
        kwargs = {}
        if phase in t.REMOTE_PHASES:
            raw = (phase+" fixture").encode()
            kwargs = dict(remote_commit=PIN, expected={"fixture":t.sha(raw)},
                          read_bytes=lambda commit,path:raw)
        return self.j.finish(ident,phase,n,evidence=H,**kwargs)
    def test_exact_r35_focus_failure_before_commit(self):
        r = fixture()
        self.assertEqual(t.schema_guard(r,CHOICE,HEAD)["plan"]["floor"],9500)
        r["r35_plan"]["scene_cards"][0]["focus"].append("design")
        with self.assertRaisesRegex(ValueError,"R35 invalid focus"):
            t.schema_guard(r,CHOICE,HEAD)
        self.assertEqual(t.classify(ValueError("R35 invalid focus")),"SCHEMA_OR_EDITORIAL_REJECTED")
        r["r35_plan"]["scene_cards"][0]["focus"].remove("design")
        self.assertEqual(t.schema_guard(r,CHOICE,HEAD)["intent"]["dimensions"],7)
    def test_stale_head_or_choice(self):
        r=fixture()
        with self.assertRaisesRegex(ValueError,"STALE_HEAD"):
            t.schema_guard(r,CHOICE,{**HEAD,"sequence":2})
        with self.assertRaisesRegex(ValueError,"CHOICE_MISMATCH"):
            t.schema_guard(r,{**CHOICE,"option":1},HEAD)
    def test_floor_preserved(self):
        r=fixture();r["r35_plan"]["scene_cards"][0]["word_budget"]=9499
        with self.assertRaisesRegex(ValueError,"below profile floor"):
            t.schema_guard(r,CHOICE,HEAD)
    def test_three_isolated_operational_cycles(self):
        start=perf_counter()
        for idx in range(3):
            ident=self.turn("SYNTHETIC_"+str(idx))
            self.assertEqual(self.j.activate(),ident)
            for phase in t.PHASES:
                n=self.j.begin(ident,phase);self.finish(ident,phase,n)
            self.assertEqual(self.j.status(ident)["state"],"DONE")
            self.assertEqual(len(self.j.status(ident)["receipts"]),8)
        print("SYNTHETIC_OPERATIONAL_CYCLES=3 elapsed_seconds=%.6f"%(perf_counter()-start))
    def test_fifo_and_duplicate_enqueue(self):
        a=self.turn();b=self.turn("SYNTHETIC_B")
        self.assertEqual(a,self.turn());self.assertEqual(self.j.activate(),a)
        other=t.Journal(self.path)
        try:self.assertEqual(other.activate(),a)
        finally:other.close()
        for phase in t.PHASES:self.finish(a,phase,self.j.begin(a,phase))
        self.assertEqual(self.j.activate(),b)
    def test_every_phase_resume_after_confirmed_failure(self):
        ident=self.turn();self.j.activate()
        for phase in t.PHASES:
            n=self.j.begin(ident,phase)
            with self.assertRaisesRegex(ValueError,"RECONCILE_FIRST"):self.j.begin(ident,phase)
            self.j.reconcile_failure(ident,phase,n,terminal=True,absence_verified=True,code="CANCELLED")
            self.finish(ident,phase,self.j.begin(ident,phase))
        self.assertEqual(self.j.status(ident)["state"],"DONE")
    def test_timeout_never_automatically_retries(self):
        ident=self.turn();self.j.activate();n=self.j.begin(ident,"LOAD")
        def fail(*args):raise TimeoutError("unknown")
        with self.assertRaises(TimeoutError):t.dispatch_explicit(self.j,ident,"LOAD",n,fail,"workflow","ref",{})
        with self.assertRaisesRegex(ValueError,"RECONCILE_FIRST"):self.j.begin(ident,"LOAD")
        with self.assertRaisesRegex(ValueError,"RECONCILE_FIRST"):
            t.dispatch_explicit(self.j,ident,"LOAD",n,lambda *a:999,"workflow","ref",{})
        self.assertEqual(t.classify(TimeoutError()),"TRANSPORT_UNKNOWN")
    def test_run_id_and_readback(self):
        ident=self.turn();self.j.activate();self.finish(ident,"LOAD",self.j.begin(ident,"LOAD"))
        n=self.j.begin(ident,"CHOICE")
        self.assertEqual(t.dispatch_explicit(self.j,ident,"CHOICE",n,lambda *a:123,"workflow","ref",{}),"123")
        with self.assertRaisesRegex(ValueError,"REMOTE_READBACK_MISMATCH"):
            self.j.finish(ident,"CHOICE",n,evidence=H,remote_commit=PIN,expected={"fixture":H},read_bytes=lambda *a:b"wrong")
        receipt=self.finish(ident,"CHOICE",n)
        self.assertEqual(receipt["run_id"],"123")
    def test_save_survives_verification_failure(self):
        ident=self.turn();self.j.activate()
        for phase in t.PHASES[:6]:self.finish(ident,phase,self.j.begin(ident,phase))
        saved=self.j.status(ident)["receipts"]["SAVE"]
        n=self.j.begin(ident,"VERIFY")
        with self.assertRaisesRegex(ValueError,"REMOTE_READBACK_REQUIRED"):
            self.j.finish(ident,"VERIFY",n,evidence=H)
        reopened=t.Journal(self.path)
        try:
            self.assertEqual(reopened.status(ident)["next"],"VERIFY")
            self.assertEqual(reopened.status(ident)["receipts"]["SAVE"],saved)
        finally:reopened.close()
    def test_cache_invalidated_by_all_inputs(self):
        args=dict(engine=PIN,policy=H,dependencies=H,corpus=H,suite=H,runner="linux",interpreter="3.12")
        key=t.cache_key(**args)
        for k in args:
            v=("2"*40 if k=="engine" else "b"*64 if k in ("policy","dependencies","corpus","suite") else "different")
            self.assertNotEqual(key,t.cache_key(**{**args,k:v}))
    def test_binding_conflict_and_order(self):
        ident=self.turn();self.j.activate()
        with self.assertRaisesRegex(ValueError,"BINDING_CONFLICT"):
            self.j.enqueue(archive="fixture",episode="SYNTHETIC_A",head_sha="b"*64,choice_sha=H,engine=PIN,policy_sha=H)
        with self.assertRaisesRegex(ValueError,"PHASE_ORDER"):self.j.begin(ident,"PLAY")

if __name__=="__main__":unittest.main()
