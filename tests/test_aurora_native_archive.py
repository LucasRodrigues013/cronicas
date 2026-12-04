"""Real D595 archive rehearsal, with synthetic manifestation evidence only.

No canonical choices, new archive package, historical changes or public
fictional content. The 10k native projection is disposable and in-memory.
"""
import json,os,sqlite3,sys,unittest
from pathlib import Path
from worldroot import aurora_native as n, aurora_manifestation as a
from worldroot import aurora_persistence as p, live_codex as c
from worldroot import rejected_draft as reject, git_cycle as g

@unittest.skipUnless(os.environ.get("AURORA_R2_ARCHIVE_ROOT"),"explicit archive rehearsal required")
class AuroraR2ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ["AURORA_R2_ARCHIVE_ROOT"]).resolve()
        cls.head=g.load(cls.root/"canon/HEAD.json")
        cls.resume=g.load(cls.root/"ops/RESUME.json")
        cls.records,cls.receipt=p.expected(cls.root)
    def test_actual_rejection_and_resume_projection(self):
        self.assertEqual(self.head["day"],595)
        self.assertEqual(self.head["sequence"],66)
        r=reject.validate(self.root,self.head,self.resume,a.EPISODE)
        self.assertEqual(r["replacement_episode"],a.EPISODE)
        self.assertEqual(r["source_sha256"],self.resume["latest_unclosed_draft"]["source_sha256"])
        sys.path.insert(0,str(self.root/"tools"))
        from worldroot_memory_delta import resume
        projection=resume(self.root,write=False)
        self.assertIsNone(projection["latest_unclosed_draft"])
        self.assertEqual(projection["canon_head"],self.resume["canon_head"])
    def test_real_base_aurora_historical_evidence(self):
        episode="LVI-C04-PII-D555-AUTHOR-SOURCE"
        draft,manifest=g.verify_episode(self.root,episode)
        closure=g.load(self.root/"canon/episodes"/(episode+".json"))
        self.assertEqual(closure["story_sha256"],manifest["original_readback_sha256"])
        self.assertLess(closure["sequence"],self.head["sequence"])
        self.assertIn("A Base Aurora estava de pé.",draft.prose)
        self.assertIn("Base Aurora",draft.prose)
    def test_real_roster_native_projection_in_memory(self):
        before=p.file_sha(self.root/"canon/codex.sqlite")
        # Bind the actual persisted author approval and closed historical location.
        source_id="LVI-C04-PII-D555-AUTHOR-SOURCE"
        source,manifest=g.verify_episode(self.root,source_id)
        anchor="A Base Aurora estava de pé."
        line=source.prose.splitlines().index(anchor)+1
        request={"delivery_id":a.EPISODE,"head":self.head,
                 "aurora_manifestation":{"schema":a.SCHEMA,"cohort":"aurora-g2",
                 "planned_count":10000,"location_evidence":{"episode":source_id,"line":line,
                 "anchor":anchor,"source_sha256":manifest["original_readback_sha256"]}}}
        binding=a.bind_request(self.root,request)
        self.assertEqual(binding["roster_record_digest"],self.receipt["record_digest"])
        self.assertEqual(binding["head"],self.head)
        # Deliberately synthetic test prose, never persisted or delivered.
        lines=["GÊNESE TEST FIXTURE.","Dez mil novas vidas despertaram. TEST FIXTURE."]
        named=[]
        for row in self.records:
            profile=json.loads(row[5])["profile"]
            if profile["named_concept"]:
                name=profile["design"]["name"];lines.append(name)
                named.append({"id":row[0],"name":name,"domains":["Personagens"],"aliases":[],
                              "line":len(lines),"anchor":name})
        self.assertEqual(len(named),11)
        prose="\n".join(lines);full=prose+"\nTEST ONLY."
        source_sha=p.sha(full.encode())
        review={"schema":a.SCHEMA,"cohort":"aurora-g2","event_id":a.EPISODE+"-aurora-g2",
            "creator_id":"lucas","power_id":"genese","count":10000,"day":596,
            "clock":"12h00","location":"Base Aurora","cause":{"line":1,"anchor":lines[0]},
            "result":{"line":2,"anchor":lines[1]},"prose_sha256":p.sha(prose.encode()),
            "full_text_sha256":source_sha,"roster_record_digest":binding["roster_record_digest"],
            "scope":"MANIFESTATION_ONLY_NO_RESIDENCE_OR_MEMBERSHIP",
            "semantic_review_status":"REVIEWED_CAUSE_AND_RESULT"}
        payload={"delivery_id":a.EPISODE,"metadata":{"day":596,"hour":"13h00"},
                 "prose":prose,"full_text":full,"r33_review":{"aurora_manifestation":review}}
        receipt=a.seal_review(binding,payload)
        rows=n.manifest_rows(self.root,binding)
        delta={"schema":c.SCHEMA,"episode":a.EPISODE,"prose_sha256":p.sha(prose.encode()),
               "new_entities":named,"events":[],"unresolved":[]}
        with sqlite3.connect(":memory:") as test:
            with sqlite3.connect((self.root/"canon/codex.sqlite").as_uri()+"?mode=ro",uri=True) as src:
                src.backup(test)
            test.execute("PRAGMA foreign_keys=ON")
            prior=test.execute("SELECT count(*) FROM records").fetchone()[0]
            c.apply_delta(test,delta,prose,67,596,source_sha,{"genese"})
            result=n.materialize(test,rows,binding,receipt,delta,67,source_sha)
            self.assertEqual(result["persons"],10000)
            self.assertEqual(result["resident_delta"],0)
            self.assertEqual(result["membership_delta"],0)
            self.assertEqual(test.execute("SELECT count(*) FROM records").fetchone()[0],prior+10000)
            self.assertEqual(test.execute("SELECT count(actual_name) FROM aurora_genesis_person").fetchone()[0],11)
            self.assertEqual(n.materialize(test,rows,binding,receipt,delta,67,source_sha)["status"],"IDEMPOTENT")
        self.assertEqual(p.file_sha(self.root/"canon/codex.sqlite"),before)
if __name__=="__main__":unittest.main()
