"""Synthetic simulation origin/residency separation tests."""
import unittest
from worldroot import aurora_simulation as s, aurora_manifestation as a
from worldroot import world_simulation as w, world_simulation_guards as guards

class AuroraSimulationTests(unittest.TestCase):
    def setUp(self):
        self.prior={"clock":w.clock({"day":595,"hour":"21h36"})}
        self.target={"episode_id":a.EPISODE,"day":596,"hour":"18h00"}
        self.lines=["GÊNESE surgiu.","Dez mil novas pessoas despertaram."]
        self.e={"schema":a.SCHEMA,"event_id":a.EPISODE+"-aurora-g2","cohort":"aurora-g2",
             "count":10000,"day":596,"clock":"12h00","creator_id":"lucas","power_id":"genese",
             "location":"Base Aurora","source_sha256":"a"*64,"cause":{"line":1,"anchor":self.lines[0]},
             "result":{"line":2,"anchor":self.lines[1]},"review_sha256":"b"*64,
             "resident_delta":0,"membership_delta":0}
        self.review={"source_sha256":"a"*64,"genesis_manifestation":self.e,"claims":[]}
    def append(self):return s.append_event(self.prior,self.target,self.review,self.lines,[])
    def test_distinct_origin_does_not_change_population(self):
        r=self.append()
        self.assertEqual(r[0]["person_origins"],10000)
        self.assertEqual(r[0]["changes"],[])
        self.assertEqual(r[0]["resident_delta"],0)
        self.assertEqual(r,self.append())
    def test_birth_double_count_rejected(self):
        self.review["interventions"]=[{"kind":"birth","source":{"line":2,"cause_line":1}}]
        with self.assertRaisesRegex(ValueError,"counted again"):self.append()
    def test_missing_manifestation_rejected(self):
        self.review.pop("genesis_manifestation")
        with self.assertRaisesRegex(ValueError,"Missing distinct"):self.append()
    def test_residency_injection_rejected(self):
        self.e["resident_delta"]=10000
        with self.assertRaises(ValueError):self.append()
    def test_source_mismatch(self):
        self.e["result"]["anchor"]="absent"
        with self.assertRaises(ValueError):self.append()
    def test_lexical_origin_not_residence(self):
        matches=guards.population_candidates(self.lines,aurora_grammar=True)
        self.assertTrue(matches)
        x=matches[-1]
        self.review["population_non_state_mentions"]=[{**x,"event_id":self.e["event_id"],
                "classification":"GENESIS_ORIGIN","reason":"Origins, not permanent residence"}]
        guards.check_population_review(self.lines,self.review,w.need)
        self.lines[1]="Dez mil novos moradores despertaram."
        x=guards.population_candidates(self.lines,aurora_grammar=True)[-1]
        self.review["population_non_state_mentions"]=[{**x,"event_id":self.e["event_id"],
                "classification":"GENESIS_ORIGIN","reason":"Origins, not permanent residence"}]
        with self.assertRaises(ValueError):guards.check_population_review(self.lines,self.review,w.need)
    def test_recovered_reference_is_not_a_second_event(self):
        self.lines=["**LUCAS -** Eu vou criar dez mil pessoas daqui a pouco!",
                    "GÊNESE surgiu.","Dez mil novas pessoas despertaram.",
                    "**LUCAS -** Não dá pra conhecer dez mil pessoas num dia, né?"]
        self.e["cause"]={"line":2,"anchor":self.lines[1]}
        self.e["result"]={"line":3,"anchor":self.lines[2]}
        for line in (1,4):
            candidate={"line":line,"value":10000}
            exclusion={"event_id":self.e["event_id"]}
            self.assertTrue(s.origin_exclusion(candidate,exclusion,self.lines,self.review))
            self.e["cohort"]="wrong"
            self.assertFalse(s.origin_exclusion(candidate,exclusion,self.lines,self.review))
            self.e["cohort"]="aurora-g2"
        self.lines[3]="Dez mil moradores."
        self.assertFalse(s.origin_exclusion({"line":4,"value":10000},exclusion,self.lines,self.review))
    def test_aurora_population_noun_boundaries(self):
        self.assertEqual(guards.population_candidates(
            ["Criações pessoais intermediárias identificadas  12"],aurora_grammar=True),[])
        self.assertTrue(guards.population_candidates(
            ["12 pessoas","dez mil novas pessoas","12 moradores"],aurora_grammar=True))
        self.assertTrue(guards.population_candidates(
            ["Criações pessoais intermediárias identificadas  12"],aurora_grammar=False))
    def test_legacy_unchanged(self):
        target={**self.target,"episode_id":"old"}
        events=[{"id":"old","minute":3}]
        self.assertEqual(s.append_event(self.prior,target,{},self.lines,events),events)
if __name__=="__main__":unittest.main()
