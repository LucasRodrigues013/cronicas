import unittest

from worldroot import r26_fantasy_directors as director


class D601NarrativeContextTests(unittest.TestCase):
    def test_exact_contexts_only(self):
        for context, motif in director._D601_MOTIF_CONTEXTS:
            self.assertEqual(director.backstage_intrusions("Antes.\n\n"+context+"\n\nDepois."), [])
            self.assertTrue(director.backstage_intrusions("prefixo "+context))
            self.assertTrue(director.backstage_intrusions(context+" auditoria"))
            self.assertTrue(director.backstage_intrusions(motif+" da validação editorial"))
            self.assertTrue(director.backstage_intrusions(context.replace(".", "!", 1)))
            self.assertEqual([m[1].casefold() for m in director.backstage_intrusions(context+"\n\n"+motif)], [motif])

    def test_all_original_motifs_remain_blocking_outside_contexts(self):
        for phrase in ("não era uma prova", "não precisava fingir", "não tinha mana",
                       "conforme as regras", "não foi um nerf", "não havia sido aprovado",
                       "não declarou uma evolução inventada", "precisava ser verificado pelo motor"):
            self.assertTrue(director.backstage_intrusions(phrase), phrase)

    def test_other_original_contexts_still_work(self):
        for context in director._NARRATIVE_MOTIF_CONTEXTS:
            self.assertEqual(director.backstage_intrusions(context), [])


if __name__ == "__main__":
    unittest.main()
