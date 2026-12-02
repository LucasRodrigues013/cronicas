"""Synthetic aggregate invariants; no fabricated real manuscript or author choice."""
import copy,unittest
from worldroot import aurora_welcome as a, world_simulation as w
from worldroot.aurora_manifestation import EPISODE as BIRTH
class WelcomeTests(unittest.TestCase):
    def setUp(self):
        self.prior={"head":{"episode_id":BIRTH,"day":596,"sequence":67},"clock":w.clock({"day":596,"hour":"20h17"})}
        self.target={"episode_id":a.EPISODE,"day":597,"hour":"23h18","sequence":68}
        shelter={"accommodated":10000,"existing":2000,"temporary":8000,"sets":200,"per_set":40,"sectors":10,"per_sector":1000,"unlocated":0,"without_accommodation":0}
        housing={"homes":400,"max_per_home":2,"additional_capacity":800,"total_capacity":10800}
        assembly={"new_generation":10000,"founders_present":240,"founders_on_duty":60,"other_participants":760,"total":11000}
        self.lines=["10.000 pessoas com acomodação","2.000 vagas existentes","8.000 temporárias","200 conjuntos","40 lugares","10 setores","1.000 pessoas por setor","0 não localizados","0 sem acomodação","400 moradias","2 por cada casa","800 lugares adicionais","10.800 capacidade","10.000 recém-chegados","240 fundadores","60 em turnos","760 outros participantes","11.000 pessoas"]
        fields=[*shelter,*housing,*assembly]
        self.e={"schema":a.SCHEMA,"cohort":"aurora-g2","source_sha256":"a"*64,"scope":"AGGREGATE_ONLY_NO_RESIDENCE_MEMBERSHIP_OR_NEW_ORIGINS",
                "shelter":shelter,"housing":housing,"assembly":assembly,
                "clocks":{"shelter":{"day":596,"hour":"22h38"},"housing":{"day":597,"hour":"10h00"},"assembly":{"day":597,"hour":"15h42"}},
                "evidence":{f:{"line":i+1,"anchor":self.lines[i]} for i,f in enumerate(fields)}}
        self.review={"source_sha256":"a"*64,a.KEY:self.e}
    def run_events(self,events=()):
        return a.append_events(self.prior,self.target,self.review,self.lines,events)
    def test_valid_separate_metrics(self):
        events=self.run_events()
        self.assertEqual(len(events),3)
        self.assertEqual(events[0]["quantities"]["accommodated"],10000)
        self.assertEqual(events[1]["quantities"]["total_capacity"],10800)
        self.assertEqual(events[2]["quantities"]["total"],11000)
        self.assertTrue(all(not e["changes"] and e["resident_delta"]==e["membership_delta"]==e["person_origins"]==0 and e["individual_assignments"] is None for e in events))
        self.assertEqual(events,self.run_events())
    def test_capacity_double_count(self):
        self.e["housing"]["total_capacity"]=11800
        with self.assertRaisesRegex(ValueError,"Housing double count"):self.run_events()
    def test_founders_on_duty_not_attendees(self):
        self.e["assembly"]["total"]=11060
        with self.assertRaisesRegex(ValueError,"Assembly double count"):self.run_events()
    def test_missing_person(self):
        self.e["shelter"]["accommodated"]=9999
        with self.assertRaisesRegex(ValueError,"Shelter capacity"):self.run_events()
    def test_wrong_source(self):
        self.e["evidence"]["homes"]["anchor"]="invented"
        with self.assertRaisesRegex(ValueError,"literal welcome evidence"):self.run_events()
    def test_unknown_census_not_assigned(self):
        self.lines[9]="400 moradias e moradores"
        self.e["evidence"]["homes"]["anchor"]=self.lines[9]
        with self.assertRaisesRegex(ValueError,"Residence/census"):self.run_events()
    def test_prior_closed_required(self):
        self.prior["head"]["episode_id"]="rejected-R1"
        with self.assertRaisesRegex(ValueError,"actual closed D596 R2"):self.run_events()
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"Duplicate"):self.run_events(self.run_events())
    def test_no_legacy_changes(self):
        self.assertEqual(a.append_events(self.prior,{**self.target,"episode_id":"old"},{},[],[]),[])
    def test_no_automatic_population_flow(self):
        self.review["interventions"]=[{"changes":[{"metric":"population","delta":10000}],"source":{"line":1}}]
        with self.assertRaisesRegex(ValueError,"counted again"):self.run_events()
    def test_split_design_label_and_number(self):
        self.lines.extend(["Capacidade total","10.800"])
        self.e["evidence"]["total_capacity"]={"line":20,"anchor":"10.800","context":{"line":19,"anchor":"Capacidade total"}}
        self.assertEqual(self.run_events()[1]["quantities"]["total_capacity"],10800)
        self.e["evidence"]["total_capacity"]["context"]={"line":19,"anchor":"invented"}
        with self.assertRaisesRegex(ValueError,"adjacent welcome context"):self.run_events()
    def test_scope_injection(self):
        self.e["membership_delta"]=10000
        with self.assertRaisesRegex(ValueError,"Invalid Aurora welcome"):self.run_events()
    def test_exclusion_cannot_relabel_census(self):
        c={"line":18,"value":11000,"match":"11.000 pessoas"}
        x={"classification":"AURORA_WELCOME_AGGREGATE","group":"assembly","field":"total"}
        self.assertTrue(a.non_population_exclusion(c,x,self.lines,self.review))
        self.lines[17]+=" residentes"
        self.assertFalse(a.non_population_exclusion(c,x,self.lines,self.review))
    def test_repeated_source_references_are_not_new_population(self):
        self.lines.extend(["ENCONTRO DO NOVO HORIZONTE · PRESENÇAS NA ESPLANADA","","11.000 pessoas","","LEGADO DA GÊNESE","","10.312 pessoas","",a.LINEAGE_CONTEXT])
        x={"classification":"AURORA_WELCOME_AGGREGATE","group":"assembly","field":"total"}
        candidate={"line":21,"value":11000,"match":"11.000 pessoas"}
        self.assertTrue(a.non_population_exclusion(candidate,x,self.lines,self.review))
        self.assertFalse(a.non_population_exclusion(dict(candidate,value=11001),x,self.lines,self.review))
        self.lines[20]="11.000 moradores"
        self.assertFalse(a.non_population_exclusion(candidate,x,self.lines,self.review))
        lineage={"line":25,"value":10312,"match":"10.312 pessoas"}
        self.assertTrue(a.non_population_exclusion(lineage,{"classification":"AURORA_WELCOME_LINEAGE"},self.lines,self.review))
        self.lines[26]=""
        self.assertFalse(a.non_population_exclusion(lineage,{"classification":"AURORA_WELCOME_LINEAGE"},self.lines,self.review))
if __name__=="__main__":unittest.main()
