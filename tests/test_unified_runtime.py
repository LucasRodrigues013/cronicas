"""Regression tests for the unified entrypoint. Synthetic state only."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from worldroot import unified_runtime as u
from worldroot.ledger import GateError

PIN="1"*40
HEAD={"episode_id":"D590","sequence":61,"source_sha256":"a"*64}

class UnifiedRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.put("canon/HEAD.json",HEAD)
        self.put("ops/RESUME.json",{"canon_head":HEAD,"latest_unclosed_draft":None})
        self.put(u.POLICY,{"engine_code_commit":PIN,
            "r36_convergence":{"engine_commit":PIN},
            "r36_maturity":{"engine_commit":PIN},
            "world_simulation":{"engine_commit":PIN}})

    def put(self,path,data):
        file=self.root/path
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text(json.dumps(data),encoding="utf-8")

    def test_pin_and_head(self):
        self.assertEqual(u.check_pin(self.root,PIN)["engine_code_commit"],PIN)
        self.assertEqual(u.checked_head(self.root,"D590",61)[0],HEAD)

    def test_stale_head(self):
        with self.assertRaisesRegex(GateError,"STALE_HEAD"):
            u.checked_head(self.root,"D591",62)

    def test_stale_resume(self):
        self.put("ops/RESUME.json",{"canon_head":{**HEAD,"sequence":60}})
        with self.assertRaisesRegex(GateError,"STALE_RESUME"):
            u.checked_head(self.root,"D590",61)

    def test_conflicting_engine_pins(self):
        with self.assertRaisesRegex(GateError,"ENGINE_PIN_MISMATCH"):
            u.check_pin(self.root,"2"*40)
        for lane,label in (("r36_convergence","OMEGA"),("r36_maturity","CODEX"),
                           ("world_simulation","SIMULATION")):
            p=json.loads((self.root/u.POLICY).read_text())
            p[lane]={"engine_commit":"2"*40}
            self.put(u.POLICY,p)
            with self.assertRaisesRegex(GateError,label+"_ENGINE_PIN_MISMATCH"):
                u.check_pin(self.root,PIN)
            p[lane]={"engine_commit":PIN}
            self.put(u.POLICY,p)

    def test_handoff_blocks_before_preparation(self):
        with patch.object(u.g,"verify_db"), patch(
            "worldroot.world_simulation.verify_state"), patch.object(
            u,"check_codex",return_value={"status":"VERIFIED"}), patch.object(
            u,"audit_turn_handoff",return_value={"ready":False}), patch(
            "worldroot.r33_runtime.prepare_from_request") as prepare:
            with self.assertRaisesRegex(GateError,"HANDOFF_NOT_VERIFIED"):
                u.prepare(self.root,"LVI-C11-PIII-D591-R2-AUTHOR-SOURCE","D590",61,PIN)
            prepare.assert_not_called()

    def test_pending_draft_prevents_new_request(self):
        with patch.object(u,"verify",return_value={"head":HEAD,"resume":{
            "latest_unclosed_draft":{"episode_id":"previous"}}}), patch(
            "worldroot.r33_runtime.prepare_from_request") as prepare:
            with self.assertRaisesRegex(GateError,"UNRESOLVED_PREVIOUS_DRAFT"):
                u.prepare(self.root,"LVI-C11-PIII-D591-R2-AUTHOR-SOURCE","D590",61,PIN)
            prepare.assert_not_called()

    def test_author_rejection_reconciles_before_normal_reader_gate(self):
        eid="LVI-C11-PIII-D591-R2-AUTHOR-SOURCE"
        old={"canon_head":HEAD,"latest_unclosed_draft":{"episode_id":"rejected"}}
        self.put("ops/RESUME.json",old)
        new={"canon_head":HEAD,"latest_unclosed_draft":None}
        def reconcile(root,head,resume,replacement,regenerate):
            self.assertEqual(resume,old)
            self.put("ops/RESUME.json",new)
            return new
        def verified(*args):
            self.assertEqual(u.g.load(self.root/"ops/RESUME.json"),new)
            raise GateError("AFTER_RECONCILIATION")
        import types,sys
        helper=types.ModuleType("worldroot_memory_delta")
        helper.resume=lambda *args,**kw:new
        with patch("worldroot.rejected_draft.validate",return_value={"rejected_episode":"rejected"}), patch(
            "worldroot.rejected_draft.reconcile",side_effect=reconcile), patch.object(
            u,"verify_base"), patch.object(u,"_prepare_verified",side_effect=verified), patch.dict(
            sys.modules,{"worldroot_memory_delta":helper}):
            with self.assertRaisesRegex(GateError,"AFTER_RECONCILIATION"):
                u.prepare(self.root,eid,"D590",61,PIN)
        self.assertEqual(u.g.load(self.root/"ops/RESUME.json"),old)
        self.assertEqual(u.g.load(self.root/"canon/HEAD.json"),HEAD)

    def test_close_does_not_create_choice(self):
        eid="LVI-C11-PIII-D591-R2-AUTHOR-SOURCE"
        with patch.object(u,"verify",return_value={"head":HEAD,"resume":{
            "latest_unclosed_draft":{"episode_id":eid}}}), patch.object(
            u.g,"verify_choices",return_value=[]), patch.object(u.g,"close") as close:
            with self.assertRaisesRegex(GateError,"EXACTLY_ONE_REAL_AUTHOR_CHOICE_REQUIRED"):
                u.close(self.root,eid,"D590",61,PIN)
            close.assert_not_called()

    def test_missing_preparation_blocks_archive(self):
        with patch.object(u,"verify",return_value={"head":HEAD,"resume":{}}), patch(
            "worldroot.draft_inbox.archive_inbox") as archive:
            with self.assertRaises(ValueError):
                u.archive(self.root,"LVI-C11-PIII-D591-R2-AUTHOR-SOURCE","D590",61,PIN)
            archive.assert_not_called()

    def test_no_mutation_without_explicit_worktree(self):
        with self.assertRaisesRegex(GateError,"ISOLATED_WORKTREE"):
            u.main(["prepare","--archive-root",str(self.root),"--expected-head",
                    "D590","--expected-sequence","61","--engine-commit",PIN,
                    "--episode","LVI-C11-PIII-D591-R2-AUTHOR-SOURCE"])

if __name__=="__main__":
    unittest.main()
