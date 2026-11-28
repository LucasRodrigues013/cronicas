import json,unittest
from copy import deepcopy
from worldroot.r36_apex_narrative import paired_review,DIMENSIONS
from worldroot.live_codex import field_review_inventory

class PairedNarrative(unittest.TestCase):
    def fixture(self):
        brief={"case_id":"test","source_sha256":"a"*64,"policy_sha256":"b"*64,"task":"Same isolated scene", "held":["system","adventure"]}
        a="A bird crossed the bridge.\n**JO —** A good day."
        b="A bird crossed the bridge.\n**JO —** I saw the river."
        rev={v:{k:{"status":"PASS","reason":"Evidence is present in scene","evidence":"A bird crossed the bridge."} for k in DIMENSIONS if k not in brief["held"]} for v in ("baseline","candidate")}
        return brief,a,b,rev
    def test_binding_and_no_prose(self):
        brief,a,b,r=self.fixture();out=paired_review(brief,a,b,r)
        self.assertEqual(out["assessment"]["cases"],9)
        self.assertFalse(out["production_allowed"])
        self.assertNotIn("bird",json.dumps(out));self.assertNotEqual(out["metrics"]["baseline"]["sha256"],out["metrics"]["candidate"]["sha256"])
    def test_bad_pass_and_protected_hold(self):
        brief,a,b,r=self.fixture();r["candidate"]["voice"]["evidence"]="not in text"
        with self.assertRaises(ValueError):paired_review(brief,a,b,r)
        brief,a,b,r=self.fixture();brief["held"].append("power")
        with self.assertRaises(ValueError):paired_review(brief,a,b,r)
    def test_regression_and_unknown(self):
        brief,a,b,r=self.fixture();r["candidate"]["agency"]={"status":"UNKNOWN","reason":"Agency is not demonstrated here","evidence":None}
        out=paired_review(brief,a,b,r)
        self.assertEqual(out["assessment"]["counts"]["preserve"]["lost"],1)
    def test_extra_fields_and_private(self):
        rec={"id":"person","domains":["Personagens"],"natural_profile":{"fields":{"arcane_study_plan":{"status":"PENDENTE_FONTE","value":"unknown"},"private_intention":{"status":"SEGREDO","scope":"AUTHOR_ONLY","value":"hidden"}}}}
        f=field_review_inventory(rec)["fields"]
        self.assertEqual(f["arcane_study_plan"]["status"],"UNKNOWN_OR_PENDING_SOURCE")
        self.assertNotIn("private_intention",f)
    def test_identical_and_missing(self):
        brief,a,b,r=self.fixture()
        with self.assertRaises(ValueError):paired_review(brief,a,a,r)
        del r["candidate"]["design"]
        with self.assertRaises(ValueError):paired_review(brief,a,b,r)
