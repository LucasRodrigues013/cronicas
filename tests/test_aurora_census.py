import unittest
from worldroot import aurora_census as c
from worldroot import aurora_manifestation as a, aurora_welcome as b

class CensusAurora(unittest.TestCase):
    def setUp(self):
        self.origin={"kind":"genesis_manifestation","cohort":"aurora-g2","status":"APPLIED","resident_delta":0,"membership_delta":0,"changes":[],"person_origins":10000,"minute":596*1440,"source":{"sha256":"a"*64,"line":1,"anchor":"10.000 novas vidas"}}
        self.birth={"target":{"episode_id":a.EPISODE,"sequence":67},"events":[self.origin]}
        quantities={"accommodated":10000,"existing":2000,"temporary":8000,"sets":200,"per_set":40,"sectors":10,"per_sector":1000,"unlocated":0,"without_accommodation":0}
        self.shelter={**self.origin,"kind":"aurora_shelter","person_origins":0,"individual_assignments":None,"quantities":quantities}
        self.welcome={"target":{"episode_id":b.EPISODE,"sequence":68},"events":[self.shelter]}
    def test_legacy_unchanged(self):
        self.assertIsNone(c.observations([], "tres-arcos"))
        self.assertIsNone(c.observations([self.birth], "halvern"))
    def test_origin_not_population(self):
        out=c.observations([self.birth,self.welcome],"tres-arcos")
        self.assertEqual(out["observations"]["origins"]["values"]["person_origins"],10000)
        self.assertEqual(out["observations"]["shelter"]["values"]["accommodated"],10000)
        self.assertEqual(out["counted_as_population_delta"],0)
        self.assertIsNone(out["individual_permanent_residence"])
        self.assertIsNone(out["individual_military_membership"])
    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,"duplicated"):
            c.observations([self.birth,self.birth],"tres-arcos")
    def test_wrong_episode(self):
        self.birth["target"]["episode_id"]="rejected-r1"
        with self.assertRaisesRegex(ValueError,"Invalid"):
            c.observations([self.birth],"tres-arcos")
    def test_welcome_without_origin(self):
        with self.assertRaisesRegex(ValueError,"cannot create persons"):
            c.observations([self.welcome],"tres-arcos")
    def test_membership_injection(self):
        self.shelter["membership_delta"]=10000
        with self.assertRaisesRegex(ValueError,"Invalid"):
            c.observations([self.birth,self.welcome],"tres-arcos")
