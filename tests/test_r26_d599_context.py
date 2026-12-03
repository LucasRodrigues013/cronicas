import unittest

from worldroot import r26_fantasy_directors as director


class NarrativeMotifContextTests(unittest.TestCase):
    LUCAS = ("Agora podia transformar matéria.\n\n"
             "Não precisava fingir que aquela capacidade era pequena.\n\n"
             "Mas também não desejava criar uma nave cuja única qualidade fosse parecer com uma nave.")
    VARO = ("A função de Marechal Supremo permanecia em processo de encaminhamento institucional. "
            "Varo não precisava fingir que já havia recebido uma designação definitiva "
            "para trabalhar na integração que os comandantes lhe haviam confiado.")

    def test_exact_source_contexts(self):
        for context in (self.LUCAS, self.VARO):
            self.assertEqual(director.backstage_intrusions("Antes.\n\n"+context+"\n\nDepois."), [])
        self.assertEqual(director.backstage_intrusions(self.LUCAS+"\n\n"+self.VARO), [])

    def test_ambiguous_phrase_elsewhere_remains_blocking(self):
        for altered in (
            "Não precisava fingir que a validação passou.",
            self.LUCAS.replace("capacidade era pequena", "auditoria tinha sido executada"),
            self.VARO.replace("Varo", "O narrador"),
            "prefixo "+self.LUCAS,
            self.VARO+" para satisfazer o motor",
        ):
            self.assertTrue(director.backstage_intrusions(altered), altered)

    def test_every_other_original_motif_still_blocks(self):
        for phrase in ("não era uma prova", "não tinha mana", "conforme as regras",
                       "não foi um nerf", "não havia sido aprovado",
                       "não declarou uma evolução inventada",
                       "precisava ser verificado pelo motor", "não precisava fingir"):
            result = director.backstage_intrusions(self.LUCAS+"\n\n"+phrase+"\n\n"+self.VARO)
            self.assertEqual([m[1] for m in result], [phrase])

    def test_repeat_director_uses_narrow_classifier(self):
        errors=[]
        review={"variation_decision":"A narrativa alterna ações observadas e convivência.",
                "pacing_justification":"A cadência foi avaliada em função dos acontecimentos e de seus efeitos concretos."}
        director._repeat(self.LUCAS+"\n\n"+self.VARO, review, errors, None)
        self.assertNotIn("R26_REPEAT: obvious backstage justification leaked into fiction", errors)
        errors=[]
        director._repeat(self.LUCAS+"\n\nNão precisava fingir que o motor havia validado.", review, errors, None)
        self.assertIn("R26_REPEAT: obvious backstage justification leaked into fiction", errors)


if __name__ == "__main__":
    unittest.main()
