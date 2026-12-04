"""Controlled activation and author-reviewed preparation/draft integration.
The immutable D580 package is grandfathered: no retroactive simulation or review.
"""
from pathlib import Path
import copy, hashlib
from . import world_simulation as w

ACTIVATION=Path("ops/WORLD_SIMULATION_ACTIVATION.json")
SCHEMA="worldroot-simulation-activation-v1"

def git_blob_sha(raw):
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()

def specification(root):
    path=root/ACTIVATION
    if not path.exists(): return None
    p=w.read(path)
    w.need(p.get("schema")==SCHEMA and p.get("status")=="AUTHOR_APPROVED_STAGED"
           and p.get("project")=="CRONICAS_DE_UM_NOVO_MUNDO"
           and isinstance(p.get("approval_ref"),str) and p["approval_ref"].strip(),
           "Invalid simulation activation authority")
    h=p["verified_head"]; target=p["start_after"]
    w.closure_check(root,h)
    w.need(target["sequence"]==h["sequence"]+1 and w.ident(target["episode_id"]),
           "Invalid activation boundary")
    folder=root/"episodes"/target["episode_id"]/"draft"
    literal=folder/"narrativa_integral.md"
    w.need(literal.is_file() and not literal.is_symlink() and
           hashlib.sha256(literal.read_bytes()).hexdigest()==target["source_sha256"],
           "Frozen activation episode differs")
    for name,hash_value in p["frozen_git_blobs"].items():
        file=root/name
        w.need(file.is_file() and not file.is_symlink() and
               git_blob_sha(file.read_bytes())==hash_value,
               "Frozen artifact changed: "+name)
    return p

def model(root,spec,new_head):
    target=spec["start_after"]; base=w.head_ref(new_head)
    w.need(base["episode_id"]==target["episode_id"] and base["sequence"]==target["sequence"],
           "Activation requires exact approved boundary")
    c=copy.deepcopy(spec["model"])
    c.update(schema=w.VERSION,model_status="AUTHOR_APPROVED",approval_ref=spec["approval_ref"],
             baseline=base,require_bound_preparation=True)
    for rule in c["rules"]:
        rule["first_due"]=w.clock(base)+rule.pop("first_after_minutes")
    # At preparation time D580 closure is not yet persisted. Its exact source
    # is checked separately; historical baselines use prior closed evidence only.
    w.validate(c)
    for e,row in c["entities"].items():
        for m,v in row["metrics"].items():
            if v["value"] is not None:
                w.proof(root,v["evidence"],spec["verified_head"])
                w.need(m!="population","Activation has no recovered resident census")
    for rule in c["rules"]:
        w.proof(root,rule["evidence"],spec["verified_head"])
    return c

def prepare_bootstrap(root,head,new_head,closure):
    spec=specification(root)
    if spec is None: return None
    w.need(w.head_ref(head)==spec["verified_head"],"Activation was skipped or HEAD changed")
    target=spec["start_after"]
    w.need(closure["story_sha256"]==target["source_sha256"] and
           new_head["episode_id"]==target["episode_id"],"Not the authorized activation episode")
    c=model(root,spec,new_head)
    state=w.initial(c)
    return {"bootstrap":True,"config":c,"snapshot":state,"directory":root/w.BASE,
            "activation_sha256":w.digest(spec)}

def persist_bootstrap(prepared):
    d=prepared["directory"]
    w.need(not (d/"config.json").exists() and not (d/"snapshot.json").exists(),"Simulation already initialized")
    d.mkdir(parents=True,exist_ok=True)
    (d/"config.json").write_bytes(w.canonical(prepared["config"]))
    (d/"snapshot.json").write_bytes(w.canonical(prepared["snapshot"]))
    (d/"activation_receipt.json").write_bytes(w.canonical({
        "schema":"worldroot-simulation-activation-receipt-v1",
        "activation_sha256":prepared["activation_sha256"],
        "config_sha256":w.digest(prepared["config"]),
        "head":prepared["snapshot"]["head"],"retroactive_events":0}))
    return "ACTIVATED_AT_CLOSURE_NO_RETROACTIVE_EVENTS"

def pending_query(root,head,entity=None):
    spec=specification(root)
    if spec is None: return None
    w.need(w.head_ref(head)==spec["verified_head"],"Simulation activation missing after boundary")
    rows=spec["model"]["entities"]
    w.need(entity is None or entity in rows,"Unknown entity")
    return {"status":"STAGED_AWAITING_GENUINE_CLOSURE","head":w.head_ref(head),
        "activation_after":spec["start_after"]["episode_id"],
        "historical_observations":{e:{m:v for m,v in row["metrics"].items()
            if v.get("kind")!="MODEL_COUNTER"} for e,row in rows.items() if entity is None or entity==e},
        "coverage":{e:row["coverage"] for e,row in rows.items() if entity is None or entity==e},
        "note":"Historical observations only; no simulation tick, no resident census fabricated."}

def brief(root,head):
    if not (root/w.BASE/"config.json").exists(): return None
    c,s=w.replay(root,head)
    preview_target=dict(w.head_ref(head),episode_id="NON_CANONICAL_FORECAST",sequence=head["sequence"]+1,day=head["day"]+1)
    forecast,events=w.advance(c,s,preview_target)
    return {"schema":"worldroot-simulation-preparation-v1","head":s["head"],
            "snapshot_sha256":w.digest(s),"config_sha256":w.digest(c),
            "metrics":s["metrics"],"rules":s["rules"],
            "entity_coverage":{k:v["coverage"] for k,v in c["entities"].items()},
            "rule_catalog":c["rules"],"forecast":{"status":"NON_CANONICAL_CONDITIONAL_NEXT_24H",
                "from_minute":s["clock"],"to_minute":forecast["clock"],"events":events,
                "note":"Only events due within the actually elapsed episode and reconciled with its source can be closed. Forecast is not fact."},
            "metric_catalog":{k:v["metrics"] for k,v in c["entities"].items()},
            "note":"Plan against this state. Model work counters are not measured output. Preview only until actual author choice. Submit world_simulation_review with exact full_text line anchors and causal interventions; unknown stays unknown."}

def preflight(root,head,payload):
    c,s=w.replay(root,head)
    eid=payload["delivery_id"]; meta=payload["metadata"]
    prep=w.read(root/"preparations"/(eid+".json"))
    bound=prep.get("world_simulation")
    w.need(bound==brief(root,head),"Simulation preparation missing/stale")
    review=payload.get("world_simulation_review")
    text=payload["full_text"]; lines=text.splitlines()
    w.need(isinstance(review,dict) and review.get("review_status")=="REVIEWED_ALL_QUANTITATIVE_WORLD_CLAIMS"
           and isinstance(review.get("claims"),list) and review.get("source_sha256")==hashlib.sha256(text.encode()).hexdigest()
           and review.get("snapshot_sha256")==bound["snapshot_sha256"],
           "World simulation review not bound to preparation and narrative")
    target=dict(w.head_ref(head),episode_id=eid,sequence=head["sequence"]+1,day=meta["day"],hour=meta["hour"])
    from .aurora_simulation import draft_binding, append_event
    draft_binding(prep,payload,review)
    ext=w.source_interventions(c,s,target,review,lines)
    nxt,events=w.advance(c,s,target,ext)
    events=append_event(s,target,review,lines,events)
    from .world_simulation_revisions import revise
    c,nxt,revision=revise(root,c,nxt,target,review,lines)
    w.validate_claims(c,s,nxt,target,review,lines,events,revision)
    return review
