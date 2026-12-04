"""Single R36 operational director. Reuses the existing native validators.

No generation, new author choices, journal format, database schema or parallel
ledger. Mutating phases run only in an isolated archive Git worktree; the
publisher commits all resulting files together and performs remote readback.
A successful local phase is NOT a publication receipt.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from . import git_cycle as g
from .ledger import GateError
from .turn_continuity import audit_turn_handoff

POLICY = "ops/ENGINE_PUBLISHING_POLICY.json"


def need(condition, message):
    if not condition:
        raise GateError(message)


def checked_head(root, expected_id, expected_sequence):
    head = g.load(root / "canon/HEAD.json")
    need(head.get("episode_id") == expected_id and
         head.get("sequence") == expected_sequence, "STALE_HEAD")
    resume = g.load(root / "ops/RESUME.json")
    projected = resume.get("canon_head", {})
    need(projected.get("episode_id") == expected_id and
         projected.get("sequence") == expected_sequence and
         projected.get("source_sha256") == head.get("source_sha256"),
         "STALE_RESUME")
    return head, resume


def check_pin(root, engine_commit):
    policy = g.load(root / POLICY)
    need(re.fullmatch(r"[0-9a-f]{40}", engine_commit or "") is not None,
         "EXACT_ENGINE_COMMIT_REQUIRED")
    need(policy.get("engine_code_commit") == engine_commit,
         "ENGINE_PIN_MISMATCH")
    convergence = policy.get("r36_convergence", {})
    need(not convergence or convergence.get("engine_commit") == engine_commit,
         "OMEGA_ENGINE_PIN_MISMATCH")
    maturity = policy.get("r36_maturity", {})
    need(not maturity or maturity.get("engine_commit") == engine_commit,
         "CODEX_ENGINE_PIN_MISMATCH")
    simulation = policy.get("world_simulation", {})
    need(not simulation or simulation.get("engine_commit") == engine_commit,
         "SIMULATION_ENGINE_PIN_MISMATCH")
    return policy


def check_codex(root, head):
    from .live_codex import load_registry
    registry = load_registry(root)
    if registry is None:
        return {"status": "NOT_CONFIGURED"}
    path = root / "canon/codex.sqlite"
    need(path.is_file() and not path.is_symlink(), "CODEX_MISSING")
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True) as db:
        need(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
             "CODEX_INTEGRITY")
        need(not db.execute("PRAGMA foreign_key_check").fetchall(),
             "CODEX_FOREIGN_KEY")
        meta = dict(db.execute("SELECT key,value FROM meta"))
        need(json.loads(meta.get("head", "null")) == head and
             meta.get("registry_sha") == registry[1], "CODEX_STALE")
        return {"status": "VERIFIED", "records": db.execute(
            "SELECT count(*) FROM records").fetchone()[0]}


def verify_base(root, expected_id, expected_sequence, engine_commit):
    root = Path(root).resolve()
    check_pin(root, engine_commit)
    head, resume = checked_head(root, expected_id, expected_sequence)
    g.verify_db(root, head)
    from .world_simulation import verify_state
    simulation = verify_state(root, head)
    codex = check_codex(root, head)
    return {"head": head, "resume": resume, "codex": codex, "simulation": simulation}


def verify(root, expected_id, expected_sequence, engine_commit):
    root = Path(root).resolve()
    base = verify_base(root, expected_id, expected_sequence, engine_commit)
    head, resume = base["head"], base["resume"]
    latest = resume.get("latest_unclosed_draft") or head
    previous = latest["episode_id"]
    handoff = audit_turn_handoff(root, previous, expected_head_id=expected_id)
    need(handoff.get("ready") is True, "HANDOFF_NOT_VERIFIED")
    return {**base, "handoff": handoff}


def require_exact_preparation(root, episode, head):
    from .r33_runtime import read, digest
    p = read(root / "preparations" / (episode+".json"))
    content = dict(p)
    seal = content.pop("preparation_sha256", None)
    need(p.get("delivery_id") == episode and p.get("head") == head and
         seal == digest(content), "PREPARATION_INVALID_OR_STALE")
    request = read(root / "requests" / (episode+".json"))
    need(p.get("request_sha256") == digest(request), "REQUEST_CHANGED")
    need("r35_plan" in p and "r34_intent" in p and
         "refinement" in p["r35_plan"], "REQUIRED_R35_PLAN_MISSING")
    policy = g.load(root / POLICY)
    if policy.get("r36_convergence"):
        need("historical_editorial_recovery" in p, "OMEGA_PREPARATION_MISSING")
    if policy.get("before_new_episode", {}).get("universal_codex"):
        need("universal_codex" in p, "CODEX_PREPARATION_MISSING")
    if (root / "canon/world_simulation/config.json").is_file():
        need("world_simulation" in p, "SIMULATION_PREPARATION_MISSING")
    return p


def prepare(root, episode, expected_id, expected_sequence, engine_commit):
    root = Path(root).resolve()
    g.check_id(episode)
    check_pin(root, engine_commit)
    head, resume = checked_head(root, expected_id, expected_sequence)
    from .rejected_draft import validate, reconcile
    if validate(root, head, resume, episode) is None:
        return _prepare_verified(root, episode, expected_id, expected_sequence, engine_commit)

    # The ordinary reader gate correctly rejects R1. Verify the committed state
    # and the exact author rejection first, then reconcile the derived RESUME.
    # The normal full handoff is still required, now against actual closed HEAD.
    # If any phase fails, restore the original projection, never rewrite R1.
    verify_base(root, expected_id, expected_sequence, engine_commit)
    _legacy_tools(root)
    from worldroot_memory_delta import resume as regenerate_resume
    target = root / "ops/RESUME.json"
    original = target.read_bytes()
    projected = reconcile(root, head, resume, episode, regenerate_resume)
    try:
        return _prepare_verified(root, episode, expected_id, expected_sequence, engine_commit)
    except Exception:
        if g.load(root / "canon/HEAD.json") == head and g.load(target) == projected:
            target.write_bytes(original)
        raise


def _prepare_verified(root, episode, expected_id, expected_sequence, engine_commit):
    state = verify(root, expected_id, expected_sequence, engine_commit)
    need(state["resume"].get("latest_unclosed_draft") is None,
         "UNRESOLVED_PREVIOUS_DRAFT")
    need(not (root / "editorial/rejections" / (episode+".json")).exists(),
         "REJECTED_EPISODE")
    from .r33_runtime import read, prepare_from_request
    request = read(root / "requests" / (episode+".json"))
    need(request.get("head") == state["head"] and
         request.get("delivery_id") == episode, "REQUEST_STALE")
    need("r34_intent" in request and "refinement" in
         request.get("r35_plan", {}), "REQUIRED_R35_PLAN_MISSING")
    if not (root / "preparations" / (episode+".json")).is_file():
        prepare_from_request(root, request)
    prep = require_exact_preparation(root, episode, state["head"])
    need(g.load(root/"canon/HEAD.json") == state["head"],
         "PREPARE_CHANGED_HEAD")
    return {"status": "PREPARED_LOCAL", "episode": episode,
            "preparation_sha256": prep["preparation_sha256"],
            "remote_readback": False}


def _legacy_tools(root):
    # Retain the exact existing archive-side provenance / projection helpers.
    # The workflow must check out trusted archive data and tools at a known ref.
    sys.path.insert(0, str(root/"tools"))


def archive(root, episode, expected_id, expected_sequence, engine_commit):
    root = Path(root).resolve()
    state = verify(root, expected_id, expected_sequence, engine_commit)
    g.check_id(episode)
    require_exact_preparation(root, episode, state["head"])
    need(not state["resume"].get("latest_unclosed_draft") or
         state["resume"]["latest_unclosed_draft"]["episode_id"] == episode,
         "DIFFERENT_PENDING_DRAFT")
    inbox = root/"inbox"/(episode+".json")
    payload = g.load(inbox)
    need(payload.get("metadata", {}).get("worldroot_revision") == 35 and
         "refinement" in payload.get("r35_review", {}), "R35_REVIEW_REQUIRED")
    from .draft_inbox import archive_inbox
    from .delivery_gate import audit_release
    result = archive_inbox(root, inbox)
    _legacy_tools(root)
    from lvi_predelivery import prepare_lvi
    from worldroot_memory_delta import draft_delta, resume
    from worldroot_voice_audit import review as review_voice
    prepare_lvi(root, episode)
    gate = audit_release(root, episode)
    need(gate.get("release_allowed") is True, "READER_RELEASE_BLOCKED")
    receipt = {"schema": "worldroot-reader-release-receipt-v1",
               "episode_id": episode,
               "status": "ARCHIVED_DRAFT_VERIFIED_FOR_READER",
               "story_sha256": gate["story_sha256"],
               "source_path": "episodes/"+episode+"/draft/narrativa_integral.md",
               "canon_promoted": False,
               "chat_delivery": "CHAT_MUST_FETCH_AND_CHECK_SHA_BEFORE_DISPLAY"}
    path = root/"delivery/reader_receipts"/(episode+".json")
    data = g.canonical(receipt)
    if path.exists():
        need(path.read_bytes() == data, "READER_RECEIPT_CONFLICT")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    draft_delta(root, episode, write=True)
    review_voice(root, episode, write=True)
    resume(root, write=True)
    check = audit_turn_handoff(root, episode, expected_head_id=expected_id)
    need(check.get("ready") is True, "R27_HANDOFF_BLOCKED")
    need(g.load(root/"canon/HEAD.json") == state["head"],
         "ARCHIVE_CHANGED_HEAD")
    metadata = g.load(root/"episodes"/episode/"draft/checkpoint_candidato.json")
    chapter_package = None
    if metadata.get("part") == "V":
        from github_chapter_publisher import publish
        chapter_package = publish(root, metadata["book"], metadata["chapter"])
    return {"status": "ARCHIVED_LOCAL", "episode": episode,
            "chapter_package": chapter_package,
            "source_sha256": receipt["story_sha256"],
            "remote_readback": False, "native_result": result["status"]}


def close(root, episode, expected_id, expected_sequence, engine_commit):
    root = Path(root).resolve()
    state = verify(root, expected_id, expected_sequence, engine_commit)
    g.check_id(episode)
    need((state["resume"].get("latest_unclosed_draft") or {}).get(
        "episode_id") == episode, "NO_VERIFIED_TARGET_DRAFT")
    choices = g.verify_choices(root)
    pending = [c for c in choices if not (
        root/"canon/episodes"/(c["episode_id"]+".json")).exists()]
    need(len(pending) == 1 and pending[0]["episode_id"] == episode,
         "EXACTLY_ONE_REAL_AUTHOR_CHOICE_REQUIRED")
    _legacy_tools(root)
    from worldroot_canon_selection_guard import verify_prior
    prior = verify_prior(root)
    need(prior.get("status") == "PRIOR_EPISODE_ELIGIBLE_FOR_ENGINE_CLOSURE" and
         prior.get("previous_episode") == episode, "CANON_SELECTION_GUARD_BLOCKED")
    result = g.close(root)
    head = g.load(root/"canon/HEAD.json")
    need(head["episode_id"] == episode and
         head["sequence"] == expected_sequence+1, "UNEXPECTED_CANON_ADVANCE")
    _legacy_tools(root)
    from worldroot_memory_delta import canon_delta, resume
    from worldroot_chapter_seal import seal_head_if_last
    canon_delta(root, episode, write=True)
    seal_head_if_last(root)
    resume(root, write=True)
    verify(root, episode, expected_sequence+1, engine_commit)
    check = audit_turn_handoff(root, episode, expected_head_id=episode,
                              require_canon_promotion=True)
    need(check.get("ready") is True, "CANONICAL_HANDOFF_BLOCKED")
    return {"status": "CLOSED_LOCAL", "episode": episode,
            "sequence": head["sequence"], "native_result": result["result"],
            "remote_readback": False}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=("verify", "prepare", "archive", "close"))
    p.add_argument("--archive-root", type=Path, required=True)
    p.add_argument("--expected-head", required=True)
    p.add_argument("--expected-sequence", type=int, required=True)
    p.add_argument("--engine-commit", required=True)
    p.add_argument("--episode")
    p.add_argument("--isolated-worktree", action="store_true")
    a = p.parse_args(argv)
    args = (a.expected_head, a.expected_sequence, a.engine_commit)
    if a.phase == "verify":
        result = verify(a.archive_root, *args)
        # Do not disclose fictional corpus, private director data or source spans.
        result = {"status": "VERIFIED_LOCAL", "head": result["head"]["episode_id"],
                  "sequence": result["head"]["sequence"],
                  "codex": result["codex"], "remote_readback": False}
    else:
        need(a.isolated_worktree and a.episode, "ISOLATED_WORKTREE_AND_EPISODE_REQUIRED")
        result = globals()[a.phase](a.archive_root, a.episode, *args)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
