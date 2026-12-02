import unittest
from worldroot import aurora_residence as r, world_simulation_guards as g

class ResidenceReferenceTests(unittest.TestCase):
    def test_exact_non_census_references(self):
        for native in (False,True):
            k="**KAEL -** " if native else "KAEL: "
            l="**LYSA -** " if native else "LYSA: "
            lines=[k+"Lembro de você prometendo um milhão de habitantes e sendo corrigido por Lysa.",
                   "Havia decisões residenciais confirmadas de 286 integrantes da nova geração.",
                   "",l+"Neste primeiro conjunto conciliado, sim. Não são toda a população nova, e não vou adicionar automaticamente os outros 9.714 ao total residencial."]
            observation={"schema":r.SCHEMA,"cohort":"aurora-g2","day":598,"confirmed_choices":286,
                "scope":"CHOICES_ONLY_NO_INFERRED_OCCUPANCY_OR_TOTAL_CENSUS","source_sha256":"a"*64,
                "evidence":{"aggregate":{"line":2,"anchor":lines[1]}}}
            review={"source_sha256":"a"*64,r.KEY:observation}
            candidates=g.population_candidates(lines,aurora_grammar=True)
            self.assertEqual([x["value"] for x in candidates],[1000000,9714])
            ex={"classification":"AURORA_RESIDENCE_REFERENCE"}
            for c in candidates:self.assertTrue(r.exclusion(c,ex,lines,review))
            self.assertFalse(r.exclusion(dict(candidates[-1],value=9713),ex,lines,review))
            self.assertFalse(r.exclusion(candidates[-1],ex,lines,{**review,"source_sha256":"b"*64}))
            altered=list(lines);altered[-1]=altered[-1].replace("não vou adicionar","vou adicionar")
            self.assertFalse(r.exclusion(candidates[-1],ex,altered,review))
            self.assertFalse(r.exclusion(candidates[-1],ex,lines,{**review,r.KEY:{**observation,"confirmed_choices":287}}))
            self.assertFalse(r.exclusion(candidates[-1],ex,lines,{"source_sha256":"a"*64}))
if __name__=="__main__":unittest.main()
