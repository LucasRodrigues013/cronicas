"""Synthetic integration tests: real native primitives and local Git remote."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from worldroot import turn_github_candidate as gh
from worldroot import turn_native_candidate as bridge
from worldroot import turn_execution_candidate as journal
from worldroot.git_cycle import canonical, load, verify_episode, verify_db, close
from worldroot.r33_runtime import persist
from worldroot.r35_longform import validate_delivery
import test_git_cycle
import test_r35_longform

PIN="1"*40
H="a"*64
E="SYNTHETIC-READER"
class MemoryAPI:
    def __init__(self,files=None,private=True):
        self.files=files or {};self.private=private;self.calls=[]
    def __call__(self,method,path,data):
        self.calls.append((method,path))
        if path=="":return 200,{"private":self.private,"visibility":"private" if self.private else "public"}
        if path.startswith("/branches/"):return 200,{"commit":{"sha":PIN}}
        if path.startswith("/contents/"):
            name=path.removeprefix("/contents/").split("?")[0]
            raw=self.files[name]
            return 200,{"type":"file","encoding":"base64","size":len(raw),"content":base64.b64encode(raw).decode()}
        if path.endswith("/dispatches"):return 200,{"workflow_run_id":123}
        if "/jobs?" in path:return 200,{"jobs":[{"name":"test","id":7,"conclusion":"success","steps":[{"name":"suite","conclusion":"success"}]}]}
        return 200,{"id":123,"head_sha":PIN,"head_branch":"test","path":".github/workflows/test.yml","actor":{"login":"owner"},"event":"push","status":"completed","conclusion":"success","run_attempt":1}

def reader_fixture():
    story=b"synthetic prose\n";prose=story.decode()
    prefix="episodes/"+E+"/draft/"
    source=prefix+"narrativa_integral.md"
    receipt={"schema":"worldroot-reader-release-receipt-v1","episode_id":E,"status":"ARCHIVED_DRAFT_VERIFIED_FOR_READER","source_path":source,"story_sha256":gh.sha(story)}
    manifest={"schema":"worldroot-episode-package-v1","delivery_id":E,"original_readback_sha256":gh.sha(story),"artifacts":{"narrativa_integral.md":{"sha256":gh.sha(story),"bytes":len(story)}}}
    records=[];files={}
    for i,raw in enumerate([story[:9],story[9:]],1):
        path=f"production/{E}/segments/{i:02d}.md";files[path]=raw
        records.append({"part":i,"path":path,"sha256":gh.sha(raw)})
    inbox={"delivery_id":E,"prose":prose,"full_text":prose,"metadata":{"worldroot_revision":35},"longform_segments":records}
    files.update({source:story,prefix+"manifesto_imutavel.json":canonical(manifest),"delivery/reader_receipts/"+E+".json":canonical(receipt),"inbox/"+E+".json":canonical(inbox)})
    return files,gh.sha(story)

class NativeTransportTests(unittest.TestCase):
    def test_privacy_blocks_dispatch_before_post(self):
        fake=MemoryAPI(private=False);api=gh.GitHubREST("owner/repo",send=fake)
        with self.assertRaisesRegex(ValueError,"ARCHIVE_VISIBILITY_HOLD"):
            api.dispatch("test.yml","test",{},expected_commit=PIN,actor="owner")
        self.assertFalse(any(m=="POST" for m,p in fake.calls))
    def test_dispatch_id_and_commit_bound_run(self):
        fake=MemoryAPI();api=gh.GitHubREST("owner/repo",send=fake)
        self.assertEqual(api.dispatch("test.yml","test",{},expected_commit=PIN,actor="owner"),"123")
        self.assertEqual(api.verify_run(123,"test.yml","test",PIN,"owner",event="push",success=True)["id"],123)
        with self.assertRaisesRegex(ValueError,"RUN_BINDING_MISMATCH"):
            api.verify_run(123,"test.yml","test",PIN,"wrong",event="push")
    def test_reader_all_bytes_and_tampered_segment(self):
        files,story_sha=reader_fixture();api=gh.GitHubREST("owner/repo",send=MemoryAPI(files))
        report=gh.reader_readback(api,PIN,E,expected_story_sha=story_sha)
        self.assertEqual(len(report["artifacts"]),6)
        files[f"production/{E}/segments/01.md"]=b"wrong"
        with self.assertRaisesRegex(ValueError,"SEGMENT_HASH_MISMATCH"):
            gh.reader_readback(api,PIN,E,expected_story_sha=story_sha)
    def test_cache_rechecks_actual_job_metadata_and_stays_advisory(self):
        api=gh.GitHubREST("owner/repo",send=MemoryAPI())
        args=dict(engine=PIN,policy=H,dependencies=H,corpus=H,suite=H,runner="linux",interpreter="3.12")
        r=gh.regression_receipt(api,run_id=123,workflow="test.yml",branch="test",actor="owner",inputs=args,job_name="test",step_name="suite")
        self.assertFalse(r["cache_reuse_authorized"])
        self.assertEqual(gh.check_cached_regression(api,r,args),r)
        with self.assertRaisesRegex(ValueError,"CACHE_STALE"):
            gh.check_cached_regression(api,r,{**args,"corpus":"b"*64})
    def test_three_native_component_rehearsals_real_git_readback(self):
        start=perf_counter()
        for index in range(3):
            # Real native bootstrap/close/DB replay, using existing offline fixture only.
            legacy=test_git_cycle.GitCycleTest();legacy.setUp()
            try:
                legacy.boot();result=close(legacy.root)
                self.assertEqual(result["result"],"FECHADO_GITHUB")
                head=load(legacy.root/"canon/HEAD.json")
                self.assertEqual(head["sequence"],1)
                verify_db(legacy.root,head);verify_episode(legacy.root,test_git_cycle.ID)
            finally:legacy.doCleanups()
            with tempfile.TemporaryDirectory() as d:
                base=Path(d);root=base/"work";root.mkdir();remote=base/"remote.git";remote.mkdir()
                bridge.git(remote,"init","--bare","--quiet")
                bridge.git(root,"init","--quiet")
                (root/"fixture-marker").write_text("synthetic only")
                bridge.git(root,"add","fixture-marker")
                bridge.git(root,"-c","user.name=fixture","-c","user.email=fixture@example.invalid","commit","-m","fixture")
                commit=bridge.git(root,"rev-parse","HEAD").decode().strip()
                branch="synthetic-r36-1/cycle-"+str(index)
                bridge.git(root,"push",str(remote),"HEAD:refs/heads/"+branch)
                # Native R35 fixture, real longform segments and exact persisted inbox.
                fixture=test_r35_longform.R35Tests()
                req,payload=fixture.fixture(root)
                eid=payload["delivery_id"]
                records=payload["longform_segments"]
                chunks=[(root/x["path"]).read_text() for x in records]
                raw=bridge.stage_raw(root,eid,chunks,payload)
                self.assertTrue(raw["native_segments"]["verified"])
                self.assertTrue(validate_delivery(root,req,payload,{"option":4})["segments"]["verified"])
                # Native immutable preparation writer (not full R33 recovery).
                prep="preparations/"+eid+".json"
                persist(root/prep,{"fixture_only":True,"source_sha256":raw["story_sha256"]})
                pub=bridge.publish_rehearsal(root,remote,branch,commit,list(raw["artifacts"])+[prep])
                self.assertFalse(pub["production"])
                self.assertEqual(len(pub["artifacts"]),5)
                self.assertEqual(bridge.stage_raw(root,eid,chunks,payload),raw)
                with self.assertRaisesRegex(ValueError,"RAW_SOURCE_PARITY"):
                    bridge.stage_raw(root,eid,[chunks[0]+"altered",chunks[1]],payload)
                with self.assertRaisesRegex(ValueError,"STALE_LOCAL_BASE"):
                    bridge.publish_rehearsal(root,remote,branch,commit,list(raw["artifacts"]))
        print("NATIVE_COMPONENT_REHEARSALS=3 LOCAL_GIT_REMOTE_READBACKS=3 elapsed_seconds=%.6f"%(perf_counter()-start))

if __name__=="__main__":unittest.main()
