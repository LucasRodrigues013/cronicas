"""Synthetic tests for rejected draft replacement; never use live archive."""
import json, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from worldroot import rejected_draft as r
from worldroot.ledger import GateError

class RejectedDraftTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.head={"episode_id":"D595","sequence":66}
        self.old="D596-R1"
        self.new="D596-R2"
        self.hash="a"*64
        self.resume={"canon_head":self.head,"latest_unclosed_draft":{
            "episode_id":self.old,"source_sha256":self.hash},
            "all_pending_draft_ids":[self.old]}
        self.record={"schema":"worldroot-author-rejected-draft-v1",
            "episode_id":self.old,"author_source":"USER_MESSAGE",
            "do_not_promote":True,"do_not_reuse_as_opening":True,
            "head_unchanged":True,"original_narrative_sha256":self.hash,
            "approved_replacement":{"episode_id":self.new}}
        self.path="editorial/rejections/"+self.old+".json"
        self.put("canon/HEAD.json",self.head)
        self.put("ops/RESUME.json",self.resume)
        self.put(self.path,self.record)
        self.draft=SimpleNamespace(metadata={},prose="immutable")
        self.verify=patch.object(r.g,"verify_episode",return_value=(
            self.draft,{"original_readback_sha256":self.hash}))
        self.chronology=patch.object(r.g,"_chronology")
        self.verify.start(); self.chronology.start()
        self.addCleanup(self.verify.stop); self.addCleanup(self.chronology.stop)
    def put(self,path,data):
        p=self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(data),encoding="utf-8")
    def projected(self):
        return {"canon_head":self.head,"latest_unclosed_draft":None,
                "all_pending_draft_ids":[]}
    def test_reconcile_preserves_head_and_rejection(self):
        before=(self.root/self.path).read_bytes()
        result=r.reconcile(self.root,self.head,self.resume,self.new,
                           lambda root,write:self.projected())
        self.assertEqual(result,self.projected())
        self.assertEqual(r.g.load(self.root/"canon/HEAD.json"),self.head)
        self.assertEqual((self.root/self.path).read_bytes(),before)
        self.assertEqual(r.g.load(self.root/"ops/RESUME.json"),result)
    def test_wrong_replacement(self):
        with self.assertRaisesRegex(GateError,"REPLACEMENT_ID"):
            r.validate(self.root,self.head,self.resume,"D596-R3")
    def test_changed_hash(self):
        self.record["original_narrative_sha256"]="b"*64
        self.put(self.path,self.record)
        with self.assertRaisesRegex(GateError,"HASH_MISMATCH"):
            r.validate(self.root,self.head,self.resume,self.new)
    def test_rejected_choice(self):
        self.put("choices/"+self.old+"/option-1.json",{})
        with self.assertRaisesRegex(GateError,"ALREADY_SELECTED"):
            r.validate(self.root,self.head,self.resume,self.new)
    def test_other_pending(self):
        self.resume["all_pending_draft_ids"].append("D597")
        with self.assertRaisesRegex(GateError,"OTHER_PENDING"):
            r.validate(self.root,self.head,self.resume,self.new)
    def test_conflicting_projection(self):
        before=(self.root/"ops/RESUME.json").read_bytes()
        with self.assertRaisesRegex(GateError,"PROJECTION_CONFLICT"):
            r.reconcile(self.root,self.head,self.resume,self.new,
                        lambda root,write:self.resume)
        self.assertEqual((self.root/"ops/RESUME.json").read_bytes(),before)
    def test_no_rejection_no_change(self):
        (self.root/self.path).unlink()
        self.assertIsNone(r.validate(self.root,self.head,self.resume,self.new))
if __name__=="__main__": unittest.main()
