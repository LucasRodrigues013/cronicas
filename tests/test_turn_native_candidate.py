"""Synthetic integration tests: real native primitives and local Git remote."""
import base64
import json
import tempfile
import shutil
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
import test_history_index
import test_turn_execution_candidate
from worldroot.r33_runtime import prepare_from_request, digest as native_digest
from worldroot.memory_continuity import DOMAINS
from worldroot.editorial_guard import POLICY_PATH
from worldroot.r35_refinement import AXES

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

def actual_preparation(legacy,head):
    history=test_history_index.DriveLiteralHistoryTests()
    history.setUp()
    try:shutil.copytree(history.root/"history",legacy.root/"history")
    finally:history.doCleanups()
    req=test_turn_execution_candidate.fixture()
    choice=load(legacy.choice)
    req["head"]=head;req["choice_sha256"]=native_digest(choice)
    req["scene_plan"][0]["purpose"]="Synthetic fixture verifies native evidence and contextual planning."
    req["domain_review"]={d:{"applicable":any(r["domain"]==d for r in req["requirements"]),
                             "reason":"Synthetic coverage; no production data or new author choice."} for d in DOMAINS}
    policy=POLICY_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
    for rid,ref in req["reviewed"].items():
        if ref.get("source")=="AUTHOR_POLICY":
            ref.update(status="REVIEWED_SUPPORTED",claim="Synthetic planning retains the actual active author policy.",
                       anchor_sha=gh.sha("".join(policy[ref["line_start"]-1:ref["line_end"]]).encode()))
    name=test_history_index.NAMES[0]
    lines=(legacy.root/"history/sources"/name).read_text(encoding="utf-8").splitlines(keepends=True)
    anchors=[i for i,line in enumerate(lines,1) if line.startswith("DIA ")]
    for rid,n in zip(("hist","hist2"),anchors[:2]):
        req["reviewed"][rid]={"source":name,"line_start":n,"line_end":n,"status":"REVIEWED_SUPPORTED",
                              "claim":"Synthetic source shows conversation and independent decisions.",
                              "anchor_sha":gh.sha(lines[n-1].encode())}
    card=req["r34_intent"]["characters"][0]
    card["fields"]["appearance"]={"status":"unknown","reason":"Synthetic source does not establish the character appearance."}
    req["r35_plan"]["refinement"]={"schema":"worldroot-r35-refinement-v1",
        "axes":{k:{"aim":"Synthetic contextual review retains the distinct objective "+k,
                    "reference_id":"hist","scenes":[1]} for k in AXES},
        "identity_recovery":[{"character":card["name"],"source_review":"The fixture contains only synthetic evidence.",
                              "voice_direction":"Keep synthetic dialogue and identity consistent.",
                              "trait_gaps":"Do not infer any missing physical feature."}]}
    path=legacy.root/"requests"/(req["delivery_id"]+".json")
    persist(path,req)
    before=(legacy.root/"canon/HEAD.json").read_bytes()
    result=prepare_from_request(legacy.root,req)
    assert result["result"]=="CREATED"
    packet=load(legacy.root/"preparations"/path.name)
    assert packet["memory"]["coverage"]==1.0 and packet["r35_plan_structure"]["floor"]==9500
    assert prepare_from_request(legacy.root,req)["result"]=="IDEMPOTENT"
    assert (legacy.root/"canon/HEAD.json").read_bytes()==before
    return result["preparation_sha256"]

class NativeTransportTests(unittest.TestCase):
    def test_public_audit_dispatch_only_exact_allowlisted_code(self):
        workflow=(Path(__file__).resolve().parents[1]/".github/workflows/worldroot-orchestrator.yml").read_bytes()
        fake=MemoryAPI({".github/workflows/worldroot-orchestrator.yml":workflow},private=False)
        api=gh.GitHubREST("LucasRodrigues013/cronicas",send=fake)
        self.assertEqual(api.dispatch_public_candidate_audit(PIN),"123")
        self.assertEqual([p for m,p in fake.calls if m=="POST"],
                         ["/actions/workflows/worldroot-orchestrator.yml/dispatches"])
        fake.calls.clear()
        fake.files[".github/workflows/worldroot-orchestrator.yml"]=b"changed"
        with self.assertRaisesRegex(ValueError,"UNREVIEWED_AUDIT_WORKFLOW"):
            api.dispatch_public_candidate_audit(PIN)
        self.assertFalse(any(m=="POST" for m,p in fake.calls))
        with self.assertRaisesRegex(ValueError,"AUDIT_REPOSITORY_MISMATCH"):
            gh.GitHubREST("other/repo",send=fake).dispatch_public_candidate_audit(PIN)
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
    def test_attestation_cache_matches_exact_run_attempt_and_inputs(self):
        api=gh.GitHubREST("owner/repo",send=MemoryAPI())
        args=dict(engine=PIN,policy=H,dependencies=H,corpus=H,suite=H,runner="linux",interpreter="3.12")
        att=dict(schema="worldroot-synthetic-regression-attestation-v1",run_id=123,run_attempt=1,
                 inputs=args,cache_key=journal.cache_key(**args),synthetic_only=True,
                 production_cache_authorized=False)
        options=dict(run_id=123,workflow="test.yml",branch="test",actor="owner",inputs=args,
                     job_name="test",step_name="suite")
        marker=lambda obj:"timestamp R36_1_REGRESSION_ATTESTATION="+json.dumps(obj)
        r=gh.verify_attested_regression(api,**options,read_job_log=lambda jid:marker(att))
        self.assertTrue(r["synthetic_cache_validated"])
        self.assertFalse(r["production_cache_authorized"])
        with self.assertRaisesRegex(ValueError,"REGRESSION_ATTESTATION_MISMATCH"):
            gh.verify_attested_regression(api,**options,read_job_log=lambda jid:marker({**att,"run_attempt":2}))
        with self.assertRaisesRegex(ValueError,"UNIQUE_REGRESSION_ATTESTATION_REQUIRED"):
            gh.verify_attested_regression(api,**options,read_job_log=lambda jid:marker(att)+"\n"+marker(att))
    def test_synthetic_remote_publication_rejects_unscoped_evidence(self):
        fake=MemoryAPI(private=False);api=gh.GitHubREST("owner/repo",send=fake)
        with self.assertRaisesRegex(ValueError,"SYNTHETIC_PUBLICATION_SCOPE"):
            gh.publish_synthetic_receipts(api,base=PIN,run_id=1,attempt=1,bundles=[])
        self.assertFalse(any(m=="POST" for m,p in fake.calls))
    def test_three_native_component_rehearsals_real_git_readback(self):
        start=perf_counter()
        self.bundles=[]
        for index in range(3):
            # Real native bootstrap/close/DB replay, using existing offline fixture only.
            legacy=test_git_cycle.GitCycleTest();legacy.setUp()
            try:
                legacy.boot();result=close(legacy.root)
                self.assertEqual(result["result"],"FECHADO_GITHUB")
                head=load(legacy.root/"canon/HEAD.json")
                self.assertEqual(head["sequence"],1)
                verify_db(legacy.root,head);verify_episode(legacy.root,test_git_cycle.ID)
                preparation_sha=actual_preparation(legacy,head)
                self.assertTrue(journal.valid_sha(preparation_sha))
                packet_path=next((legacy.root/"preparations").glob("*.json"))
                packet_bytes=packet_path.read_bytes()
                packet_name=packet_path.name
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
                # Preserve the separately exercised actual native R33 packet, not a placeholder.
                prep="preparations/"+packet_name
                bridge.immutable_bytes(root,prep,packet_bytes)
                pub=bridge.publish_rehearsal(root,remote,branch,commit,list(raw["artifacts"])+[prep])
                self.assertFalse(pub["production"])
                self.assertEqual(len(pub["artifacts"]),5)
                self.bundles.append(dict(case=index+1,preparation_sha256=preparation_sha,
                    story_sha256=raw["story_sha256"],local_commit=pub["commit"],artifacts=pub["artifacts"]))
                self.assertEqual(bridge.stage_raw(root,eid,chunks,payload),raw)
                with self.assertRaisesRegex(ValueError,"RAW_SOURCE_PARITY"):
                    bridge.stage_raw(root,eid,[chunks[0]+"altered",chunks[1]],payload)
                with self.assertRaisesRegex(ValueError,"STALE_LOCAL_BASE"):
                    bridge.publish_rehearsal(root,remote,branch,commit,list(raw["artifacts"]))
        print("NATIVE_COMPONENT_REHEARSALS=3 NATIVE_R33_PREPARATIONS=3 LOCAL_GIT_REMOTE_READBACKS=3 elapsed_seconds=%.6f"%(perf_counter()-start))

if __name__=="__main__":unittest.main()
