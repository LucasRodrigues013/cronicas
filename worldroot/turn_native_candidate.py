"""R36.1 isolated native bridge. No author choice creation, no model calls.

A trusted caller provides existing source and actual author choice. All writes
remain inside a disposable archive worktree until explicitly published.
"""
from __future__ import annotations
import os
import subprocess
import tempfile
from pathlib import Path, PurePosixPath

from . import unified_runtime as native
from .r33_runtime import persist
from .git_cycle import check_id, load, verify_episode
from .longform_segments import verify_longform_segments
from .turn_execution_candidate import need, sha, valid_sha, HEX40, schema_guard

def safe_path(root, rel):
    p=PurePosixPath(rel)
    need(not p.is_absolute() and ".." not in p.parts and str(p)==rel,"UNSAFE_ARCHIVE_PATH")
    target=root.joinpath(*p.parts)
    need(not any(x.is_symlink() for x in (target,*target.parents) if x==root or root in x.parents),
         "UNSAFE_ARCHIVE_SYMLINK")
    return target

def immutable_bytes(root,rel,raw):
    need(isinstance(raw,bytes),"EXACT_BYTES_REQUIRED")
    target=safe_path(root,rel)
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".turn-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        try:os.link(tmp,target)
        except FileExistsError:
            need(target.is_file() and not target.is_symlink() and target.read_bytes()==raw,
                 "IMMUTABLE_SOURCE_CONFLICT")
        d=os.open(target.parent,os.O_RDONLY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:os.unlink(tmp)
    return sha(raw)

def stage_raw(root,episode,segments,payload):
    """Persist exact raw source BEFORE native editorial validation.
    Failure leaves existing immutable bytes recoverable; never regenerate.
    """
    root=Path(root).resolve();check_id(episode)
    need(payload.get("delivery_id")==episode and isinstance(segments,list) and 2<=len(segments)<=6,
         "SEGMENT_BINDING_REQUIRED")
    need(all(isinstance(x,str) and 0<len(x.encode())<=350000 for x in segments),"SEGMENT_SIZE_INVALID")
    prose=payload.get("prose");full=payload.get("full_text")
    need(isinstance(prose,str) and bool(prose.strip()) and "".join(segments)==prose and
         isinstance(full,str) and full.startswith(prose),"RAW_SOURCE_PARITY")
    # Save independently of editorial metadata, retaining literal manuscript on failure.
    records=[]
    for i,s in enumerate(segments,1):
        path=f"production/{episode}/segments/{i:02d}.md"
        records.append(dict(part=i,path=path,sha256=immutable_bytes(root,path,s.encode())))
    reader=f"production/{episode}/reader-source.md"
    source_sha=immutable_bytes(root,reader,full.encode())
    need(payload.get("longform_segments")==records,"SEGMENT_RECEIPTS_MISMATCH_RAW_PRESERVED")
    report=verify_longform_segments(root,episode,payload)
    need(report["verified"],"NATIVE_SEGMENTS_NOT_VERIFIED")
    inbox=f"inbox/{episode}.json"
    path=safe_path(root,inbox)
    # Inbox repair must be a separate authorized operation. Never overwrite silently.
    persist(path,payload)
    return {"status":"RAW_SAVED_PENDING_NATIVE_GATE","story_sha256":source_sha,
            "artifacts":{**{r["path"]:r["sha256"] for r in records},reader:source_sha,
                         inbox:sha(path.read_bytes())},"native_segments":report}

def native_phase(root,phase,episode,expected_id,sequence,pin,*,request=None,choice=None):
    """Delegate to the existing pinned runtime; local completion is not a remote receipt."""
    root=Path(root).resolve()
    need((root/".git").exists(),"ISOLATED_WORKTREE_REQUIRED")
    native.check_pin(root,pin)
    if phase=="PREPARE":
        head,_=native.checked_head(root,expected_id,sequence)
        need(request is not None and choice is not None,"PREPARE_INPUT_REQUIRED")
        schema_guard(request,choice,head)
        need(load(root/"requests"/(episode+".json"))==request,"PERSISTED_REQUEST_MISMATCH")
        return native.prepare(root,episode,expected_id,sequence,pin)
    if phase=="CLOSE":return native.close(root,episode,expected_id,sequence,pin)
    if phase=="ARCHIVE":return native.archive(root,episode,expected_id,sequence,pin)
    if phase=="VERIFY":
        state=native.verify(root,expected_id,sequence,pin)
        return {"status":"NATIVE_VERIFIED_LOCAL","head":state["head"],"remote_readback":False}
    raise ValueError("UNKNOWN_NATIVE_PHASE")

def git(root,*args):
    """No shell, no credentials in commands or errors. Local Git only."""
    result=subprocess.run(["git","-C",str(root),*args],check=False,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    need(result.returncode==0,"GIT_OPERATION_FAILED")
    return result.stdout

def publish_rehearsal(root,remote,branch,expected_base,paths):
    """Actual atomic Git push + fresh clone readback, strictly local synthetic remote.
    Does not implement production push. Never accepts network URLs or story-archive.
    Caller owns synthetic worktree and remote. No force push.
    """
    root=Path(root).resolve();remote=Path(remote).resolve()
    need(branch.startswith("synthetic-r36-1/") and (remote/"HEAD").is_file()
         and git(remote,"rev-parse","--is-bare-repository").strip()==b"true","SYNTHETIC_REMOTE_REQUIRED")
    need(valid_sha(expected_base,HEX40) and paths and len(set(paths))==len(paths),"PUBLICATION_INPUT_REQUIRED")
    need(git(root,"rev-parse","HEAD").decode().strip()==expected_base,"STALE_LOCAL_BASE")
    ref="refs/heads/"+branch
    remote_before=git(remote,"rev-parse",ref).decode().strip()
    need(remote_before==expected_base,"STALE_REMOTE_BASE")
    expected={}
    for path in paths:
        target=safe_path(root,path)
        need(target.is_file(),"MISSING_PUBLICATION_ARTIFACT")
        expected[path]=sha(target.read_bytes())
    # Refuse unrelated tracked changes or pre-staged content.
    need(not git(root,"diff","--cached","--name-only","-z"),"UNEXPECTED_STAGED_CONTENT")
    git(root,"add","--",*paths)
    staged=set(git(root,"diff","--cached","--name-only","-z").decode().strip("\0").split("\0"))
    need(staged==set(paths),"PUBLICATION_SCOPE_MISMATCH")
    git(root,"-c","user.name=R36 synthetic CI","-c","user.email=synthetic@example.invalid",
        "commit","-m","synthetic R36.1 rehearsal")
    commit=git(root,"rev-parse","HEAD").decode().strip()
    need(git(root,"rev-parse","HEAD^").decode().strip()==expected_base,"COMMIT_PARENT_MISMATCH")
    git(root,"push",str(remote),"HEAD:"+ref)
    with tempfile.TemporaryDirectory() as d:
        clone=Path(d)/"readback"
        subprocess.run(["git","clone","--quiet","--branch",branch,str(remote),str(clone)],
                       check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=30)
        need(git(clone,"rev-parse","HEAD").decode().strip()==commit,"REMOTE_COMMIT_MISMATCH")
        for path,want in expected.items():
            need(sha(safe_path(clone,path).read_bytes())==want,"REMOTE_ARTIFACT_MISMATCH")
    return {"status":"SYNTHETIC_GIT_REMOTE_READBACK_VERIFIED","commit":commit,
            "artifacts":expected,"production":False}
