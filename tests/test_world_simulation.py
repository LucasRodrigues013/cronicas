import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from worldroot import world_simulation as w

def fixture():
    def metric(domain,value,**extra): return dict(domain=domain,value=value,evidence={},**extra)
    def city(pop,cap):
        return dict(coverage={d:"UNKNOWN" for d in w.DOMAINS},metrics={
            "population":metric("demography",pop,limits=["housing","water"]),
            "housing":metric("housing",cap),"water":metric("infrastructure",cap),
            "output":metric("industry",0),"materials":metric("industry",100)})
    def rule(id,kind,changes,**extra):
        return dict(id=id,kind=kind,actor="team",cause="fixture",model_ref="synthetic",
                    period_minutes=60,first_due=1500,max_runs=10,
                    changes=[dict(entity=e,metric=m,delta=d) for e,m,d in changes],**extra)
    base=dict(episode_id="D1",sequence=1,day=1,hour="00h00",closure_sha256="a"*64)
    return dict(schema=w.VERSION,model_status="AUTHOR_APPROVED",approval_ref="fixture",
                baseline=base,entities={"city":city(100,150),"origin":city(100,200)},
                demography_policy={e:dict(model_ref="synthetic",birth=dict(per_million_per_day=10000,max_burst=5),death=dict(per_million_per_day=10000,max_burst=5)) for e in ("city","origin")},
                migration_routes={"route":dict(origin="origin",destination="city",travel_minutes=60,max_group=5,max_people_per_day=120,model_ref="synthetic")},
                rules=[rule("migration","migration",[("origin","population",-5),("city","population",5)],route_ref="route"),
                       rule("forge","activity",[("city","materials",-2),("city","output",10)])])
def target(s,hour,seq=None):
    return dict(s["head"],episode_id="D2",sequence=seq or s["head"]["sequence"]+1,hour=hour)
class WorldSimulationTests(unittest.TestCase):
    def test_balanced_and_fast_industry(self):
        c=fixture(); s=w.initial(c); n,e=w.advance(c,s,target(s,"02h00"))
        self.assertEqual(n["metrics"]["city"]["population"],110)
        self.assertEqual(n["metrics"]["origin"]["population"],90)
        self.assertEqual(n["metrics"]["city"]["output"],20)
        self.assertEqual(n["metrics"]["city"]["materials"],96)
        self.assertEqual(len(e),4);self.assertEqual(s["metrics"]["city"]["population"],100)
    def test_partition_and_same_time(self):
        c=fixture();s=w.initial(c);a,_=w.advance(c,s,target(s,"02h00"))
        b,_=w.advance(c,s,target(s,"01h00"));b,_=w.advance(c,b,target(b,"02h00"))
        self.assertEqual(a["metrics"],b["metrics"]);self.assertEqual(a["rules"],b["rules"])
        n,e=w.advance(c,b,target(b,"02h00"));self.assertEqual(e,[]);self.assertEqual(n["metrics"],b["metrics"])
    def test_reject_population_magic(self):
        c=fixture();c["rules"][1]["changes"]=[dict(entity="city",metric="population",delta=10000000)]
        with self.assertRaises(w.SimulationError): w.validate(c)
    def test_capacity_atomic(self):
        c=fixture();c["entities"]["city"]["metrics"]["housing"]["value"]=102
        s=w.initial(c);n,e=w.advance(c,s,target(s,"01h00"))
        self.assertEqual(n["metrics"]["origin"]["population"],100)
        self.assertEqual(n["metrics"]["city"]["population"],100)
        self.assertIn("CAPACITY_EXCEEDED",[x["status"] for x in e])
    def test_unknown_not_zero(self):
        c=fixture();c["entities"]["city"]["metrics"]["population"]["value"]=None
        s=w.initial(c);n,e=w.advance(c,s,target(s,"01h00"))
        self.assertIsNone(n["metrics"]["city"]["population"])
        self.assertIn("UNKNOWN_BASELINE",[x["status"] for x in e])
    def test_unknown_capacity(self):
        c=fixture();c["entities"]["city"]["metrics"]["water"]["value"]=None
        s=w.initial(c);n,e=w.advance(c,s,target(s,"01h00"))
        self.assertIn("UNKNOWN_CAPACITY",[x["status"] for x in e])
    def test_reject_unbalanced_migration(self):
        c=fixture();c["rules"][0]["changes"][0]["delta"]=-4
        with self.assertRaises(w.SimulationError): w.validate(c)
    def test_no_negative_resources(self):
        c=fixture();c["entities"]["city"]["metrics"]["materials"]["value"]=1
        s=w.initial(c);n,e=w.advance(c,s,target(s,"01h00"))
        self.assertEqual(n["metrics"]["city"]["output"],0)
        self.assertIn("INSUFFICIENT_RESOURCE",[x["status"] for x in e])
    def test_reject_changed_config_and_clock(self):
        c=fixture();s=w.initial(c);c2=copy.deepcopy(c);c2["approval_ref"]="other"
        with self.assertRaises(w.SimulationError): w.advance(c2,s,target(s,"01h00"))
        with self.assertRaises(w.SimulationError): w.advance(c,s,target(s,"01h00",3))
        with self.assertRaises(w.SimulationError): w.advance(c,s,dict(target(s,"01h00"),day=0))
    def test_no_unapproved_model(self):
        c=fixture();c["model_status"]="PROPOSAL"
        with self.assertRaises(w.SimulationError): w.initial(c)
    def test_dependency_cycle(self):
        c=fixture();c["rules"][0]["requires"]=["forge"];c["rules"][1]["requires"]=["migration"]
        with self.assertRaises(w.SimulationError): w.validate(c)
    def test_birth_rate_is_not_instant(self):
        c=fixture(); c["rules"]=[dict(id="birth",kind="birth",actor="team",cause="fixture",model_ref="synthetic",period_minutes=60,first_due=1500,max_runs=2,changes=[dict(entity="city",metric="population",delta=1)])]
        s=w.initial(c); n,events=w.advance(c,s,target(s,"02h00"))
        self.assertEqual(n["metrics"]["city"]["population"],100)
        self.assertEqual([x["status"] for x in events],["VITAL_RATE_LIMIT","VITAL_RATE_LIMIT"])
    def test_migration_requires_time_and_calibrated_route(self):
        c=fixture();c["migration_routes"]["route"]["travel_minutes"]=61
        with self.assertRaises(w.SimulationError): w.initial(c)
        c=fixture();c["rules"][0]["changes"][0]["delta"]=-6;c["rules"][0]["changes"][1]["delta"]=6
        with self.assertRaises(w.SimulationError): w.initial(c)
    def test_shared_route_credit(self):
        c=fixture(); x=copy.deepcopy(c["rules"][0]); x["id"]="migration2";c["rules"].append(x)
        s=w.initial(c); n,events=w.advance(c,s,target(s,"01h00"))
        self.assertEqual(n["metrics"]["city"]["population"],105)
        self.assertIn("ROUTE_RATE_LIMIT",[e["status"] for e in events])
    def test_population_lexical_guard(self):
        from worldroot import world_simulation_guards as g
        lines=["Três Arcos tem 10 milhões de pessoas.","Population 105","A cidade tem 100.000 habitantes."]
        self.assertEqual([x["value"] for x in g.population_candidates(lines)],[10000000,105,100000])
        with self.assertRaises(w.SimulationError):
            g.check_population_review(lines,{"claims":[]},w.need)
        g.check_population_review(lines,{"claims":[dict(line=i+1,value=v,metric="population") for i,v in enumerate([10000000,105,100000])]},w.need)
    def test_transit_conserves_people_across_turns(self):
        from worldroot.world_simulation_transport import balances
        c=fixture();c["transport_mode"]="DEPARTURE_ARRIVAL"
        c["migration_routes"]["route"]["travel_minutes"]=90
        s=w.initial(c);a,events=w.advance(c,s,target(s,"01h00"))
        self.assertEqual(a["metrics"]["origin"]["population"],95)
        self.assertEqual(a["metrics"]["city"]["population"],100)
        self.assertEqual(sum(x["people"] for x in a["transit"].values()),5)
        self.assertEqual(balances(a),200)
        self.assertEqual([x["kind"] for x in events if x["status"]=="APPLIED" and x["rule"]=="migration"],["migration_departure"])
        b,events=w.advance(c,a,target(a,"02h30"))
        self.assertEqual(b["metrics"]["city"]["population"],105)
        self.assertEqual(balances(b),200)
        self.assertTrue(any(x["kind"]=="migration_arrival" and x["status"]=="APPLIED" for x in events))
        one,_=w.advance(c,s,target(s,"02h30"))
        self.assertEqual(one["metrics"],b["metrics"]);self.assertEqual(one["transit"],b["transit"])
    def test_transit_reserves_capacity(self):
        c=fixture();c["transport_mode"]="DEPARTURE_ARRIVAL";c["migration_routes"]["route"]["travel_minutes"]=180
        c["entities"]["city"]["metrics"]["housing"]["value"]=105
        s=w.initial(c);n,events=w.advance(c,s,target(s,"02h00"))
        self.assertEqual(n["metrics"]["origin"]["population"],95)
        self.assertIn("CAPACITY_EXCEEDED",[x["status"] for x in events])
    def test_spelled_population_claims(self):
        from worldroot import world_simulation_guards as g
        self.assertEqual([x["value"] for x in g.population_candidates(["Três Arcos tem dez milhões de pessoas."])],[10000000])
        self.assertEqual([x["value"] for x in g.population_candidates(["Capacidade para cem mil habitantes."])],[100000])
        self.assertEqual([x["value"] for x in g.population_candidates(["A cidade tem 100 mil moradores."])],[100000])
    def test_first_observed_census_cannot_overwrite_or_use_capacity(self):
        from worldroot.world_simulation_revisions import revise
        c=fixture();c["entities"]["city"]["metrics"]["population"]["value"]=None
        s=w.initial(c);h=target(s,"01h00");n,events=w.advance(c,s,h)
        lines=["Censo concluído pelo cadastro.","Population 105"]
        rev=dict(source_sha256="a"*64,claims=[dict(line=2,anchor=lines[1],entity="city",metric="population",value=105)],
            first_observations=[dict(entity="city",metric="population",value=105,minute=w.clock(h),classification="RESIDENT_COUNT",scope="PERMANENT_RESIDENTS",
            review_status="SOURCE_BOUND_MEASURED_OBSERVATION",source=dict(sha256="a"*64,line=2,anchor=lines[1],cause_line=1,cause_anchor=lines[0]))])
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);c2,n2,receipt=revise(root,c,n,h,rev,lines)
            self.assertEqual(n2["metrics"]["city"]["population"],105)
            self.assertEqual(n2["population_baselines"]["city"]["head"],h)
            self.assertNotEqual(w.digest(c),w.digest(c2))
            self.assertEqual(w.validate_claims(c2,s,n2,h,rev,lines,events,receipt),w.digest(rev))
            with self.assertRaises(w.SimulationError):revise(root,c2,n2,h,rev,lines)
            bad=copy.deepcopy(rev);bad["first_observations"][0]["value"]=10000000
            with self.assertRaises(w.SimulationError):revise(root,c,n,h,bad,lines)
            bad=copy.deepcopy(rev);bad["first_observations"][0]["source"]["anchor"]="Capacidade Population 105"
            with self.assertRaises(w.SimulationError):revise(root,c,n,h,bad,[lines[0],"Capacidade Population 105"])
    def test_model_revision_requires_exact_separate_approval(self):
        from worldroot.world_simulation_revisions import revise
        c=fixture();s=w.initial(c);h=target(s,"01h00");n,_=w.advance(c,s,h)
        line="The team approved a shorter work schedule."
        source=dict(sha256="a"*64,line=1,anchor=line,cause_line=1,cause_anchor=line)
        change=dict(schema="worldroot-model-revision-v1",previous_config_sha256=w.digest(c),reason="new schedule",source=source,retire_rules=["forge"],
                    new_rules=[dict(id="forge-v2",kind="activity",actor="team",cause="tested method",model_ref="author approved",period_minutes=30,first_after_minutes=30,max_runs=10,
                                    evidence=source,changes=[dict(entity="city",metric="output",delta=2)])])
        review=dict(source_sha256="a"*64,claims=[],model_revision=change)
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            with self.assertRaises(w.SimulationError):revise(root,c,n,h,review,[line])
            p=root/"ops/world_simulation_approvals/D2.json";p.parent.mkdir(parents=True)
            p.write_bytes(w.canonical(dict(author_source="USER_MESSAGE",episode_id="D2",proposal_sha256=w.digest(change),literal_user_approval="synthetic approval")))
            c2,n2,receipt=revise(root,c,n,h,review,[line])
            self.assertEqual(n2["metrics"],n["metrics"]);self.assertIn("forge",n2["retired_rules"])
            self.assertNotEqual(w.digest(c2),w.digest(c))
            end,_=w.advance(c2,n2,target(n2,"02h00"))
            self.assertEqual(end["metrics"]["city"]["output"],n["metrics"]["city"]["output"]+4)
            self.assertIsNotNone(receipt["model_change"])
    def test_milestone_requires_actual_cumulative_work(self):
        c=fixture();c["rules"].append(dict(id="milestone",kind="milestone",actor="team",cause="prepared design",model_ref="synthetic",
            period_minutes=60,first_due=1500,max_runs=1,requires_runs={"forge":2},deliverable="design packet",
            changes=[dict(entity="city",metric="housing",delta=1)]))
        s=w.initial(c);n,events=w.advance(c,s,target(s,"01h00"))
        self.assertFalse(any(x.get("deliverable") for x in events))
        n,events=w.advance(c,n,target(n,"02h00"))
        self.assertEqual([x["deliverable"] for x in events if x.get("deliverable")],["design packet"])
        n,events=w.advance(c,n,target(n,"03h00"))
        self.assertFalse(any(x.get("deliverable") for x in events))
    def test_false_population_exclusion_rejected(self):
        from worldroot import world_simulation_guards as g
        lines=["Três Arcos tem dez milhões de pessoas."]
        x=g.population_candidates(lines)[0]
        with self.assertRaises(w.SimulationError):
            g.check_population_review(lines,{"claims":[],"population_non_state_mentions":[dict(x,classification="HYPOTHETICAL",reason="claimed as estimate")]},w.need)
    def test_first_production_census_requires_capacity_and_sectors(self):
        from worldroot.world_simulation_revisions import revise
        c=fixture();c["entities"]["city"]["metrics"]["population"]["value"]=None
        for r in c["rules"]:r["evidence"]={}
        c["require_bound_preparation"]=True
        s=w.initial(c);h=target(s,"01h00");n,_=w.advance(c,s,h)
        lines=["Censo concluído pelo cadastro.","Population 105","Sector A: 50","Sector B: 55"]
        def ev(i):return dict(sha256="a"*64,line=i,anchor=lines[i-1],cause_line=1,cause_anchor=lines[0])
        observation=dict(entity="city",metric="population",value=105,minute=w.clock(h),classification="RESIDENT_COUNT",scope="PERMANENT_RESIDENTS",
            review_status="SOURCE_BOUND_MEASURED_OBSERVATION",source=ev(2),historical_reconciliation={"status":"HISTORICAL_GAP_EXPLICIT","reason":"No reconciled prior census"})
        review=dict(source_sha256="a"*64,claims=[],first_observations=[observation])
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            with self.assertRaises(w.SimulationError):revise(root,c,n,h,review,lines)
            observation["components"]=[dict(sector="a",value=50,source=ev(3)),dict(sector="b",value=55,source=ev(4))]
            c2,n2,receipt=revise(root,c,n,h,review,lines)
            self.assertEqual(n2["metrics"]["city"]["population"],105)
            n["metrics"]["city"]["water"]=None
            with self.assertRaises(w.SimulationError):revise(root,c,n,h,review,lines)
    def test_source_exceptional_death_has_no_population_assignment(self):
        c=fixture();s=w.initial(c);h=target(s,"01h00")
        lines=["A inundação causou 10 mortes.","A equipe confirmou as 10 mortes."]
        event=dict(id="loss",actor="team",kind="death",minute=1470,cause="flood",review_status="SOURCE_BOUND_CAUSAL_CHANGE",
            population_event_review="SOURCE_ONLY_NOT_ALREADY_MODELED",exceptional_death=True,exception_reason="documented catastrophe",
            changes=[dict(entity="city",metric="population",delta=-10)],
            source=dict(sha256="a"*64,line=2,anchor=lines[1],cause_line=1,cause_anchor=lines[0]))
        review=dict(source_sha256="a"*64,interventions=[event])
        ext=w.source_interventions(c,s,h,review,lines);n,events=w.advance(c,s,h,ext)
        self.assertEqual(n["metrics"]["city"]["population"],95)
        event["changes"][0]["delta"]=-1000
        with self.assertRaises(w.SimulationError):w.source_interventions(c,s,h,review,lines)
    def test_unconfigured_is_inert(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            self.assertIsNone(w.prepare_close(root,{}, {}, {}))
            self.assertEqual(w.persist(None),"NOT_CONFIGURED")
            self.assertEqual(list(root.iterdir()),[])
    def test_bound_replay_and_claim_gate(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);c=fixture()
            def write(p,obj): p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(w.canonical(obj))
            def receipt(e,seq,hour,prose):
                p=root/"episodes"/e/"draft/narrativa_integral.md";p.parent.mkdir(parents=True)
                p.write_text(prose,encoding="utf-8")
                sha=hashlib.sha256(p.read_bytes()).hexdigest()
                r=dict(episode_id=e,sequence=seq,metadata=dict(day=1,hour=hour),story_sha256=sha)
                return r,dict(episode_id=e,sequence=seq,day=1,hour=hour,closure_sha256=w.digest(r))
            r,h=receipt("D1",1,"00h00","Population 100; synthetic source\n")
            write(root/"canon/episodes/D1.json",r);write(root/"canon/HEAD.json",h)
            c["baseline"]=h
            for e in c["entities"].values():
                for name,m in e["metrics"].items():
                    m["evidence"]=dict(episode="D1",line=1,anchor="Population 100" if name=="population" else "synthetic",sha256=r["story_sha256"])
                    if name=="population":m["evidence"].update(classification="RESIDENT_COUNT",as_of_sequence=1)
            d=root/w.BASE;write(d/"config.json",c)
            r2,h2=receipt("D2",2,"01h00","Population 100\nThe team opened housing.\nHousing increased by 20.\nPopulation 105\n")
            review=dict(source_sha256=r2["story_sha256"],review_status="REVIEWED_ALL_QUANTITATIVE_WORLD_CLAIMS",
                        claims=[dict(line=1,anchor="Population 100",entity="city",metric="population",value=100,minute=1440),dict(line=4,anchor="Population 105",entity="city",metric="population",value=10000000)],
                        interventions=[dict(id="housing",actor="team",kind="milestone",minute=1470,cause="construction",review_status="SOURCE_BOUND_CAUSAL_CHANGE",changes=[dict(entity="city",metric="housing",delta=20)],source=dict(sha256=r2["story_sha256"],line=3,anchor="Housing increased by 20.",cause_line=2,cause_anchor="The team opened housing."))])
            write(d/"claims/D2.json",review)
            with self.assertRaises(w.SimulationError): w.prepare_close(root,h,h2,r2)
            self.assertFalse((d/"snapshot.json").exists())
            review["claims"][1]["value"]=105;write(d/"claims/D2.json",review)
            bad=copy.deepcopy(review);bad["interventions"][0]["changes"][0]["metric"]="population";write(d/"claims/D2.json",bad)
            with self.assertRaises(w.SimulationError):w.prepare_close(root,h,h2,r2)
            write(d/"claims/D2.json",review)
            prepared=w.prepare_close(root,h,h2,r2)
            write(root/"canon/episodes/D2.json",r2);w.persist(prepared);write(root/"canon/HEAD.json",h2)
            self.assertEqual(w.query(root,"city")["metrics"]["population"],105)
            self.assertEqual(w.query(root,"city")["metrics"]["housing"],170)
            self.assertEqual(w.census(root,"city")["recorded_model_flows"]["immigration"],5)
            self.assertEqual(w.census(root,"origin")["recorded_model_flows"]["emigration"],5)
            snap=w.read(d/"snapshot.json");snap["metrics"]["city"]["population"]=10000000
            write(d/"snapshot.json",snap)
            with self.assertRaises(w.SimulationError): w.query(root,"city")
if __name__=="__main__": unittest.main()
