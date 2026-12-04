"""Native scale and rollback tests, synthetic data only."""
import json,sqlite3,unittest
from worldroot import aurora_native as n, aurora_manifestation as a
from worldroot import aurora_persistence as p, live_codex as c

class AuroraNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=[]
        for i in range(1,a.TOTAL+1):
            ident=f"aurora-g2-{i:05d}";name=f"Test Person {i}"
            source={"path":"synthetic","ordinal":i,"chunk_sha256":"a"*64,"row_sha256":"b"*64}
            raw=p.encoded({"profile":{"reserved_id":ident,"design":{"name":name},
                "named_concept":None},"source":source,"status":"PROSPECTIVE_ONLY"})
            cls.rows.append((ident,c.norm(name),"synthetic",i,p.sha(raw.encode()),raw))
        cls.binding={"roster_record_digest":p.sha(p.encoded([x[:5] for x in cls.rows]).encode())}
        cls.review={"cohort":"aurora-g2","event_id":a.EPISODE+"-aurora-g2","count":a.TOTAL,
            "full_text_sha256":"f"*64,"roster_record_digest":cls.binding["roster_record_digest"],
            "day":596,"clock":"12h00","location":"Base Aurora","cause":{"line":1},
            "result":{"line":2,"anchor":"Dez mil novas vidas despertaram."}}
        cls.receipt={"status":"SOURCE_BOUND_DRAFT_MANIFESTATION_REVIEW","review":cls.review,
            "binding_sha256":p.sha(p.encoded(cls.binding).encode()),
            "review_sha256":p.sha(p.encoded(cls.review).encode()),
            "canon_promotion":False,"resident_delta":0,"membership_delta":0}
        cls.delta={"episode":a.EPISODE,"new_entities":[]}
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close);c.initialize(self.db)
        for ident in ("lucas","genese"):
            body={"id":ident,"name":ident,"aliases":[],"domains":["Personagens"]}
            self.db.execute("INSERT INTO records VALUES(?,?,?)",("dossiers",ident,c.jsonstr(body)))
        self.db.commit()
    def materialize(self,**kw):
        return n.materialize(self.db,self.rows,self.binding,self.receipt,self.delta,67,"f"*64,**kw)
    def test_10000_native_identities_and_idempotency(self):
        self.assertEqual(self.materialize()["persons"],10000)
        self.assertEqual(self.db.execute("SELECT count(*) FROM aurora_genesis_person").fetchone()[0],10000)
        self.assertEqual(self.db.execute("SELECT count(*) FROM records").fetchone()[0],10002)
        record=json.loads(self.db.execute("SELECT body FROM records WHERE id='aurora-g2-00001'").fetchone()[0])
        self.assertIsNone(record["actual_name"])
        self.assertIsNone(record["actual_gender"])
        self.assertNotIn("residence",record)
        self.assertNotIn("membership",record)
        self.assertEqual(self.materialize()["status"],"IDEMPOTENT")
    def test_atomic_rollback_mid_cohort(self):
        with self.assertRaises(RuntimeError):self.materialize(fail_after=5000)
        self.assertEqual(self.db.execute("SELECT count(*) FROM records").fetchone()[0],2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM codex_events").fetchone()[0],0)
    def test_collision(self):
        body={"id":"historic-person","name":"Test Person 9","aliases":[],"domains":["Personagens"]}
        self.db.execute("INSERT INTO records VALUES(?,?,?)",("dossiers","historic-person",c.jsonstr(body)))
        self.db.commit()
        with self.assertRaisesRegex(ValueError,"collision"):self.materialize()
        self.assertEqual(self.db.execute("SELECT count(*) FROM records").fetchone()[0],3)
    def test_tampered_projection(self):
        self.materialize()
        self.db.execute("UPDATE aurora_genesis_person SET row_sha='changed' WHERE ordinal=1")
        self.db.commit()
        with self.assertRaisesRegex(ValueError,"manifest changed"):self.materialize()
if __name__=="__main__":unittest.main()
