"""Aurora V3 prospective persistence candidate. Isolated, never a canonical promotion.

Use the audited PR #83 intake, including current native aliases, and persist
the source-bound 10,000 prospective cards in a separate database. A future
manifestation/closure adapter must independently be implemented and approved.
"""
from __future__ import annotations
import argparse, hashlib, json, os, sqlite3, tempfile
from pathlib import Path
from . import aurora_intake as intake
from .live_codex import graph_rows, norm
from .natural_codex import CHAR_FIELDS

SCHEMA = "worldroot-aurora-prospective-persistence-v1"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def native_snapshot(root):
    path = root / "canon/codex.sqlite"
    require(path.is_file(), "Native Codex missing")
    before = file_sha(path)
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True) as db:
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Native Codex integrity")
        require(not db.execute("PRAGMA foreign_key_check").fetchall(), "Native Codex foreign keys")
        rows = graph_rows(db, public=False)
        meta = dict(db.execute("SELECT key,value FROM meta"))
    require(before == file_sha(path), "Native Codex modified during audit")
    names = {}
    for row in rows:
        for name in [row["id"], row["name"], *row.get("aliases", [])]:
            if isinstance(name, str):
                names.setdefault(norm(name), set()).add(row["id"])
    return before, meta, names, len(rows)

def source_records(root, native_names):
    idx, idxraw = intake.read(root, intake.BASE+"index.json")
    ndoc, nraw = intake.read(root, intake.BASE+"named-concepts.json")
    named = {p["proposal_id"]:p for p in ndoc["profiles"]}
    sources = {intake.BASE+"index.json":sha(idxraw),intake.BASE+"named-concepts.json":sha(nraw)}
    for rel in (intake.V2, intake.V3, intake.LINEAGE):
        _, raw = intake.read(root, rel)
        sources[rel] = sha(raw)
    entries = []
    for chunk_info in idx["rows_files"]:
        path = chunk_info["path"]
        chunk, raw = intake.read(root, path)
        sources[path] = sha(raw)
        for number, row in enumerate(chunk["rows"], chunk_info["first"]):
            p = intake.expanded(row, idx, named)
            fields = intake.candidate_fields(p)
            require(set(fields) == set(CHAR_FIELDS), "Incomplete native field shape")
            reserved = p["reserved_id"]
            key = norm(p["design"]["name"])
            require(key not in native_names and norm(reserved) not in native_names,
                    "Current native Codex collision: "+reserved)
            require(all(p.get(k) is None for k in intake.NULL_FIELDS),
                    "Prospective record contains actual state")
            require(p["history"] == [] and p["actual_relationships"] == [] and p["free_choice"],
                    "Prospective record contains unearned history")
            body = encoded({"profile":p,"candidate_fields":fields,"status":"PROSPECTIVE_ONLY",
                            "source":{"path":path,"ordinal":number,"chunk_sha256":sources[path],
                                      "row_sha256":sha(encoded(row).encode())}})
            entries.append((reserved,key,path,number,sha(body.encode()),body))
    require(len(entries)==10000 and len({x[0] for x in entries})==10000 and
            len({x[1] for x in entries})==10000, "Missing or duplicate prospective identity")
    return entries, sources

def expected(root):
    root = Path(root).resolve()
    report = intake.audit(root)
    digest, native_meta, names, count = native_snapshot(root)
    records, sources = source_records(root, names)
    head, head_raw = intake.read(root, "canon/HEAD.json")
    receipt = {"schema":SCHEMA,"status":"PROSPECTIVE_PERSISTENCE_TEST_ONLY",
               "source_head":head["episode_id"],"source_head_sha256":sha(head_raw),
               "native_codex_sha256":digest,"native_records_checked":count,
               "native_meta_sha256":sha(encoded(native_meta).encode()),
               "native_alias_keys_checked":len(names),"native_collisions":0,
               "profiles":len(records),"named_concepts":report["named"],
               "native_field_count":len(CHAR_FIELDS),"sources":sources,
               "record_digest":sha(encoded([x[:5] for x in records]).encode()),
               "canon_writes":0,"manifested":0,"resident_delta":0,"membership_delta":0,
               "active_runtime_integrated":False}
    return records, receipt

def safe_target(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    require(not output.is_relative_to(root), "Target must be outside canonical archive")
    require(output.parent.is_dir(), "Output directory must already exist")
    return output

def verify_database(path, records, receipt):
    with sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True) as db:
        require(db.execute("PRAGMA integrity_check").fetchone()[0]=="ok","Prospective database integrity")
        require(not db.execute("PRAGMA foreign_key_check").fetchall(),"Prospective foreign keys")
        stored = db.execute("SELECT value FROM metadata WHERE key='receipt'").fetchone()
        require(stored and json.loads(stored[0])==receipt,"Stale or changed source-bound receipt")
        actual = db.execute("SELECT reserved_id,name_key,source_path,ordinal,body_sha256,body FROM prospective ORDER BY ordinal").fetchall()
        require(actual==records,"Prospective content/identity digest mismatch")
        require(db.execute("SELECT count(*) FROM prospective WHERE status!='PROSPECTIVE_ONLY'").fetchone()[0]==0,
                "Invalid actual state in prospective registry")
    return receipt

def persist(root, output, *, fail_after=None):
    root = Path(root).resolve()
    output = safe_target(root, output)
    records, receipt = expected(root)
    if output.exists():
        return verify_database(output, records, receipt)
    fd, name = tempfile.mkstemp(prefix=".aurora-",suffix=".sqlite",dir=output.parent)
    os.close(fd)
    temp = Path(name)
    try:
        with sqlite3.connect(temp) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript("""
              CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
              CREATE TABLE prospective(
                reserved_id TEXT PRIMARY KEY,name_key TEXT NOT NULL UNIQUE,
                source_path TEXT NOT NULL,ordinal INTEGER NOT NULL UNIQUE,
                body_sha256 TEXT NOT NULL,body TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PROSPECTIVE_ONLY' CHECK(status='PROSPECTIVE_ONLY')
              );
            """)
            for n, row in enumerate(records,1):
                db.execute("INSERT INTO prospective(reserved_id,name_key,source_path,ordinal,body_sha256,body) VALUES(?,?,?,?,?,?)",row)
                if fail_after==n:
                    raise RuntimeError("Injected prospective transaction failure")
            db.execute("INSERT INTO metadata VALUES('receipt',?)",(encoded(receipt),))
        verify_database(temp,records,receipt)
        require(file_sha(root/"canon/codex.sqlite")==receipt["native_codex_sha256"],
                "Native archive changed during materialization")
        # Atomic, no-clobber publication of the isolated candidate database.
        os.link(temp,output)
        return verify_database(output,records,receipt)
    finally:
        temp.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive-root",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    print(encoded(persist(a.archive_root,a.output)))

if __name__=="__main__":
    main()
