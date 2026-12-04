"""Real recovery candidate preparation, disposable archive only."""
import json, os, unittest, sys
from pathlib import Path
from worldroot import unified_runtime as runtime, git_cycle as g

@unittest.skipUnless(os.environ.get("AURORA_R2_ARCHIVE_ROOT"),"explicit archive required")
class RecoveryPreparationTest(unittest.TestCase):
    def test_native_preparation_rehearsal(self):
        root=Path(os.environ["AURORA_R2_ARCHIVE_ROOT"]).resolve()
        request=g.load(root/"editorial/recovery/D596-R2/native-request-candidate.json")
        episode=request["delivery_id"]
        head=root/"canon/HEAD.json"
        before=head.read_bytes()
        resume=root/"ops/RESUME.json"
        old_resume=resume.read_bytes()
        req=root/"requests"/(episode+".json")
        prep=root/"preparations"/(episode+".json")
        self.assertFalse(req.exists())
        self.assertFalse(prep.exists())
        self.assertEqual(g.load(head),request["head"])
        pin=g.load(root/runtime.POLICY)["engine_code_commit"]
        try:
            req.write_bytes(g.canonical(request))
            result=runtime.prepare(root,episode,request["head"]["episode_id"],66,pin)
            self.assertEqual(result["status"],"PREPARED_LOCAL")
            self.assertEqual(g.load(prep)["aurora_manifestation"]["planned_count"],10000)
            self.assertEqual(head.read_bytes(),before)
            print("REAL_R2_PREPARATION_REHEARSAL_OK",result["preparation_sha256"])
        finally:
            req.unlink(missing_ok=True)
            prep.unlink(missing_ok=True)
            resume.write_bytes(old_resume)
