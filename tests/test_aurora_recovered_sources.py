"""Exact reader-export rehearsal; no production requests, choices or closures."""
import os,json,hashlib,re,copy,sqlite3,unittest
from pathlib import Path
from worldroot import aurora_manifestation as a, aurora_native as n, aurora_persistence as p
from worldroot import live_codex as c, git_cycle as g, world_simulation as w
from worldroot import aurora_simulation as sim, aurora_welcome as welcome, aurora_residence as residence
from worldroot import aurora_census as census
from worldroot.r35_longform import volume_check

@unittest.skipUnless(os.environ.get("AURORA_R2_ARCHIVE_ROOT"),"explicit recovered archive required")
class RecoveredSourceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ["AURORA_R2_ARCHIVE_ROOT"]).resolve()
        cls.manifest=g.load(cls.root/"editorial/recovery/D596-D598-LITERAL-RECOVERY-20261202.json")
        cls.docs=cls.manifest["episodes"]
        cls.raw=[(cls.root/x["path"]).read_text(encoding="utf-8") for x in cls.docs]
        cls.lines=[s.splitlines() for s in cls.raw]
        cls.ev=cls.manifest["evidence"]
    def literal(self,i,entry):
        self.assertEqual(self.lines[i][entry["line"]-1],entry["anchor"])
        return {"line":entry["line"],"anchor":entry["anchor"]}
    def test_literal_sources_and_genuine_selections(self):
        for i,x in enumerate(self.docs):
            raw=(self.root/x["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),x["sha256"])
            self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),x["blob"])
            self.assertEqual(len(self.lines[i]),x["range"][1]-x["range"][0]+1)
            if x["selection"] is not None:
                b=(self.root/x["choice_source"]).read_bytes()
                self.assertEqual(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest(),x["choice_source_blob"])
                self.assertIn(x["literal_choice"],b.decode())
        self.assertIsNone(self.docs[2]["selection"])
        self.assertEqual(g.load(self.root/"canon/HEAD.json")["sequence"],66)
        self.assertFalse(self.manifest["canon_promotion"])
        for d,k in [(0,"manifestation"),(1,"welcome"),(2,"residence"),(2,"progression")]:
            for e in self.ev[k].values():self.literal(d,e)
    def test_actual_prose_volume_on_normalized_headings(self):
        for i,part,choice in [(0,"III",1),(1,"IV",4),(2,"V",4)]:
            doc=self.docs[i]; start,end=doc["scene_range"]; base=doc["range"][0]
            body="\n".join(self.lines[i][start-base:end-base+1])
            normalized=re.sub(r"(?m)^([IVX]{1,8})\. (.+)$",r"## \1 - \2",body)
            v=volume_check(normalized,part,choice)
            self.assertEqual(v["scenes"],5)
            self.assertFalse(v["issues"],v["issues"])
    def birth(self):
        head=g.load(self.root/"canon/HEAD.json")
        source_id="LVI-C04-PII-D555-AUTHOR-SOURCE"
        src,manifest=g.verify_episode(self.root,source_id)
        anchor="A Base Aurora estava de pé."
        request={"delivery_id":a.EPISODE,"head":head,"aurora_manifestation":{
           "schema":a.SCHEMA,"cohort":"aurora-g2","planned_count":10000,
           "location_evidence":{"episode":source_id,"line":src.prose.splitlines().index(anchor)+1,
           "anchor":anchor,"source_sha256":manifest["original_readback_sha256"]}}}
        binding=a.bind_request(self.root,request)
        # Use original reader text exactly; no simulated canonical package.
        text=self.raw[0]; sha=p.sha(text.encode()); proof=self.ev["manifestation"]
        review={"schema":a.SCHEMA,"cohort":"aurora-g2","event_id":a.EPISODE+"-aurora-g2",
          "creator_id":"lucas","power_id":"genese","count":10000,"day":596,"clock":"11h16",
          "location":"Base Aurora","cause":self.literal(0,proof["cause"]),"result":self.literal(0,proof["result"]),
          "prose_sha256":sha,"full_text_sha256":sha,"roster_record_digest":binding["roster_record_digest"],
          "scope":"MANIFESTATION_ONLY_NO_RESIDENCE_OR_MEMBERSHIP","semantic_review_status":"REVIEWED_CAUSE_AND_RESULT"}
        receipt=a.seal_review(binding,{"delivery_id":a.EPISODE,"metadata":{"day":596,"hour":"20h17"},
               "prose":text,"full_text":text,"r33_review":{"aurora_manifestation":review}})
        return binding,receipt
    def test_actual_manifestation_in_disposable_codex(self):
        binding,receipt=self.birth();rows=n.manifest_rows(self.root,binding)
        proof=self.ev["manifestation"]; source_sha=self.docs[0]["sha256"]
        before=p.file_sha(self.root/"canon/codex.sqlite")
        declared=[]
        for r in rows:
            profile=json.loads(r[5])["profile"]
            if not profile["named_concept"]:continue
            name=profile["design"]["name"]
            i=next(i for i,line in enumerate(self.lines[0],1) if i>proof["cause"]["line"] and name in line)
            declared.append({"id":r[0],"name":name,"domains":["Personagens"],"aliases":[],"line":i,"anchor":self.lines[0][i-1]})
        delta={"schema":c.SCHEMA,"episode":a.EPISODE,"prose_sha256":source_sha,
               "new_entities":declared,"events":[],"unresolved":[]}
        with sqlite3.connect(":memory:") as db:
            with sqlite3.connect((self.root/"canon/codex.sqlite").as_uri()+"?mode=ro",uri=True) as src:src.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            count=db.execute("SELECT count(*) FROM records").fetchone()[0]
            c.apply_delta(db,delta,self.raw[0],67,596,source_sha,{"genese"})
            result=n.materialize(db,rows,binding,receipt,delta,67,source_sha)
            self.assertEqual(result["persons"],10000)
            self.assertEqual(db.execute("SELECT count(*) FROM records").fetchone()[0],count+10000)
            self.assertEqual(n.materialize(db,rows,binding,receipt,delta,67,source_sha)["status"],"IDEMPOTENT")
            self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
        self.assertEqual(p.file_sha(self.root/"canon/codex.sqlite"),before)
    def welcome_review(self):
        e=self.ev["welcome"];ev={}
        mapping={"existing":"existing","temporary":"temporary_sets","sets":"temporary_sets","per_set":"temporary_sets",
          "sectors":"sectors","per_sector":"per_sector","homes":"homes","max_per_home":"homes","additional_capacity":"additional_capacity",
          "new_generation":"assembly_new","founders_present":"founders","founders_on_duty":"on_duty","other_participants":"other","total":"total"}
        for k,v in mapping.items():ev[k]=self.literal(1,e[v])
        # The sentence continues with a list that includes moradores. Bind the exact
        # attendance clause, not the list of participant categories.
        ev["other_participants"]["anchor"]="Setecentos e sessenta outros participantes"
        for k in ("accommodated","unlocated","without_accommodation","total_capacity"):
            ev[k]=self.literal(1,e[k]);ev[k]["context"]=self.literal(1,e[k+"_context"])
        # The first line says "2,000 available places", not a current resident census.
        return {"schema":welcome.SCHEMA,"cohort":"aurora-g2","source_sha256":self.docs[1]["sha256"],
          "scope":"AGGREGATE_ONLY_NO_RESIDENCE_MEMBERSHIP_OR_NEW_ORIGINS",
          "shelter":{"accommodated":10000,"existing":2000,"temporary":8000,"sets":200,"per_set":40,"sectors":10,"per_sector":1000,"unlocated":0,"without_accommodation":0},
          "housing":{"homes":400,"max_per_home":2,"additional_capacity":800,"total_capacity":10800},
          "assembly":{"new_generation":10000,"founders_present":240,"founders_on_duty":60,"other_participants":760,"total":11000},
          "clocks":{"shelter":{"day":596,"hour":"22h38"},"housing":{"day":597,"hour":"11h36"},"assembly":{"day":597,"hour":"15h42"}},
          "evidence":ev}
    def residence_review(self):
        e=self.ev["residence"]
        decision=self.literal(2,{"line":e["individual_dovara"]["line"]-2,"anchor":self.lines[2][e["individual_dovara"]["line"]-3]})
        agg=self.literal(2,e["aggregate_and_capacity"])
        return {"schema":residence.SCHEMA,"cohort":"aurora-g2","source_sha256":self.docs[2]["sha256"],"day":598,"hour":"10h06",
            "destination":"Horizonte Aberto","confirmed_choices":286,"unnamed_choices":284,
            "scope":"CHOICES_ONLY_NO_INFERRED_OCCUPANCY_OR_TOTAL_CENSUS",
            "named_choices":[{"person_id":"aurora-g2-00003","name":"Dovara Albacrest","evidence":self.literal(2,e["individual_dovara"])},
                            {"person_id":"aurora-g2-00006","name":"Brenara Silvadell","evidence":self.literal(2,e["individual_brenara"])}],
            "evidence":{"aggregate":agg,"capacity":agg,"individual_decision":decision}}
    def test_actual_ordered_simulation_observations(self):
        _,r=self.birth(); source=sim.expected(r)
        h0={"episode_id":"LVI-C12-PII-D595-AUTHOR-SOURCE","day":595,"hour":"21h36","sequence":66}
        h1={"episode_id":a.EPISODE,"day":596,"hour":"20h17","sequence":67}
        h2={"episode_id":welcome.EPISODE,"day":597,"hour":"23h18","sequence":68}
        h3={"episode_id":residence.EPISODE,"day":598,"hour":"23h18","sequence":69}
        prior=lambda h:{"head":h,"clock":w.clock(h)}
        one=sim.append_event(prior(h0),h1,{"source_sha256":self.docs[0]["sha256"],sim.KEY:source},self.lines[0],[])
        two=sim.append_event(prior(h1),h2,{"source_sha256":self.docs[1]["sha256"],welcome.KEY:self.welcome_review()},self.lines[1],[])
        three=sim.append_event(prior(h2),h3,{"source_sha256":self.docs[2]["sha256"],residence.KEY:self.residence_review()},self.lines[2],[])
        all_entries=[{"target":h,"events":events} for h,events in zip((h1,h2,h3),(one,two,three))]
        obs=census.observations(all_entries,"tres-arcos")
        self.assertEqual(obs["observations"]["origins"]["values"]["person_origins"],10000)
        self.assertEqual(obs["observations"]["housing"]["values"]["total_capacity"],10800)
        self.assertEqual(obs["observations"]["assembly"]["values"]["total"],11000)
        self.assertEqual(obs["observations"]["residence_choices"]["values"]["confirmed_choices"],286)
        self.assertEqual(obs["observations"]["residence_choices"]["values"]["unnamed_choices"],284)
        self.assertIsNone(obs["individual_permanent_residence"])
        self.assertIsNone(obs["individual_military_membership"])
        self.assertTrue(all(not event["changes"] for entry in all_entries for event in entry["events"]))
        bad=self.residence_review();bad["named_choices"][0]["person_id"]="aurora-g2-00004"
        with self.assertRaisesRegex(ValueError,"named residence"):
            sim.append_event(prior(h2),h3,{"source_sha256":self.docs[2]["sha256"],residence.KEY:bad},self.lines[2],[])
        bad=self.residence_review();bad["unnamed_choices"]=0
        with self.assertRaisesRegex(ValueError,"residence count"):
            sim.append_event(prior(h2),h3,{"source_sha256":self.docs[2]["sha256"],residence.KEY:bad},self.lines[2],[])

    def test_literal_overnight_recovery_only(self):
        raw=self.raw[1]
        body="\n".join(self.lines[1][7173-7137:11142-7137+1])+"\n"
        body=re.sub(r"(?m)^([IVX]{1,8})\. (.+)$",r"## \1 — \2",body)
        body=re.sub(r"(?m)^([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ .'-]{1,44}) - (.+)$",r"**\1 -** \2",body)
        # Remove only complete presentation-only SVG lines; preserve narrative
        # and original line positions. The raw export remains immutable.
        body="\n".join("" if re.fullmatch(r"<svg\b.*</svg>",line) else line for line in body.split("\n"))
        previous={"episode_id":"LVI-C12-PIII-D596-R2-AUTHOR-SOURCE","book":"Livro VI",
                  "chapter":12,"part":"III","sequence":67,"day":596,"hour":"20h17"}
        meta={"book":"Livro VI","chapter":12,"part":"IV","day":597,"hour":"23h18","location":"Base Aurora"}
        # A single body byte or a different predecessor must not inherit the exception.
        self.assertTrue(g._is_exact_aurora_r2_overnight(previous,meta,body))
        g._chronology(previous,meta,prose=body)
        self.assertFalse(g._is_exact_aurora_r2_overnight(previous,meta,body+"\n"))
        with self.assertRaisesRegex(Exception,"only its current calendar day"):
            g._chronology(previous,meta,prose=body+"\n")
        self.assertFalse(g._is_exact_aurora_r2_overnight(dict(previous,sequence=66),meta,body))

if __name__=="__main__":unittest.main()
