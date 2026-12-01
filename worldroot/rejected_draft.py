"""Fail-closed reconciliation of a rejected, immutable adjacent draft.

Only an isolated runtime worktree may persist the regenerated RESUME.
No author choice creation, HEAD advance, deletion or mutation of old packages.
"""
from pathlib import Path
from . import git_cycle as g
from .ledger import GateError

def need(condition, message):
    if not condition:
        raise GateError(message)

def validate(root, head, resume, replacement):
    root = Path(root)
    latest = resume.get("latest_unclosed_draft") or {}
    old = latest.get("episode_id")
    if not old:
        return None
    g.check_id(old)
    g.check_id(replacement)
    path = root / "editorial/rejections" / (old + ".json")
    if not path.exists():
        return None
    need(path.is_file() and not path.is_symlink(), "UNSAFE_REJECTION")
    record = g.load(path)
    need(record.get("schema") == "worldroot-author-rejected-draft-v1"
         and record.get("episode_id") == old
         and record.get("author_source") == "USER_MESSAGE"
         and record.get("do_not_promote") is True
         and record.get("do_not_reuse_as_opening") is True
         and record.get("head_unchanged") is True, "INVALID_REJECTION_AUTHORITY")
    need(record.get("approved_replacement", {}).get("episode_id") == replacement
         and replacement != old, "REPLACEMENT_ID_MISMATCH")
    need(not (root / "canon/episodes" / (old + ".json")).exists()
         and not list((root / "choices" / old).glob("option-*.json")),
         "REJECTED_DRAFT_ALREADY_SELECTED_OR_CLOSED")
    need(resume.get("all_pending_draft_ids") == [old], "OTHER_PENDING_DRAFTS")
    draft, manifest = g.verify_episode(root, old)
    need(record.get("original_narrative_sha256") ==
         manifest.get("original_readback_sha256") ==
         latest.get("source_sha256"), "REJECTED_SOURCE_HASH_MISMATCH")
    g._chronology(head, draft.metadata, prose=draft.prose)
    return {"rejected_episode": old, "replacement_episode": replacement,
            "source_sha256": latest["source_sha256"]}

def reconcile(root, head, resume, replacement, regenerate):
    """Validate then regenerate via existing archive-side projection helper."""
    receipt = validate(root, head, resume, replacement)
    if receipt is None:
        return resume
    projected = regenerate(root, write=False)
    need(projected.get("canon_head") == resume.get("canon_head")
         and projected.get("latest_unclosed_draft") is None
         and projected.get("all_pending_draft_ids") == [],
         "REJECTION_PROJECTION_CONFLICT")
    need(g.load(root / "canon/HEAD.json") == head, "REJECTION_HEAD_MOVED")
    target = root / "ops/RESUME.json"
    need(not target.is_symlink() and g.load(target) == resume,
         "REJECTION_RESUME_MOVED")
    target.write_bytes(g.canonical(projected))
    return projected
