"""Candidate R36.1 real transport and native readback; no auto activation.

Uses GitHub REST API version 2026-03-10. A caller must supply a scoped token
through its own authorized execution environment, never through chat text.
Production dispatch is deliberately fail-closed while archive visibility is public.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import PurePosixPath

from .turn_execution_candidate import need, valid_sha, HEX40, sha, remote_readback, cache_key, seal
from .r33_runtime import digest, persist
from .git_cycle import check_id

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class GitHubREST:
    """Fixed HTTPS origin, bounded responses, no automatic retries or redirects."""
    def __init__(self, repository, token=None, *, timeout=20, send=None):
        need(isinstance(repository,str) and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repository), "INVALID_REPOSITORY")
        self.repository = repository
        self.token = token
        self.timeout = timeout
        self.send = send or self._send
        self.injected_transport = send is not None

    def _send(self, method, path, data=None):
        headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2026-03-10",
                 "User-Agent":"WORLDROOT-R36.1-candidate"}
        if self.token:
            headers["Authorization"]="Bearer "+self.token
        body=None if data is None else json.dumps(data).encode()
        if body is not None:headers["Content-Type"]="application/json"
        req=urllib.request.Request("https://api.github.com/repos/"+self.repository+path,
                                   data=body,headers=headers,method=method)
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=self.timeout) as response:
                raw=response.read(8_000_001)
                need(len(raw)<=8_000_000,"RESPONSE_TOO_LARGE")
                return response.status,json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            # Never include request headers, body, server message or corpus.
            raise RuntimeError("GITHUB_HTTP_"+str(e.code)) from None

    def get(self,path):
        code,data=self.send("GET",path,None)
        need(code==200 and isinstance(data,dict),"GITHUB_READ_FAILED")
        return data

    def metadata(self):
        return self.get("")

    def require_private(self):
        meta=self.metadata()
        need(meta.get("private") is True and meta.get("visibility")=="private",
             "ARCHIVE_VISIBILITY_HOLD")
        return meta

    def branch_commit(self,branch):
        need(isinstance(branch,str) and bool(branch),"BRANCH_REQUIRED")
        data=self.get("/branches/"+urllib.parse.quote(branch,safe=""))
        commit=data.get("commit",{}).get("sha")
        need(valid_sha(commit,HEX40),"INVALID_REMOTE_COMMIT")
        return commit

    def read_bytes(self,commit,path):
        need(valid_sha(commit,HEX40),"IMMUTABLE_COMMIT_REQUIRED")
        p=PurePosixPath(path)
        need(not p.is_absolute() and ".." not in p.parts and str(p)==path,"UNSAFE_REMOTE_PATH")
        data=self.get("/contents/"+urllib.parse.quote(path,safe="/")+"?ref="+commit)
        need(data.get("type")=="file" and data.get("encoding")=="base64",
             "REMOTE_FILE_UNAVAILABLE")
        raw=base64.b64decode("".join(data["content"].split()),validate=True)
        need(len(raw)==data.get("size"),"REMOTE_SIZE_MISMATCH")
        return raw

    def dispatch(self,workflow,ref,inputs,*,expected_commit,actor):
        """Only private repositories; caller journals claim before invoking.
        A 204 or ambiguous timeout must be reconciled, never blindly retried.
        """
        self.require_private()
        need(self.token or self.injected_transport,"DISPATCH_CREDENTIAL_REQUIRED")
        need(re.fullmatch(r"[A-Za-z0-9_.-]+\.ya?ml",workflow) is not None,"WORKFLOW_FILE_REQUIRED")
        need(self.branch_commit(ref)==expected_commit,"STALE_DISPATCH_REF")
        code,data=self.send("POST","/actions/workflows/"+workflow+"/dispatches",
                            {"ref":ref,"inputs":inputs,"return_run_details":True})
        run_id=data.get("workflow_run_id") if isinstance(data,dict) else None
        need(code in (200,201) and type(run_id) is int and run_id>0,
             "DISPATCH_RESULT_UNKNOWN_RECONCILE")
        # Persist returned ID before checking run details; run metadata can lag.
        # Caller must invoke verify_run with exact binding before trusting a receipt.
        return str(run_id)

    def dispatch_public_candidate_audit(self,expected_commit):
        """One narrowly allowlisted public code-only workflow; never production.
        Requires unchanged reviewed workflow bytes on both refs, public visibility,
        exact candidate commit, and an authorized token. No arbitrary inputs.
        """
        meta=self.metadata()
        need(meta.get("private") is False and meta.get("visibility")=="public",
             "PUBLIC_SYNTHETIC_AUDIT_ONLY")
        need(self.repository=="LucasRodrigues013/cronicas","AUDIT_REPOSITORY_MISMATCH")
        need(self.token or self.injected_transport,"DISPATCH_CREDENTIAL_REQUIRED")
        branch="worldroot/r36-1-turn-candidate"
        workflow="worldroot-orchestrator.yml"
        path=".github/workflows/"+workflow
        need(self.branch_commit(branch)==expected_commit,"STALE_DISPATCH_REF")
        main=self.branch_commit("main")
        approved="e0d53c22c61f8942d3a70249def71b94e2f10644"
        for commit in (main,expected_commit):
            raw=self.read_bytes(commit,path)
            blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest()
            need(blob==approved,"UNREVIEWED_AUDIT_WORKFLOW")
        code,data=self.send("POST","/actions/workflows/"+workflow+"/dispatches",
                            {"ref":branch,"return_run_details":True})
        run_id=data.get("workflow_run_id") if isinstance(data,dict) else None
        need(code in (200,201) and type(run_id) is int and run_id>0,
             "DISPATCH_RESULT_UNKNOWN_RECONCILE")
        return str(run_id)

    def verify_run(self,run_id,workflow,branch,commit,actor,*,event,success=False):
        need(str(run_id).isdecimal(),"RUN_ID_REQUIRED")
        run=self.get("/actions/runs/"+str(run_id))
        need(run.get("id")==int(run_id) and run.get("head_sha")==commit and
             run.get("head_branch")==branch and run.get("path","").split("@")[0]==".github/workflows/"+workflow and
             run.get("actor",{}).get("login")==actor and run.get("event")==event,
             "RUN_BINDING_MISMATCH")
        if success:
            need(run.get("status")=="completed" and run.get("conclusion")=="success",
                 "RUN_NOT_SUCCESSFUL")
        return run

def reader_readback(api,commit,episode,*,expected_story_sha,expected_head=None):
    """Independent exact-byte parity, not a replacement for native release gate."""
    check_id(episode)
    prefix="episodes/"+episode+"/draft/"
    manifest_path=prefix+"manifesto_imutavel.json"
    receipt_path="delivery/reader_receipts/"+episode+".json"
    inbox_path="inbox/"+episode+".json"
    manifest_raw=api.read_bytes(commit,manifest_path)
    receipt_raw=api.read_bytes(commit,receipt_path)
    inbox_raw=api.read_bytes(commit,inbox_path)
    manifest=json.loads(manifest_raw)
    receipt=json.loads(receipt_raw)
    inbox=json.loads(inbox_raw)
    story_path=prefix+"narrativa_integral.md"
    need(manifest.get("schema")=="worldroot-episode-package-v1" and manifest.get("delivery_id")==episode,
         "MANIFEST_ID_MISMATCH")
    need(receipt.get("schema")=="worldroot-reader-release-receipt-v1" and receipt.get("episode_id")==episode
         and receipt.get("status")=="ARCHIVED_DRAFT_VERIFIED_FOR_READER" and receipt.get("source_path")==story_path,
         "READER_RECEIPT_MISMATCH")
    need(inbox.get("delivery_id")==episode and isinstance(inbox.get("full_text"),str) and
         isinstance(inbox.get("prose"),str) and bool(inbox["prose"].strip()) and
         inbox["full_text"].startswith(inbox["prose"]),"INBOX_SOURCE_MISMATCH")
    need(expected_story_sha==manifest.get("original_readback_sha256")==receipt.get("story_sha256")==
         sha(inbox["full_text"].encode()),"STORY_HASH_MISMATCH")
    files=manifest.get("artifacts",{})
    need(isinstance(files,dict) and "narrativa_integral.md" in files,"MANIFEST_ARTIFACTS_REQUIRED")
    expected={manifest_path:sha(manifest_raw),receipt_path:sha(receipt_raw),inbox_path:sha(inbox_raw)}
    for name,entry in files.items():
        need(PurePosixPath(name).name==name and isinstance(entry,dict),"UNSAFE_MANIFEST_ARTIFACT")
        path=prefix+name
        raw=api.read_bytes(commit,path)
        need(len(raw)==entry.get("bytes") and sha(raw)==entry.get("sha256"),"MANIFEST_BYTES_MISMATCH")
        expected[path]=entry["sha256"]
    need(expected[story_path]==expected_story_sha,"STORY_ARTIFACT_MISMATCH")
    records=inbox.get("longform_segments")
    if inbox.get("metadata",{}).get("worldroot_revision")==35:
        need(isinstance(records,list) and 2<=len(records)<=6,"R35_SEGMENTS_REQUIRED")
        parts=[]
        for i,record in enumerate(records,1):
            path=f"production/{episode}/segments/{i:02d}.md"
            need(record.get("part")==i and record.get("path")==path,"SEGMENT_ORDER_MISMATCH")
            raw=api.read_bytes(commit,path)
            need(len(raw)<=350000 and sha(raw)==record.get("sha256"),"SEGMENT_HASH_MISMATCH")
            parts.append(raw);expected[path]=record["sha256"]
        need(b"".join(parts)==inbox["prose"].encode(),"SEGMENT_PARITY_MISMATCH")
    if expected_head is not None:
        raw=api.read_bytes(commit,"canon/HEAD.json")
        need(json.loads(raw)==expected_head,"STALE_REMOTE_HEAD")
        expected["canon/HEAD.json"]=sha(raw)
    return {"status":"REMOTE_BYTES_VERIFIED_NATIVE_GATE_STILL_REQUIRED","episode":episode,
            "story_sha256":expected_story_sha,"commit":commit,"artifacts":expected,
            "semantic_certification":False}

def regression_receipt(api,*,run_id,workflow,branch,actor,inputs,job_name,step_name):
    """Record successful run metadata; declared input pins are not attested by it.
    This evidence cannot authorize skipping regression or native episode gates.
    """
    key=cache_key(**inputs)
    run=api.verify_run(run_id,workflow,branch,inputs["engine"],actor,event="push",success=True)
    data=api.get("/actions/runs/"+str(run_id)+"/jobs?filter=latest&per_page=100")
    jobs=[j for j in data.get("jobs",[]) if j.get("name")==job_name]
    need(len(jobs)==1 and jobs[0].get("conclusion")=="success","REGRESSION_JOB_NOT_SUCCESSFUL")
    steps=[s for s in jobs[0].get("steps",[]) if s.get("name")==step_name]
    need(len(steps)==1 and steps[0].get("conclusion")=="success","REGRESSION_STEP_NOT_SUCCESSFUL")
    return {"schema":"worldroot-regression-evidence-v1","cache_key":key,"inputs":inputs,
            "run_id":int(run_id),"run_attempt":run.get("run_attempt"),"job_id":jobs[0]["id"],
            "workflow":workflow,"branch":branch,"actor":actor,"job_name":job_name,"step_name":step_name,
            "skip_native_episode_gates":False,"cache_reuse_authorized":False}

def check_cached_regression(api,receipt,inputs):
    need(receipt.get("inputs")==inputs and receipt.get("cache_key")==cache_key(**inputs),"CACHE_STALE")
    actual=regression_receipt(api,run_id=receipt["run_id"],workflow=receipt["workflow"],
        branch=receipt["branch"],actor=receipt["actor"],inputs=inputs,
        job_name=receipt["job_name"],step_name=receipt["step_name"])
    need(actual==receipt,"CACHE_RECEIPT_CHANGED")
    return actual

def verify_attested_regression(api,*,run_id,workflow,branch,actor,inputs,job_name,step_name,read_job_log):
    """Revalidate actual successful CI job and its emitted exact-input attestation.

    read_job_log MUST be a trusted authenticated adapter to that exact job's log.
    The caller must pin the reviewed workflow and trust the hosted CI boundary.
    Synthetic evidence never authorizes reuse for a production corpus.
    """
    need(callable(read_job_log),"TRUSTED_JOB_LOG_READER_REQUIRED")
    receipt=regression_receipt(api,run_id=run_id,workflow=workflow,branch=branch,
        actor=actor,inputs=inputs,job_name=job_name,step_name=step_name)
    raw=read_job_log(receipt["job_id"])
    need(isinstance(raw,str) and len(raw.encode())<=32_000_000,"INVALID_JOB_LOG")
    prefix="R36_1_REGRESSION_ATTESTATION="
    # GitHub log lines have timestamps; require exact JSON following marker.
    rows=[]
    for line in raw.splitlines():
        marker=line.find(prefix+"{")
        if marker>=0:
            try:rows.append(json.loads(line[marker+len(prefix):]))
            except (ValueError,TypeError):raise ValueError("INVALID_REGRESSION_ATTESTATION") from None
    need(len(rows)==1,"UNIQUE_REGRESSION_ATTESTATION_REQUIRED")
    att=rows[0]
    need(att.get("schema")=="worldroot-synthetic-regression-attestation-v1" and
         att.get("run_id")==int(run_id) and att.get("run_attempt")==receipt["run_attempt"] and
         att.get("inputs")==inputs and att.get("cache_key")==receipt["cache_key"] and
         att.get("synthetic_only") is True and att.get("production_cache_authorized") is False,
         "REGRESSION_ATTESTATION_MISMATCH")
    return {**receipt,"attestation_sha256":seal(att),"synthetic_cache_validated":True,
            "production_cache_authorized":False,"cache_reuse_authorized":False}

def publish_synthetic_receipts(api,*,base,run_id,attempt,bundles):
    """Real GitHub Git Data transaction; isolated code-fixture receipts ONLY.

    No narrative bytes, no user choice, no production branch, no force update.
    The complete three-case evidence is committed atomically to a unique audit ref.
    """
    need(api.repository=="LucasRodrigues013/cronicas" and valid_sha(base,HEX40)
         and type(run_id) is int and run_id>0 and type(attempt) is int and attempt>0,
         "SYNTHETIC_PUBLICATION_SCOPE")
    meta=api.metadata()
    need(meta.get("private") is False and meta.get("visibility")=="public",
         "PUBLIC_SYNTHETIC_AUDIT_ONLY")
    need(api.branch_commit("worldroot/r36-1-turn-candidate")==base,"STALE_CANDIDATE_BASE")
    need(isinstance(bundles,list) and len(bundles)==3,"THREE_SYNTHETIC_CASES_REQUIRED")
    ref=f"refs/heads/audit/r36-1-synthetic-{run_id}-{attempt}"
    expected={}
    raw_files={}
    for index,item in enumerate(bundles,1):
        need(set(item)=={"case","preparation_sha256","story_sha256","local_commit","artifacts"}
             and item["case"]==index and valid_sha(item["preparation_sha256"]) and
             valid_sha(item["story_sha256"]) and valid_sha(item["local_commit"],HEX40)
             and isinstance(item["artifacts"],dict) and len(item["artifacts"])==5
             and all(isinstance(k,str) and valid_sha(v) for k,v in item["artifacts"].items()),
             "INVALID_SYNTHETIC_EVIDENCE")
        # Never persist paths or manuscript text received from a caller.
        obj={"schema":"worldroot-r36-1-synthetic-receipt-v1","case":index,
             "preparation_sha256":item["preparation_sha256"],"story_sha256":item["story_sha256"],
             "local_commit":item["local_commit"],"artifact_hashes":sorted(item["artifacts"].values()),
             "run_id":run_id,"run_attempt":attempt,"engine":base,
             "production":False,"semantic_certification":False}
        path=f"audit/r36-1-synthetic/case-{index}.json"
        raw=__import__("json").dumps(obj,sort_keys=True,separators=(",",":")).encode()+b"\n"
        raw_files[path]=raw
        expected[path]=sha(raw)
    def write(method,path,data,want):
        code,obj=api.send(method,path,data)
        need(code==want and isinstance(obj,dict),"GIT_DATA_WRITE_UNCONFIRMED")
        return obj
    parent=api.get("/git/commits/"+base)
    tree=parent.get("tree",{}).get("sha")
    need(valid_sha(tree,HEX40),"GIT_PARENT_TREE_REQUIRED")
    entries=[]
    for path,raw in sorted(raw_files.items()):
        obj=write("POST","/git/blobs",{"encoding":"base64","content":base64.b64encode(raw).decode()},201)
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest()
        need(obj.get("sha")==blob,"GIT_BLOB_MISMATCH")
        entries.append({"path":path,"mode":"100644","type":"blob","sha":blob})
    tree_obj=write("POST","/git/trees",{"base_tree":tree,"tree":entries},201)
    need(valid_sha(tree_obj.get("sha"),HEX40),"GIT_TREE_MISMATCH")
    commit_obj=write("POST","/git/commits",{"message":"Synthetic R36.1 receipt evidence only",
                         "tree":tree_obj["sha"],"parents":[base]},201)
    commit=commit_obj.get("sha")
    need(valid_sha(commit,HEX40),"GIT_COMMIT_MISMATCH")
    # Unique ref creation is the atomic publication boundary; no retry on ambiguity.
    created=write("POST","/git/refs",{"ref":ref,"sha":commit},201)
    need(created.get("ref")==ref and created.get("object",{}).get("sha")==commit,
         "GIT_REF_MISMATCH")
    need(api.branch_commit(ref.removeprefix("refs/heads/"))==commit,"REMOTE_REF_MISMATCH")
    verified=remote_readback(commit,expected,api.read_bytes)
    return {**verified,"ref":ref,"base":base,"cases":3,"production":False}
