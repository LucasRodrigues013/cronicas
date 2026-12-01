"""Synthetic source-gate tests. No story/canon data."""
import copy, unittest
from worldroot import aurora_manifestation as a
from worldroot.aurora_persistence import sha

class AuroraManifestationTests(unittest.TestCase):
    def setUp(self):
        self.binding={"schema":a.SCHEMA,"status":"PROSPECTIVE_BOUND_NOT_MANIFESTED",
            "episode":a.EPISODE,"cohort":"aurora-g2","creator_id":"lucas",
            "power_id":"genese","planned_count":10000,"roster_record_digest":"f"*64,
            "head":{"day":595}}
        self.prose="GÊNESE foi utilizada.\nDez mil novas vidas despertaram."
        self.full=self.prose+"\nFim."
        self.review={"schema":a.SCHEMA,"cohort":"aurora-g2","event_id":a.EPISODE+":aurora-g2",
            "creator_id":"lucas","power_id":"genese","count":10000,"day":596,
            "clock":"12h00","location":"Base Aurora","cause":{"line":1,"anchor":"GÊNESE foi utilizada."},
            "result":{"line":2,"anchor":"Dez mil novas vidas despertaram."},
            "prose_sha256":sha(self.prose.encode()),"full_text_sha256":sha(self.full.encode()),
            "roster_record_digest":"f"*64,"scope":"MANIFESTATION_ONLY_NO_RESIDENCE_OR_MEMBERSHIP",
            "semantic_review_status":"REVIEWED_CAUSE_AND_RESULT"}
        self.payload={"delivery_id":a.EPISODE,"metadata":{"day":596,"hour":"13h00"},
                      "prose":self.prose,"full_text":self.full,
                      "r33_review":{"aurora_manifestation":self.review}}
    def seal(self):return a.seal_review(self.binding,self.payload)
    def test_valid_no_promotion(self):
        r=self.seal()
        self.assertEqual(r["manifested_candidate_count"],10000)
        self.assertEqual(r["native_persons_promoted"],0)
        self.assertEqual(r["resident_delta"],0)
        self.assertEqual(r["membership_delta"],0)
        self.assertFalse(r["canon_promotion"])
        self.assertEqual(r,self.seal())
    def test_wrong_count(self):
        self.review["count"]=9700
        with self.assertRaises(ValueError):self.seal()
    def test_tampered_literal(self):
        self.payload["prose"]+="!"
        with self.assertRaises(ValueError):self.seal()
    def test_wrong_anchor(self):
        self.review["result"]["line"]=1
        with self.assertRaises(ValueError):self.seal()
    def test_membership_cannot_be_injected(self):
        self.review["membership_delta"]=10000
        with self.assertRaises(ValueError):self.seal()
    def test_wrong_cohort(self):
        self.review["cohort"]="founders"
        with self.assertRaises(ValueError):self.seal()
    def test_wrong_creator(self):
        self.review["creator_id"]="other"
        with self.assertRaises(ValueError):self.seal()
    def test_wrong_time(self):
        self.review["clock"]="14h00"
        with self.assertRaises(ValueError):self.seal()
    def test_wrong_roster(self):
        self.review["roster_record_digest"]="0"*64
        with self.assertRaises(ValueError):self.seal()
    def test_old_request_unchanged(self):
        self.assertIsNone(a.bind_request(".",{"delivery_id":"old-episode"}))
    def test_no_preparation(self):
        with self.assertRaises(ValueError):a.bind_request(".",{"delivery_id":a.EPISODE})
if __name__=="__main__":unittest.main()
