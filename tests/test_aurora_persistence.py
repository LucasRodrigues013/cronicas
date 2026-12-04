"""Real archive integration test for the prospective registry, not manifestation."""
import hashlib, json, os, sqlite3, tempfile, unittest
from pathlib import Path
from worldroot import aurora_persistence as p

@unittest.skipUnless(os.environ.get("AURORA_ARCHIVE_ROOT"),"Requires explicitly pinned disposable archive")
class TestAuroraProspectivePersistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=Path(os.environ["AURORA_ARCHIVE_ROOT"]).resolve()
        cls.records,cls.receipt=p.expected(cls.root)
        cls.temp=tempfile.TemporaryDirectory()
        cls.output=Path(cls.temp.name)/"prospective.sqlite"
        p.persist(cls.root,cls.output)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_10k_individual_records_and_11_concepts(self):
        self.assertEqual(len(self.records),10000)
        self.assertEqual(self.receipt["named_concepts"],11)
        self.assertEqual(self.receipt["native_field_count"],40)
        self.assertEqual(len({x[0] for x in self.records}),10000)
        self.assertEqual(len({x[1] for x in self.records}),10000)
        for row in self.records:
            data=json.loads(row[-1])
            self.assertEqual(data["status"],"PROSPECTIVE_ONLY")
            self.assertIsNone(data["profile"]["canonical_id"])
            self.assertIsNone(data["profile"]["actual_membership"])
            self.assertIsNone(data["profile"]["residence"])
            self.assertEqual(data["profile"]["achievements"],[])
        self.assertEqual(p.verify_database(self.output,self.records,self.receipt),self.receipt)

    def test_current_native_names_and_read_only(self):
        self.assertGreater(self.receipt["native_records_checked"],0)
        self.assertEqual(self.receipt["native_collisions"],0)
        self.assertEqual(self.receipt["canon_writes"],0)
        self.assertEqual(self.receipt["manifested"],0)
        self.assertEqual(p.file_sha(self.root/"canon/codex.sqlite"),self.receipt["native_codex_sha256"])

    def test_idempotent_rebuild(self):
        before=p.file_sha(self.output)
        self.assertEqual(p.persist(self.root,self.output),self.receipt)
        self.assertEqual(p.file_sha(self.output),before)
        rebuilt=Path(self.temp.name)/"rebuild.sqlite"
        p.persist(self.root,rebuilt)
        self.assertEqual(p.verify_database(rebuilt,self.records,self.receipt),self.receipt)

    def test_rollback_and_no_partial_publication(self):
        failed=Path(self.temp.name)/"fail.sqlite"
        with self.assertRaisesRegex(RuntimeError,"Injected"):
            p.persist(self.root,failed,fail_after=9999)
        self.assertFalse(failed.exists())

    def test_tamper_rejected(self):
        damaged=Path(self.temp.name)/"damaged.sqlite"
        import shutil
        shutil.copyfile(self.output,damaged)
        with sqlite3.connect(damaged) as db:
            db.execute("UPDATE prospective SET body='{}' WHERE ordinal=10000")
        with self.assertRaisesRegex(ValueError,"digest mismatch"):
            p.verify_database(damaged,self.records,self.receipt)

    def test_cannot_write_archive(self):
        with self.assertRaisesRegex(ValueError,"outside canonical"):
            p.persist(self.root,self.root/"canon/forbidden.sqlite")

    def test_collision_current_native_alias(self):
        first=self.records[0][1]
        with self.assertRaisesRegex(ValueError,"collision"):
            p.source_records(self.root,{first:{"existing-native-id"}})
