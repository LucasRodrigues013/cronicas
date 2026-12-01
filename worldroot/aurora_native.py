"""Native Aurora cohort projection inside the existing disposable Codex graph.

An actual closed event is the authority. The roster remains source-bound,
individual design fields are not copied into historical facts, and no residence,
rank, citizenship, power or military service is conferred by manifestation.
"""
import json
from pathlib import Path
from . import aurora_manifestation as a
from . import aurora_persistence as p
from . import aurora_intake as intake
from . import git_cycle as g
from . import live_codex as c

def need(ok,message):
    if not ok:
        raise ValueError(message)

def manifest_rows(root,binding):
    records,sources=p.source_records(Path(root),{})
    need(sources==binding["sources"],"Aurora source manifest changed")
    need(len(records)==a.TOTAL and len({x[0] for x in records})==a.TOTAL
         and len({x[1] for x in records})==a.TOTAL
         and [x[3] for x in records]==list(range(1,a.TOTAL+1))
         and p.sha(p.encoded([x[:5] for x in records]).encode())==
             binding["roster_record_digest"],"Aurora individual manifest digest mismatch")
    return records

def matching_event(review,events):
    matches=[e for e in events if e.get("event_type")=="GENESIS_MANIFESTATION"]
    need(len(matches)==1,"Exactly one reviewed collective manifestation event required")
    e=matches[0];s=e.get("source",{})
    need(e.get("event_id")==review["event_id"] and e.get("canon_status")=="NARRADO"
         and e.get("clock")==review["clock"] and g.event_day(e,review["day"])==review["day"]
         and s.get("sha256")==review["full_text_sha256"]
         and s.get("line")==review["result"]["line"]
         and s.get("literal_anchor")==review["result"]["anchor"],
         "Canonical manifestation event differs from sealed source review")
    return e

def verify_archive(root,episode,previous_head,draft,events):
    root=Path(root)
    if episode!=a.EPISODE:return None
    request=g.load(root/"requests"/(episode+".json"))
    prep=g.load(root/"preparations"/(episode+".json"))
    inbox=g.load(root/"inbox"/(episode+".json"))
    rr=g.load(root/"episodes"/episode/"review/preparation_r33.json")
    _,manifest=g.verify_episode(root,episode)
    from .r33_runtime import digest
    body=dict(prep);seal=body.pop("preparation_sha256",None)
    need(seal==digest(body) and prep["head"]==previous_head
         and prep["delivery_id"]==episode and request["delivery_id"]==episode
         and request["head"]==previous_head and prep["request_sha256"]==digest(request)
         and rr["preparation_sha256"]==seal and rr["request_sha256"]==digest(request)
         and rr["source_head_sha256"]==digest(previous_head),
         "Aurora archived preparation binding mismatch")
    binding=prep["aurora_manifestation"]
    _,raw=intake.read(root,a.PLAN)
    _,approval=intake.read(root,a.APPROVAL)
    need(p.sha(raw)==binding["plan_sha256"] and p.sha(approval)==binding["approval_sha256"],
         "Aurora approved plan or approval changed")
    need(inbox["full_text"]==draft.full_text and inbox["prose"]==draft.prose
         and inbox["metadata"]==draft.metadata
         and rr["source_sha256"]==manifest["original_readback_sha256"]
         and rr["review_input_sha256"]==g.sha(g.canonical(inbox["r33_review"])),
         "Aurora archived literal or review changed")
    receipt=a.seal_review(binding,inbox)
    need(rr.get("aurora_manifestation")==receipt
         and manifest.get("aurora_manifestation_review_sha256")==
             g.sha(g.canonical(receipt["review"])),
         "Aurora receipt not sealed in immutable draft")
    matching_event(receipt["review"],events)
    return binding,receipt

def closure_seal(root,episode,previous_head,draft,events):
    checked=verify_archive(root,episode,previous_head,draft,events)
    if checked is None:return None
    binding,receipt=checked
    return g.sha(g.canonical({"binding":binding,"receipt":receipt}))

def materialize(db,records,binding,receipt,delta,sequence,source_sha,*,fail_after=None):
    """Atomic, idempotent graph projection; caller owns disposable graph."""
    review=receipt["review"];cohort=review["cohort"];eid=review["event_id"]
    need(receipt["status"]=="SOURCE_BOUND_DRAFT_MANIFESTATION_REVIEW"
         and review["count"]==a.TOTAL and review["full_text_sha256"]==source_sha
         and review["roster_record_digest"]==binding["roster_record_digest"]
         and receipt["binding_sha256"]==p.sha(p.encoded(binding).encode())
         and receipt["review_sha256"]==p.sha(p.encoded(review).encode())
         and receipt["canon_promotion"] is False and receipt["resident_delta"]==0
         and receipt["membership_delta"]==0 and delta["episode"]==a.EPISODE
         and len(records)==a.TOTAL and len({x[0] for x in records})==a.TOTAL
         and len({x[1] for x in records})==a.TOTAL
         and [x[3] for x in records]==list(range(1,a.TOTAL+1))
         and p.sha(p.encoded([x[:5] for x in records]).encode())==binding["roster_record_digest"],
         "Invalid native manifestation projection input")
    need(not db.in_transaction,"Aurora projection requires independent graph transaction")
    digest=g.sha(g.canonical({"binding":binding,"receipt":receipt}))
    declared={r["id"]:r for r in delta["new_entities"]}
    items=[]
    for reserved,key,path,ordinal,body_sha,raw in records:
        need(p.sha(raw.encode())==body_sha,"Aurora prospective row bytes changed")
        row=json.loads(raw);profile=row["profile"];source=row["source"];name=profile["design"]["name"]
        need(profile["reserved_id"]==reserved and c.norm(name)==key
             and source["path"]==path and source["ordinal"]==ordinal
             and row["status"]=="PROSPECTIVE_ONLY","Aurora profile identity mismatch")
        observed=declared.get(reserved)
        if profile.get("named_concept"):
            need(observed is not None,"Named Aurora concept needs individual narrative evidence")
        if observed:
            need(observed["name"]==name and "Personagens" in observed["domains"]
                 and c.norm(name) in c.norm(observed["anchor"])
                 and observed["line"]>=review["cause"]["line"],
                 "Named Aurora identity not literally evidenced in this manifestation")
        items.append((reserved,name,key,path,ordinal,source["chunk_sha256"],
                      source["row_sha256"],body_sha,name if observed else None))
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS aurora_genesis_event(
            cohort TEXT PRIMARY KEY,event_id TEXT UNIQUE NOT NULL REFERENCES codex_events(event_id),
            episode TEXT UNIQUE NOT NULL,sequence INTEGER UNIQUE NOT NULL,
            source_sha TEXT NOT NULL,seal TEXT NOT NULL,count INTEGER NOT NULL CHECK(count=10000))""")
        db.execute("""CREATE TABLE IF NOT EXISTS aurora_genesis_person(
            person_id TEXT PRIMARY KEY REFERENCES records(id),
            cohort TEXT NOT NULL REFERENCES aurora_genesis_event(cohort),
            ordinal INTEGER NOT NULL,source_path TEXT NOT NULL,chunk_sha TEXT NOT NULL,
            row_sha TEXT NOT NULL,profile_sha TEXT NOT NULL,actual_name TEXT,
            UNIQUE(cohort,ordinal))""")
        existing=db.execute("SELECT event_id,episode,sequence,source_sha,seal,count FROM aurora_genesis_event WHERE cohort=?",(cohort,)).fetchone()
        expected=(eid,a.EPISODE,sequence,source_sha,digest,a.TOTAL)
        expected_people=[(i[0],cohort,i[4],i[3],i[5],i[6],i[7],i[8]) for i in items]
        if existing:
            need(existing==expected,"Changed or duplicate closed Aurora cohort")
            actual=db.execute("SELECT person_id,cohort,ordinal,source_path,chunk_sha,row_sha,profile_sha,actual_name FROM aurora_genesis_person WHERE cohort=? ORDER BY ordinal",(cohort,)).fetchall()
            need(actual==expected_people,"Aurora persisted individual manifest changed")
            actual_links={x[0] for x in db.execute("SELECT entity_id FROM codex_event_entities WHERE event_id=? AND role='MANIFESTED_PERSON'",(eid,))}
            need(actual_links=={i[0] for i in items},"Aurora reverse identity links missing or changed")
            stored_event=db.execute("SELECT episode,sequence,ordinal,day,clock,entity_id,kind,source_sha,line,anchor FROM codex_events WHERE event_id=?",(eid,)).fetchone()
            need(stored_event==(a.EPISODE,sequence,-1,review["day"],review["clock"],"lucas",
                 "GENESIS_MANIFESTATION",source_sha,review["result"]["line"],review["result"]["anchor"]),
                 "Aurora native origin event changed")
            rows=db.execute("SELECT p.person_id,r.body FROM aurora_genesis_person p JOIN records r ON r.id=p.person_id WHERE p.cohort=? ORDER BY p.ordinal",(cohort,)).fetchall()
            need(len(rows)==a.TOTAL,"Missing native Aurora identities")
            for (ident,raw),item in zip(rows,items):
                body=json.loads(raw); origin=body.get("genesis_origin",{});ref=body.get("aurora_design_ref",{})
                need(ident==item[0] and body["name"]==item[1] and origin.get("event_id")==eid
                     and origin.get("source_sha256")==source_sha and origin.get("day")==review["day"]
                     and ref.get("row_sha256")==item[6] and ref.get("profile_sha256")==item[7],
                     "Native Aurora identity provenance changed")
            return {"status":"IDEMPOTENT","persons":a.TOTAL,"resident_delta":0,"membership_delta":0}
        rows=c.graph_rows(db,public=False)
        by_id={r["id"]:r for r in rows}
        names={}
        for row in rows:
            for n in [row["id"],row["name"],*row.get("aliases",[])]:
                names.setdefault(c.norm(n),set()).add(row["id"])
        need("lucas" in by_id and "genese" in by_id,"Missing creator or GÊNESE record")
        for ident,name,key,path,ordinal,chunk_sha,row_sha,profile_sha,actual_name in items:
            allowed={ident} if actual_name is not None else set()
            need((names.get(key,set())|names.get(c.norm(ident),set()))<=allowed,
                 "Native Aurora name or ID collision")
            need((ident in by_id)==(actual_name is not None),
                 "Unrelated existing identity or missing named Codex delta")
            origin={"kind":"GENESIS_MANIFESTATION","cohort":cohort,"event_id":eid,
                    "day":review["day"],"clock":review["clock"],"source_sha256":source_sha,
                    "line":review["result"]["line"],"location_label":review["location"]}
            design_ref={"scope":"AUTHOR_ONLY_PROSPECTIVE_DESIGN_NOT_NARRATED_ATTRIBUTES",
                        "path":path,"ordinal":ordinal,"chunk_sha256":chunk_sha,
                        "row_sha256":row_sha,"profile_sha256":profile_sha}
            if ident in by_id:
                body=by_id[ident].copy()
                need(body["name"]==name and "genesis_origin" not in body,"Named origin conflict")
                body.update(genesis_origin=origin,aurora_design_ref=design_ref,actual_name=actual_name)
                db.execute("UPDATE records SET body=? WHERE id=?",(c.jsonstr(body),ident))
            else:
                # Design name reserves identity/search namespace, not character knowledge.
                body={"id":ident,"name":name,"aliases":[],"domains":["Personagens"],
                      "scope":"MANIFESTED_PERSON_REVIEWED","name_scope":"AUTHOR_DESIGN_NOT_NARRATED",
                      "actual_name":None,"actual_gender":None,"genesis_origin":origin,
                      "aurora_design_ref":design_ref}
                db.execute("INSERT INTO records VALUES(?,?,?)",("dossiers",ident,c.jsonstr(body)))
            if fail_after==ordinal:raise RuntimeError("Injected native Aurora transaction failure")
        event={"kind":"GENESIS_MANIFESTATION","entity_id":"lucas","day":review["day"],
               "clock":review["clock"],"scope":"WORLD","line":review["result"]["line"],
               "anchor":review["result"]["anchor"],"value":{"cohort":cohort,"count":a.TOTAL,
               "spell_id":"genese","location_label":review["location"]}}
        db.execute("INSERT INTO codex_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (eid,a.EPISODE,sequence,-1,review["day"],review["clock"],"lucas",
                    event["kind"],c.jsonstr(event),source_sha,event["line"],event["anchor"]))
        c.index_event_entities(db,eid,event)
        db.execute("INSERT INTO aurora_genesis_event VALUES(?,?,?,?,?,?,?)",(cohort,*expected))
        db.executemany("INSERT INTO aurora_genesis_person VALUES(?,?,?,?,?,?,?,?)",expected_people)
        db.executemany("INSERT INTO codex_event_entities VALUES(?,?,?)",
                       ((eid,i[0],"MANIFESTED_PERSON") for i in items))
        need(not db.execute("PRAGMA foreign_key_check").fetchall(),"Native Aurora foreign key mismatch")
    return {"status":"PROJECTED_IN_DISPOSABLE_CODEX","persons":a.TOTAL,"resident_delta":0,"membership_delta":0}

def preview(root,packet,payload,db,delta,sequence):
    if payload["delivery_id"]!=a.EPISODE:return None
    binding=packet["aurora_manifestation"];receipt=a.seal_review(binding,payload)
    matching_event(receipt["review"],payload["reviewed_events"])
    return materialize(db,manifest_rows(root,binding),binding,receipt,delta,sequence,
                       receipt["review"]["full_text_sha256"])

def project_closed(root,db,closure,draft,delta):
    if closure["episode_id"]!=a.EPISODE:return None
    prep=g.load(Path(root)/"preparations"/(a.EPISODE+".json"))
    prior=prep["head"]
    need(closure["previous_head_sha256"]==g.sha(g.canonical(prior))
         and closure["previous_episode_id"]==prior["episode_id"]
         and closure["sequence"]==prior["sequence"]+1,"Aurora closed HEAD chain mismatch")
    binding,receipt=verify_archive(root,a.EPISODE,prior,draft,closure["events"])
    need(closure["aurora_manifestation_sha256"]==g.sha(g.canonical({"binding":binding,"receipt":receipt})),
         "Aurora canonical closure seal mismatch")
    return materialize(db,manifest_rows(root,binding),binding,receipt,delta,
                       closure["sequence"],closure["story_sha256"])
