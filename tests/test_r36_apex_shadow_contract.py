import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from worldroot.r36_history_advisory import check_binding,validate_shadow_lanes,seal
from worldroot.git_cycle import sha,canonical
from worldroot.live_codex import shadow_field_review
from worldroot.r36_adaptive import compare_experiment

class ShadowContract(unittest.TestCase):
    def packet(self):
        req={"head":{"sequence":50},"requirements":[{"id":"q"}]}
        group={"group_id":"g","source":"ep","source_sha256":"sha","group_interval":[1,1],"group_anchor":"hash","line":1,"line_sha256":"hash","signals":[],"identity_status":"CANDIDATE_ONLY","knowledge_injection":False}
        public={"event_id":"e","episode":"ep","sequence":1,"day":1,"clock":"08h00","source_sha256":"sha","line":2,"anchor_sha256":"hash","signals":[],"scope":"PUBLIC_CANONICAL_LITERAL_ANCHOR_DIRECTOR_ONLY","identity_status":"UNRESOLVED_QUERY_MATCH","knowledge_injection":False,"semantic_certification":False}
        a={"shadow_mode":"public_anchor","request_sha256":sha(canonical(req)),"head_sha256":sha(canonical(req["head"])),"knowledge_injection":False,"canon_changed":False,"semantic_certification":False,"locator_count":2,"requirements":[{"requirement_id":"q","locators":[group],"public_anchor_locators":[public]}]}
        a["advisory_sha256"]=seal(a);return req,a
    def reseal(self,a):
        a.pop("advisory_sha256");a["advisory_sha256"]=seal(a)
    def test_shadow_is_not_production(self):
        r,a=self.packet()
        with self.assertRaises(ValueError):check_binding(r,a)
        self.assertEqual(validate_shadow_lanes(r,a)["locators"],2)
    def test_reject_leak_and_mixed_shapes(self):
        r,a=self.packet();p=a["requirements"][0]["public_anchor_locators"][0];p["anchor"]="secret";self.reseal(a)
        with self.assertRaises(ValueError):validate_shadow_lanes(r,a)
        del p["anchor"];a["requirements"][0]["locators"].append(p);self.reseal(a)
        with self.assertRaises(ValueError):validate_shadow_lanes(r,a)
    def test_duplicate_line(self):
        r,a=self.packet();a["requirements"][0]["public_anchor_locators"][0]["line"]=1;self.reseal(a)
        with self.assertRaises(ValueError):validate_shadow_lanes(r,a)
    def test_bounded_field_shadow_registry_only(self):
        h={"sequence":50};req={"project":"CRONICAS_DE_UM_NOVO_MUNDO","head":h}
        record={"id":"person","domains":["Personagens"],"natural_profile":{"fields":{"hair":{"status":"RECUPERADO","value":"dark"},"goals":{"status":"SEGREDO","scope":"AUTHOR_ONLY","value":"secret"}}}}
        with tempfile.TemporaryDirectory() as t:
            with patch("worldroot.git_cycle.load",return_value=h),patch("worldroot.git_cycle.verify_db"),patch("worldroot.live_codex.load_registry",return_value=({},"pin")),patch("worldroot.live_codex.all_records",return_value=[record]):
                out=shadow_field_review(t,req,["person"]);self.assertFalse(out["graph_used"])
                self.assertNotIn("secret",json.dumps(out));self.assertNotIn("dark",json.dumps(out));self.assertNotIn("hair",json.dumps(out))
                self.assertEqual(out["entities"][0]["field_status_counts"]["EDITORIAL_REFERENCE_NOT_CURRENT_STATE"],1)
                for ids in (["missing"],["person","person"],[]):
                    with self.assertRaises(ValueError):shadow_field_review(t,req,ids)
    def test_feedback_compare_and_preserve(self):
        rows=[{"case_id":"a","source_sha256":"a"*64,"direction":"avoid","baseline":"FAIL","candidate":"PASS"},{"case_id":"b","source_sha256":"b"*64,"direction":"preserve","baseline":"PASS","candidate":"UNKNOWN"}]
        out=compare_experiment(rows);self.assertEqual(out["paired_failure_reduction"],1)
        self.assertEqual(out["counts"]["preserve"]["lost"],1);self.assertFalse(out["longitudinal_recurrence_proven"])
        with self.assertRaises(ValueError):compare_experiment(rows+rows[:1])
    def test_no_baseline_failure_no_claim(self):
        row={"case_id":"a","source_sha256":"a"*64,"direction":"avoid","baseline":"PASS","candidate":"UNKNOWN"}
        self.assertIsNone(compare_experiment([row])["paired_failure_reduction"])


class RetrievalOptimization(unittest.TestCase):
    def test_sparse_group_work_and_order(self):
        from worldroot.r36_history_advisory import _group_postings,_matching_groups
        rows=[({"id":str(i)},[],{f"term{i}",f"bucket{i%13}"}) for i in range(3387)]
        postings=_group_postings(rows)
        queries=[{f"term{i*83}",f"term{i*83+1}"} for i in range(39)]
        visits=0
        for q in queries+[set(),{"missing"},{"bucket2"},{"term0","bucket2","term1"}]:
            actual=list(_matching_groups(rows,postings,q))
            self.assertEqual(actual,[r for r in rows if q&r[2]])
            if q in queries:visits+=len(actual)
        self.assertEqual(visits,78)
        print(f"R36 maturity synthetic: group visits baseline={3387*39}, candidate={visits}; index groups={len(rows)}")

    def test_complete_advisory_matches_original_scan(self):
        import worldroot.r36_history_advisory as h
        lines=["amber river", "amber river", "amber talvez river", "silver hill",
               "amber secret river", "## Escolhas", "amber hidden", "## Scene", "amber bridge"]
        roles=["Response"]*len(lines)
        groups=[]
        for i,line in enumerate(lines,1):
            groups.append({"id":f"g{i}","source":"synthetic","interval":[i,i],
                "source_sha256":"synthetic-source","anchor":h.sha(line),
                "authority":"HISTORICAL_RESPONSE_NOT_CANON_CERTIFIED",
                "visibility":"EDITORIAL_ONLY_NO_CHARACTER_INJECTION",
                "role":"Response","candidate_ids":[],"macro":0})
        head={"sequence":50}
        request={"project":h.PROJECT,"head":head,"requirements":[
            {"id":str(i),"query":q,"critical":True}
            for i,q in enumerate(["amber river","silver","unknown","amber","", "amber bridge"])]}
        pack={"groups":groups,"pack_sha256":"synthetic-pack"}
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            p=root/"canon/episodes/LVI-C09-PI-D579-AUTHOR-SOURCE.json"
            p.parent.mkdir(parents=True);p.write_text("{}")
            with (
                patch.object(h.g,"load",return_value=head),
                patch.object(h.g,"verify_db"),
                patch.object(h,"BASE_CLOSURE",h.blob(p.read_bytes())),
                patch.object(h.codex,"load_registry",return_value=({},h.BINDING)),
                patch.object(h.codex,"all_records",return_value=[]),
                patch.object(h,"index",return_value=({},{})),
                patch.object(h,"candidates",return_value=[]),
                patch.object(h,"source_data",return_value=({"synthetic":(lines,roles,"synthetic-source")},{"synthetic":{5}}))
            ):
                for mode in (None,"fusion","coverage"):
                    actual=h.retrieve(root,request,pack,shadow_mode=mode)
                    with patch.object(h,"_matching_groups",side_effect=lambda rows,postings,q:iter(rows)):
                        baseline=h.retrieve(root,request,pack,shadow_mode=mode)
                    self.assertEqual(actual,baseline)
                    self.assertEqual(actual["blocked_groups"]["closed_nonpublic_anchor"],1)
                    self.assertFalse(actual["knowledge_injection"])
                    self.assertFalse(actual["canon_changed"])
                    self.assertNotIn("secret",json.dumps(actual))
                    self.assertNotIn("hidden",json.dumps(actual))


class ApprovedEditorialFeedback(unittest.TestCase):
    def fixture(self):
        from worldroot.editorial_guard import POLICY_PATH
        from hashlib import sha256
        raw=POLICY_PATH.read_text(encoding="utf-8")
        pin=sha256(raw.encode()).hexdigest()
        lines=raw.splitlines(keepends=True)
        req={"schema":"worldroot-r33-request-v1","project":"CRONICAS_DE_UM_NOVO_MUNDO",
             "delivery_id":"SYNTHETIC-001","head":{"episode_id":"OLD-001"},"choice_sha256":"choice",
             "requirements":[],"reviewed":{},"domain_review":{},"scene_plan":[]}
        for i,rule in enumerate(("P04","P05","P28","P129"),1):
            lo=next(n for n,line in enumerate(lines,1) if line.strip()==f'"id": "{rule}",')
            hi=next(n for n in range(lo,len(lines)+1) if lines[n-1].lstrip().startswith('"directive":'))
            req["requirements"].append({"id":rule,"domain":"author_rule","role":"AuthorPolicy","critical":True,"query":rule})
            req["reviewed"][rule]={"source":"AUTHOR_POLICY","status":"REVIEWED_SUPPORTED",
                "line_start":lo,"line_end":hi,"anchor_sha":sha256("".join(lines[lo-1:hi]).encode()).hexdigest(),"claim":rule}
            req["scene_plan"].append({"scene":i,"purpose":"synthetic","ids":[rule]})
        return req,raw,pin

    def opt(self,req,pin):
        req["r36_editorial_feedback"]={"mode":"APPROVED_POLICY_ONLY","policy_sha256":pin}

    def test_actual_policy_projection_and_legacy(self):
        from worldroot.r36_adaptive import approved_policy_brief,verify_policy_brief
        req,raw,pin=self.fixture()
        self.assertIsNone(approved_policy_brief(req,raw,pin))
        self.opt(req,pin)
        out=approved_policy_brief(req,raw,pin)
        self.assertEqual([r["rule_id"] for r in out["rules"]],["P04","P05","P28","P129"])
        self.assertEqual([r["stance"] for r in out["rules"]],["MANTER","MANTER","MELHORAR","MELHORAR"])
        self.assertEqual([r["scenes"] for r in out["rules"]],[[1],[2],[3],[4]])
        self.assertTrue(all(r["directive"] and r["source_ids"] for r in out["rules"]))
        self.assertNotIn("quote",json.dumps(out))
        self.assertFalse(out["proposal_incorporation_executed"])
        self.assertEqual(verify_policy_brief(req,raw,pin,out,{"editorial_feedback_sha256":out["brief_sha256"]}),out["brief_sha256"])
        with self.assertRaises(ValueError):verify_policy_brief(req,raw,pin,out,{})
        print("R36 editorial actual policy / synthetic plan: legacy direct briefs=0; candidate directives=4; preserve=2; improve=2")

    def test_held_and_tamper(self):
        from worldroot.r36_adaptive import approved_policy_brief,verify_policy_brief
        req,raw,pin=self.fixture();self.opt(req,pin)
        req["r34_intent"]={"dimensions":{"fixture":{"requirement_id":"P05","rule":"P05","status":"held","scenes":[]}}}
        out=approved_policy_brief(req,raw,pin)
        self.assertEqual(out["rules"][1]["status"],"held")
        self.assertEqual(out["rules"][1]["scenes"],[])
        out["rules"][0]["directive"]="changed"
        with self.assertRaises(ValueError):verify_policy_brief(req,raw,pin,out,{"editorial_feedback_sha256":out["brief_sha256"]})
        with self.assertRaises(ValueError):approved_policy_brief(req,raw,"0"*64)
        req["reviewed"]["P05"]["anchor_sha"]="0"*64
        with self.assertRaises(ValueError):approved_policy_brief(req,raw,pin)

    def test_r33_preparation_consumer(self):
        from worldroot import r33_runtime as r
        req,raw,pin=self.fixture()
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/"requests"/(req["delivery_id"]+".json");p.parent.mkdir()
            base={"authority":{"choice_sha256":"choice","policy_sha256":pin},"preparation_sha256":"old","memory":{"missing":[]}}
            def prepare(*args):return dict(base)
            with (patch.object(r,"preparation",side_effect=prepare),
                  patch("worldroot.character_design.bind_request",return_value=None),
                  patch("worldroot.live_codex.bind_request",return_value=None),
                  patch("worldroot.r36_history_advisory.configured",return_value=None)):
                p.write_text(json.dumps(req))
                legacy=r.prepare_from_request(root,req)
                self.assertNotIn("editorial_feedback",legacy)
                saved=root/"preparations"/(req["delivery_id"]+".json")
                self.assertNotIn("editorial_feedback",json.loads(saved.read_text()))
                saved.unlink()
                self.opt(req,pin);p.write_text(json.dumps(req))
                candidate=r.prepare_from_request(root,req)
                packet=json.loads(saved.read_text())
                self.assertEqual(packet["editorial_feedback"],candidate["editorial_feedback"])
                self.assertEqual(len(candidate["editorial_feedback"]["rules"]),4)
                self.assertEqual(r.prepare_from_request(root,req)["result"],"IDEMPOTENT")


class CompoundHistoricalReview(unittest.TestCase):
    def fixture(self):
        from worldroot.memory_continuity import digest
        body="The merchant reported payment for the local segment.\nCargo arrived at the terminal.\n"
        def ref(claim,line):
            return {"source":"SYNTHETIC-EP","line_start":line,"line_end":line,"claim":claim,
                    "status":"REVIEWED_SUPPORTED","anchor_sha":digest(body.splitlines(keepends=True)[line-1])}
        req={"project":"CRONICAS_DE_UM_NOVO_MUNDO","head":{"sequence":50},"delivery_id":"SYNTHETIC-NEW",
             "requirements":[{"id":"transport","domain":"event","critical":True,"query":"cargo and payment"}],
             "r36_component_review":{"mode":"DIRECTOR_ONLY_REVIEW","requirements":{"transport":[
                 {"id":"local","claim":"Merchant reported local payment","status":"REVIEWED_SUPPORTED","reference":ref("Merchant reported local payment",1)},
                 {"id":"delivery","claim":"Cargo arrived","status":"REVIEWED_SUPPORTED","reference":ref("Cargo arrived",2)},
                 {"id":"full","claim":"Full settlement","status":"UNRESOLVED","reference":None}]}}}
        return req,body

    def test_partial_not_promoted_and_multiple_anchors(self):
        from worldroot.r36_reconciliation import review_requirement_components
        from worldroot.memory_continuity import coverage
        req,body=self.fixture()
        def review(root,head,atomic,refs):return coverage(atomic,refs,{"SYNTHETIC-EP":body})
        with patch("worldroot.memory_continuity.review_creation",side_effect=review):
            out=review_requirement_components(".",req)
            self.assertEqual((out["components"],out["anchored"],out["unresolved"]),(3,2,1))
            self.assertEqual(out["requirements"][0]["status"],"PARTIAL_COMPONENT_REVIEW")
            self.assertNotIn("locator",out["requirements"][0]["components"][2])
            self.assertFalse(out["knowledge_injection"]);self.assertFalse(out["semantic_certification"])
            self.assertFalse(out["canon_changed"])
            self.assertEqual(out,review_requirement_components(".",req))
            req["r36_component_review"]["requirements"]["transport"][0]["reference"]["anchor_sha"]="0"*64
            with self.assertRaises(ValueError):review_requirement_components(".",req)
        print("R36 compound review synthetic: 2 distinct anchored components; 1 unresolved; no semantic promotion")

    def test_r31_role_validation_and_complete_declared_components(self):
        from worldroot.r36_reconciliation import review_requirement_components
        from worldroot import memory_continuity as m
        req,body=self.fixture()
        req["r36_component_review"]["requirements"]["transport"].pop()
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/"canon/HEAD.json";p.parent.mkdir();p.write_text(json.dumps(req["head"]))
            with (patch.object(m,"read_verified_sources",return_value=(None,[])),
                  patch.object(m,"load_canonical",return_value=([{"id":"SYNTHETIC-EP","text":body}],[])),
                  patch("worldroot.character_design.load_design",return_value=None),
                  patch("worldroot.character_design.source_bodies",return_value={})):
                out=review_requirement_components(root,req)
                self.assertEqual(out["requirements"][0]["status"],"ALL_DECLARED_COMPONENTS_ANCHORED")
                self.assertFalse(out["semantic_certification"])
                req["r36_component_review"]["requirements"]["transport"][0]["reference"]["source"]="AUTHOR_POLICY"
                with self.assertRaises(ValueError):review_requirement_components(root,req)

    def test_opt_in_and_claim_binding(self):
        from worldroot.r36_reconciliation import review_requirement_components
        req,body=self.fixture()
        spec=req.pop("r36_component_review")
        self.assertIsNone(review_requirement_components(".",req))
        req["r36_component_review"]=spec
        spec["requirements"]["transport"][0]["claim"]="different claim"
        with self.assertRaises(ValueError):review_requirement_components(".",req)


class IntegratedScenePreparation(unittest.TestCase):
    def test_integrated_preparation_and_legacy(self):
        from collections import defaultdict
        from worldroot import r33_runtime as r
        from worldroot import r36_history_advisory as h
        from worldroot import memory_continuity as m
        req,raw,pin=ApprovedEditorialFeedback().fixture()
        compound,body=CompoundHistoricalReview().fixture()
        req["head"]["sequence"]=50
        req["requirements"].extend(compound["requirements"])
        req["reviewed"]["transport"]=compound["r36_component_review"]["requirements"]["transport"][1]["reference"]
        req["scene_plan"][0]["ids"].append("transport")
        req["domain_review"]={k:{"applicable":k in ("event","author_rule"),"reason":"synthetic"} for k in m.DOMAINS}
        auth={"choice_sha256":"choice","policy_sha256":pin}
        # Actual R33 and R31 coverage, real policy, synthetic archive, indexed R36.
        lines=body.splitlines()
        groups=[{"id":f"g{i}","source":"SYNTHETIC-EP","interval":[i,i],
                 "source_sha256":"fixture","anchor":h.sha(line),
                 "authority":"HISTORICAL_RESPONSE_NOT_CANON_CERTIFIED",
                 "visibility":"EDITORIAL_ONLY_NO_CHARACTER_INJECTION","role":"Response",
                 "candidate_ids":[],"macro":0} for i,line in enumerate(lines,1)]
        pack={"groups":groups,"pack_sha256":"fixture"}
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/"requests"/(req["delivery_id"]+".json");p.parent.mkdir()
            canon=root/"canon/HEAD.json";canon.parent.mkdir();canon.write_text(json.dumps(req["head"]))
            closure=root/"canon/episodes/LVI-C09-PI-D579-AUTHOR-SOURCE.json";closure.parent.mkdir();closure.write_text("{}")
            def advisory(root,request):return h.retrieve(root,request,pack)
            with (patch.object(r,"author_context",return_value=auth),
                  patch.object(m,"read_verified_sources",return_value=(None,[])),
                  patch.object(m,"load_canonical",return_value=([{"id":"SYNTHETIC-EP","text":body}],[])),
                  patch("worldroot.character_design.load_design",return_value=None),
                  patch("worldroot.character_design.source_bodies",return_value={}),
                  patch("worldroot.character_design.bind_request",return_value=None),
                  patch("worldroot.live_codex.bind_request",return_value={"scene_context":{"scenes":[{"scene":1,"source_status":"EDITORIAL_REGISTRY_ONLY_GRAPH_NOT_READY"}]}}),
                  patch.object(h.g,"verify_db"),
                  patch.object(h,"BASE_CLOSURE",h.blob(closure.read_bytes())),
                  patch.object(h.codex,"load_registry",return_value=({},h.BINDING)),
                  patch.object(h.codex,"all_records",return_value=[]),
                  patch.object(h,"index",return_value=({},{})),
                  patch.object(h,"candidates",return_value=[]),
                  patch.object(h,"source_data",return_value=({"SYNTHETIC-EP":(lines,["Response"]*len(lines),"fixture")},defaultdict(set))),
                  patch.object(h,"configured",side_effect=advisory)):
                p.write_text(json.dumps(req))
                legacy=r.prepare_from_request(root,req)
                saved=root/"preparations"/(req["delivery_id"]+".json")
                old=json.loads(saved.read_text());saved.unlink()
                self.assertNotIn("scene_review_context",legacy)
                req["r36_editorial_feedback"]={"mode":"APPROVED_POLICY_ONLY","policy_sha256":pin}
                req["r36_component_review"]=compound["r36_component_review"]
                p.write_text(json.dumps(req))
                result=r.prepare_from_request(root,req);new=json.loads(saved.read_text())
                self.assertEqual(new["memory"],old["memory"])
                self.assertEqual(new["historical_editorial_recovery"]["requirements"],old["historical_editorial_recovery"]["requirements"])
                ctx=result["scene_review_context"];self.assertEqual(ctx,new["scene_review_context"])
                self.assertEqual(len(ctx["scenes"]),4)
                scene=ctx["scenes"][0];self.assertEqual(scene["codex_scene"],1)
                self.assertEqual(scene["requirements"][0]["editorial_rule"]["status"],"PLANNED")
                item=scene["requirements"][1]
                self.assertGreater(item["historical_candidates"]["count"],0)
                self.assertEqual(item["component_review"]["unresolved_ids"],["full"])
                self.assertEqual(item["component_review"]["anchored_ids"],["local","delivery"])
                self.assertFalse(ctx["knowledge_injection"])
                self.assertNotIn('"claim"',json.dumps(ctx));self.assertNotIn('"directive"',json.dumps(ctx))
                self.assertEqual(r.prepare_from_request(root,req)["result"],"IDEMPOTENT")
                self.assertEqual(r.scene_review_context(req,new),ctx)
                absent=dict(new);absent.pop("historical_editorial_recovery")
                self.assertEqual(r.scene_review_context(req,absent)["scenes"][0]["requirements"][1]["historical_candidates"]["status"],"NOT_CONFIGURED")
                print("R36 integrated preparation: legacy scene routing=0; candidate scenes=4; preserved historical results; 4 approved directives; 2 anchored components; 1 unresolved")

    def test_held_policy_stays_held(self):
        from worldroot.r33_runtime import scene_review_context
        req={"requirements":[{"id":"p","role":"AuthorPolicy","critical":True}],"scene_plan":[{"scene":1,"ids":["p"]}],
             "r36_editorial_feedback":{}}
        packet={"memory":{"missing":[]},"editorial_feedback":{"rules":[{"requirement_id":"p","rule_id":"P05","stance":"MANTER","status":"held","scenes":[]}]}}
        self.assertEqual(scene_review_context(req,packet)["scenes"][0]["requirements"][0]["editorial_rule"]["status"],"HELD")
