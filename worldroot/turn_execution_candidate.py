"""R36.1 candidate: operational receipts, never a replacement for canon/runtime.

No network credentials, generation, synthetic author choice or production mutation.
An adapter supplies trusted remote reads and explicit dispatch. The journal is
operational metadata only, in caller-owned durable storage outside Git.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from time import time_ns

from . import unified_runtime as native
from .r33_runtime import digest as native_digest
from .r34_experience import validate_intent
from .r35_longform import validate_plan

PHASES = ("LOAD", "CHOICE", "CLOSE", "PREPARE", "GENERATE", "SAVE", "VERIFY", "PLAY")
REMOTE_PHASES = {"CHOICE", "CLOSE", "PREPARE", "SAVE", "VERIFY"}
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")

class OperationalError(ValueError):
    pass

def need(ok, code):
    if not ok:
        raise OperationalError(code)

def seal(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def valid_sha(value, pattern=HEX64):
    return isinstance(value, str) and pattern.fullmatch(value) is not None

def schema_guard(request, choice, head, policy_text=None):
    """Read-only fast guard. Native validators retain final authority."""
    need(request.get("schema") == "worldroot-r33-request-v1" and
         request.get("project") == "CRONICAS_DE_UM_NOVO_MUNDO", "INVALID_REQUEST")
    native.g.check_id(request.get("delivery_id", ""))
    need(request.get("head") == head, "STALE_HEAD")
    need(choice.get("schema") == "worldroot-author-choice-v1" and
         choice.get("author_source") == "USER_MESSAGE" and
         choice.get("episode_id") == head.get("episode_id"), "CHOICE_AUTHORITY_REQUIRED")
    need(request.get("choice_sha256") == native_digest(choice), "CHOICE_MISMATCH")
    intent = validate_intent(request, policy_text=policy_text)
    plan = validate_plan(request, choice)
    return {"status": "STRUCTURE_VALID", "intent": intent, "plan": plan,
            "request_sha256": native_digest(request), "native_prepare_required": True}

def prepare_candidate(root, request, choice, expected_id, expected_sequence, pin):
    """Local isolated worktree only. Does not save a request or publish."""
    root = Path(root).resolve()
    native.need((root / ".git").exists(), "ISOLATED_WORKTREE_REQUIRED")
    native.check_pin(root, pin)
    head, _ = native.checked_head(root, expected_id, expected_sequence)
    schema_guard(request, choice, head)
    persisted = native.g.load(root / "requests" / (request["delivery_id"] + ".json"))
    need(persisted == request, "PERSISTED_REQUEST_MISMATCH")
    return native.prepare(root, request["delivery_id"], expected_id, expected_sequence, pin)

def classify(exc):
    """Do not persist raw exception messages (may contain story excerpts)."""
    s = str(exc)
    if s.startswith(("R35 invalid focus", "R34 ", "R35 ", "INVALID_REQUEST")):
        return "SCHEMA_OR_EDITORIAL_REJECTED"
    if s.startswith(("STALE_", "ENGINE_PIN_", "CHOICE_", "POLICY_", "REQUEST_", "BINDING_")):
        return "AUTHORITY_CONFLICT"
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return "TRANSPORT_UNKNOWN"
    return "NATIVE_OR_TRANSPORT_FAILURE"

def cache_key(*, engine, policy, dependencies, corpus, suite, runner, interpreter):
    """Exact inputs only; never grants permission to skip per-episode gates."""
    need(valid_sha(engine, HEX40), "ENGINE_PIN_REQUIRED")
    for value in (policy, dependencies, corpus, suite):
        need(valid_sha(value), "CACHE_INPUT_HASH_REQUIRED")
    need(bool(runner and interpreter), "CACHE_ENVIRONMENT_REQUIRED")
    return seal(dict(engine=engine, policy=policy, dependencies=dependencies,
                     corpus=corpus, suite=suite, runner=runner, interpreter=interpreter))

def remote_readback(commit, expected, read_bytes):
    """Transport must resolve immutable commit, not current branch content."""
    need(valid_sha(commit, HEX40) and isinstance(expected, dict) and expected,
         "REMOTE_EXPECTATION_REQUIRED")
    actual = {}
    for path, want in sorted(expected.items()):
        p = PurePosixPath(path)
        need(not p.is_absolute() and ".." not in p.parts and str(p) == path and
             valid_sha(want), "UNSAFE_READBACK_EXPECTATION")
        raw = read_bytes(commit, path)
        need(isinstance(raw, bytes) and sha(raw) == want, "REMOTE_READBACK_MISMATCH")
        actual[path] = want
    return {"commit": commit, "artifacts": actual}

class Journal:
    """Durable single-database FIFO for one archive; no canonical authority.

    Reconcile ambiguous attempts by checking remote artifacts or run status;
    do not retry a possibly successful mutation just because a call timed out.
    SQLite coordinates writers sharing this database only; remote CAS required.
    """
    def __init__(self, path):
        path = Path(path).absolute()
        need(path.parent.is_dir() and not path.is_symlink(), "UNSAFE_JOURNAL")
        need(not any((p / ".git").exists() for p in path.parents), "JOURNAL_OUTSIDE_GIT_REQUIRED")
        need(os.name == "posix", "OWNER_ONLY_POSIX_REQUIRED")
        if not path.exists():
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            except FileExistsError:
                pass
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
             and not (info.st_mode & 0o077), "OWNER_ONLY_JOURNAL_REQUIRED")
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS turns(
          q INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL,
          binding TEXT NOT NULL, next INTEGER NOT NULL DEFAULT 0,
          status TEXT NOT NULL DEFAULT 'QUEUED');
        CREATE UNIQUE INDEX IF NOT EXISTS single_active ON turns(status)
          WHERE status='ACTIVE';
        CREATE TABLE IF NOT EXISTS attempts(
          turn_id TEXT NOT NULL REFERENCES turns(id), phase TEXT NOT NULL,
          attempt INTEGER NOT NULL, state TEXT NOT NULL,
          run_id TEXT, error TEXT, started INTEGER NOT NULL,
          PRIMARY KEY(turn_id,phase,attempt));
        CREATE TABLE IF NOT EXISTS receipts(
          turn_id TEXT NOT NULL REFERENCES turns(id), phase TEXT NOT NULL,
          receipt TEXT NOT NULL, receipt_sha TEXT NOT NULL,
          PRIMARY KEY(turn_id,phase));
        """)
    def close(self):
        self.db.close()
    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        else:
            self.db.execute("COMMIT")
    def enqueue(self, *, archive, episode, head_sha, choice_sha, engine, policy_sha):
        need(bool(archive and episode) and valid_sha(engine, HEX40) and
             all(valid_sha(x) for x in (head_sha, choice_sha, policy_sha)), "BINDING_INVALID")
        binding = dict(archive=archive, episode=episode, head_sha=head_sha,
                       choice_sha=choice_sha, engine=engine, policy_sha=policy_sha)
        ident = seal(binding)
        with self.tx():
            other = self.db.execute("SELECT id,binding FROM turns WHERE status!='DONE'").fetchall()
            need(not any(json.loads(x["binding"])["archive"] != archive for x in other),
                 "ONE_ARCHIVE_PER_QUEUE")
            need(not any(json.loads(x["binding"])["episode"] == episode and x["id"] != ident
                         for x in other), "BINDING_CONFLICT")
            self.db.execute("INSERT OR IGNORE INTO turns(id,binding) VALUES(?,?)",
                            (ident, json.dumps(binding, sort_keys=True)))
        return ident
    def activate(self):
        with self.tx():
            row = self.db.execute("SELECT id FROM turns WHERE status='ACTIVE'").fetchone()
            if row:
                return row["id"]
            row = self.db.execute("SELECT id FROM turns WHERE status='QUEUED' ORDER BY q LIMIT 1").fetchone()
            if row:
                self.db.execute("UPDATE turns SET status='ACTIVE' WHERE id=?", (row["id"],))
                return row["id"]
        return None
    def _active(self, ident, phase):
        row = self.db.execute("SELECT * FROM turns WHERE id=?", (ident,)).fetchone()
        need(row is not None and row["status"] == "ACTIVE" and
             row["next"] < len(PHASES) and PHASES[row["next"]] == phase, "PHASE_ORDER")
        return row
    def begin(self, ident, phase):
        with self.tx():
            self._active(ident, phase)
            last = self.db.execute("SELECT * FROM attempts WHERE turn_id=? AND phase=? ORDER BY attempt DESC LIMIT 1",
                                   (ident, phase)).fetchone()
            need(last is None or last["state"] == "FAILED_CONFIRMED", "RECONCILE_FIRST")
            attempt = 1 if last is None else last["attempt"] + 1
            self.db.execute("INSERT INTO attempts VALUES(?,?,?,'STARTED',NULL,NULL,?)",
                            (ident, phase, attempt, time_ns()))
        return attempt
    def claim_dispatch(self, ident, phase, attempt):
        with self.tx():
            self._active(ident, phase)
            cur = self.db.execute("UPDATE attempts SET state='DISPATCHING' WHERE turn_id=? AND phase=? AND attempt=? AND state='STARTED'",
                                  (ident, phase, attempt))
            need(cur.rowcount == 1, "RECONCILE_FIRST")
    def attach_run(self, ident, phase, attempt, run_id):
        need(isinstance(run_id, str) and run_id.isdecimal(), "RUN_ID_REQUIRED")
        with self.tx():
            self._active(ident, phase)
            cur = self.db.execute("UPDATE attempts SET run_id=?,state='DISPATCHED' WHERE turn_id=? AND phase=? AND attempt=? AND state IN ('DISPATCHING','DISPATCHED') AND (run_id IS NULL OR run_id=?)",
                                  (run_id, ident, phase, attempt, run_id))
            need(cur.rowcount == 1, "ATTEMPT_CONFLICT")
    def reconcile_failure(self, ident, phase, attempt, *, terminal, absence_verified, code):
        """Only an independently reconciled terminal failure permits a retry."""
        need(terminal is True and absence_verified is True and
             code in {"SCHEMA_OR_EDITORIAL_REJECTED", "AUTHORITY_CONFLICT",
                      "TRANSPORT_UNKNOWN", "NATIVE_OR_TRANSPORT_FAILURE", "CANCELLED"},
             "RECONCILE_FIRST")
        with self.tx():
            self._active(ident, phase)
            cur = self.db.execute("UPDATE attempts SET state='FAILED_CONFIRMED',error=? WHERE turn_id=? AND phase=? AND attempt=? AND state IN ('STARTED','DISPATCHING','DISPATCHED')",
                                  (code, ident, phase, attempt))
            need(cur.rowcount == 1, "ATTEMPT_CONFLICT")
    def finish(self, ident, phase, attempt, *, evidence, remote_commit=None, expected=None, read_bytes=None):
        """Store hashes only. Caller supplies evidence from actual native phase.
        Not a semantic certification; no receipt can be inferred from an HTTP 2xx.
        """
        need(valid_sha(evidence), "EVIDENCE_HASH_REQUIRED")
        remote = None
        if phase in REMOTE_PHASES:
            need(callable(read_bytes), "REMOTE_READBACK_REQUIRED")
            remote = remote_readback(remote_commit, expected, read_bytes)
        with self.tx():
            row = self._active(ident, phase)
            last = self.db.execute("SELECT * FROM attempts WHERE turn_id=? AND phase=? AND attempt=?",
                                   (ident, phase, attempt)).fetchone()
            need(last is not None and last["state"] in ("STARTED", "DISPATCHING", "DISPATCHED"), "ATTEMPT_CONFLICT")
            receipt = dict(turn=ident, phase=phase, attempt=attempt,
                           evidence=evidence, remote=remote, run_id=last["run_id"])
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?)",
                            (ident, phase, json.dumps(receipt, sort_keys=True), seal(receipt)))
            self.db.execute("UPDATE attempts SET state='VERIFIED' WHERE turn_id=? AND phase=? AND attempt=?",
                            (ident, phase, attempt))
            n = row["next"] + 1
            self.db.execute("UPDATE turns SET next=?,status=? WHERE id=?",
                            (n, "DONE" if n == len(PHASES) else "ACTIVE", ident))
        return receipt
    def status(self, ident):
        row = self.db.execute("SELECT * FROM turns WHERE id=?", (ident,)).fetchone()
        need(row is not None, "UNKNOWN_TURN")
        receipts = self.db.execute("SELECT phase,receipt_sha FROM receipts WHERE turn_id=?", (ident,)).fetchall()
        return dict(state=row["status"], next=PHASES[row["next"]] if row["next"] < len(PHASES) else None,
                    receipts={r["phase"]: r["receipt_sha"] for r in receipts})

def dispatch_explicit(journal, ident, phase, attempt, transport, workflow, ref, inputs):
    """Adapter contract: must return actual run ID; unknown outcomes stay STARTED.
    No default network client is installed or assumed.
    """
    need(callable(transport) and bool(workflow and ref), "DISPATCH_TRANSPORT_UNAVAILABLE")
    journal.claim_dispatch(ident, phase, attempt)
    run_id = transport(workflow, ref, inputs)
    journal.attach_run(ident, phase, attempt, str(run_id))
    return str(run_id)
