"""Opt-in deterministic world simulation; no wall clock, no external API."""
from __future__ import annotations
import argparse, copy, hashlib, json, re
from pathlib import Path
from . import world_simulation_guards as guards
from . import world_simulation_transport as transport

VERSION="worldroot-world-simulation-v1"
BASE=Path("canon/world_simulation")
DOMAINS=set("demography economy housing infrastructure health education defense technology culture science industry society diplomacy factions characters guilds dungeons fauna flora trade".split())
ID=re.compile(r"^[a-zA-Z0-9_-]{1,120}$")
class SimulationError(ValueError): pass
def need(ok,msg):
    if not ok: raise SimulationError(msg)
def integer(x): return type(x) is int and x>=0
def ident(x): return isinstance(x,str) and bool(ID.fullmatch(x))
def canonical(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def digest(x): return hashlib.sha256(canonical(x)).hexdigest()
def read(p):
    need(p.is_file() and not p.is_symlink(),"Missing/unsafe simulation input: "+str(p))
    return json.loads(p.read_text(encoding="utf-8"))
def clock(h):
    s=h.get("hour","")
    need(integer(h.get("day")) and h["day"]>0 and isinstance(s,str) and re.fullmatch(r"(?:[01]\d|2[0-3])h[0-5]\d",s),"Invalid clock")
    return h["day"]*1440+int(s[:2])*60+int(s[3:])
def head_ref(h):
    return {k:h[k] for k in ("episode_id","sequence","day","hour","closure_sha256")}
def closure_check(root,h):
    need(ident(h["episode_id"]),"Invalid episode")
    r=read(root/"canon/episodes"/(h["episode_id"]+".json"))
    need(r["sequence"]==h["sequence"] and digest(r)==h["closure_sha256"] and
         r["metadata"]["day"]==h["day"] and r["metadata"]["hour"]==h["hour"],"Closure mismatch")
    return r
def proof(root,e,cutoff):
    need(ident(e.get("episode")) and integer(e.get("line")) and e["line"]>0
         and isinstance(e.get("anchor"),str) and e["anchor"].strip(),"Missing evidence")
    eid=e["episode"]; r=read(root/"canon/episodes"/(eid+".json"))
    p=root/"episodes"/eid/"draft/narrativa_integral.md"
    need(p.is_file() and not p.is_symlink(),"Missing literal")
    raw=p.read_bytes(); lines=raw.decode().splitlines()
    need(r["episode_id"]==eid and r["sequence"]<=cutoff["sequence"] and
         hashlib.sha256(raw).hexdigest()==r["story_sha256"]==e.get("sha256")
         and e["line"]<=len(lines) and e["anchor"] in lines[e["line"]-1],"Evidence mismatch")
def validate(c,root=None):
    need(c.get("schema")==VERSION and c.get("model_status")=="AUTHOR_APPROVED"
         and isinstance(c.get("approval_ref"),str) and c["approval_ref"].strip(),"Unapproved model")
    h=c["baseline"]; start=clock(h)
    need(integer(h.get("sequence")) and ident(h.get("episode_id")) and
         re.fullmatch(r"[a-f0-9]{64}",h.get("closure_sha256","")),"Invalid baseline")
    need(c.get("transport_mode") in (None,"DEPARTURE_ARRIVAL"),"Invalid transport mode")
    entities=c["entities"]; rules=c["rules"]
    need(isinstance(entities,dict) and entities and isinstance(rules,list),"Invalid model")
    if root is not None:
        need(not c.get("revision_generation"),"Initial config cannot be a later revision")
        closure_check(root,h)
    for e,row in entities.items():
        ms=row["metrics"]; cover=row["coverage"]
        need(ident(e) and isinstance(ms,dict) and ms and set(cover)==DOMAINS and
             all(v in ("MODELED","UNKNOWN","NOT_APPLICABLE") for v in cover.values()),"Invalid entity coverage")
        for name,m in ms.items():
            v=m["value"]
            need(ident(name) and m["domain"] in DOMAINS and (v is None or integer(v)),"Invalid metric")
            if m.get("kind")=="MODEL_COUNTER":
                need(name!="population" and v==0 and isinstance(m.get("unit"),str) and m["unit"].strip(),"Invalid model-only counter origin")
            if v is not None:
                need(isinstance(m.get("evidence"),dict),"Known baseline needs evidence")
                if root is not None:
                    proof(root,m["evidence"],h)
                    if name=="population":
                        ev=m["evidence"]
                        need(ev.get("classification")=="RESIDENT_COUNT" and ev.get("as_of_sequence")==h["sequence"] and
                             not re.search(r"capacidade|planejad|proje[cç]|capacity",ev["anchor"],re.I) and
                             any(x["value"]==v for x in guards.population_candidates([ev["anchor"]])),
                             "Population baseline must be reconciled resident count, not capacity or forecast")
            limits=m.get("limits",[])
            need(isinstance(limits,list) and all(x in ms and x!=name for x in limits),"Unknown capacity")
            if name=="population":
                need(m["domain"]=="demography" and limits,"Population needs capacity limits")
            for x in limits:
                cap=ms[x]["value"]
                need(c.get("revision_generation",0)>0 or v is None or cap is None or v<=cap,"Baseline exceeds capacity")
    graph={}
    for r in rules:
        rid=r.get("id"); kind=r.get("kind")
        need(ident(rid) and rid not in graph and kind in ("birth","death","migration","activity","milestone"),"Invalid rule")
        need(ident(r.get("actor")) and all(isinstance(r.get(k),str) and r[k].strip()
             for k in ("cause","model_ref")),"Missing actor/cause/model")
        need(all(integer(r.get(k)) and r[k]>0 for k in ("period_minutes","first_due","max_runs"))
             and r["first_due"]>start,"Invalid schedule")
        if c.get("require_bound_preparation"):
            need(isinstance(r.get("evidence"),dict),"Production schedule requires source evidence")
            if root is not None: proof(root,r["evidence"],h)
        changes=r["changes"]; need(isinstance(changes,list) and changes,"Empty changes")
        seen=set(); pops=[]
        for x in changes:
            e,m,d=x["entity"],x["metric"],x["delta"]
            need(e in entities and m in entities[e]["metrics"] and type(d) is int and d!=0
                 and (e,m) not in seen,"Invalid/duplicate delta")
            seen.add((e,m))
            if m=="population": pops.append((e,d))
        if kind in ("birth","death"):
            need(len(changes)==len(pops)==1 and (pops[0][1]>0)==(kind=="birth"),"Invalid vital event")
        elif kind=="migration":
            need(len(changes)==len(pops)==2 and pops[0][0]!=pops[1][0] and
                 sum(d for _,d in pops)==0 and isinstance(r.get("route_ref"),str)
                 and r["route_ref"].strip(),"Unbalanced migration or missing route")
        else:
            need(not pops,"Population cannot be assigned by activities")
        if kind=="milestone": need(r["max_runs"]==1,"Milestone repeats")
        deps=r.get("requires",[])
        need(isinstance(deps,list) and all(ident(d) for d in deps),"Invalid dependency")
        thresholds=r.get("requires_runs",{})
        need(isinstance(thresholds,dict) and all(ident(k) and integer(v) and v>0 for k,v in thresholds.items()),
             "Invalid work milestone dependencies")
        graph[rid]=set(deps)|set(thresholds)
    need(all(v<=set(graph) for v in graph.values()),"Missing dependency")
    while graph:
        ready={k for k,v in graph.items() if not v}
        need(ready,"Dependency cycle")
        graph={k:v-ready for k,v in graph.items() if k not in ready}
    guards.validate_rates(c,need)
    return c
def initial(c):
    validate(c)
    from .world_simulation_revisions import population_baselines
    return dict(schema=VERSION,config_sha256=digest(c),head=copy.deepcopy(c["baseline"]),
        clock=clock(c["baseline"]),metrics={e:{m:v["value"] for m,v in x["metrics"].items()}
        for e,x in c["entities"].items()},rules={r["id"]:dict(next_due=r["first_due"],runs=0,blocked=0) for r in c["rules"]},
        **guards.initial_rates(c,clock(c["baseline"])),**transport.initialize(c),
        population_baselines=population_baselines(c),retired_rules=[])
def apply(c,s,r,*,exceptional_death=False):
    if any(s["rules"][d]["runs"]==0 for d in r.get("requires",[])) or any(
            s["rules"][d]["runs"]<n for d,n in r.get("requires_runs",{}).items()): return "DEPENDENCY_PENDING"
    limited=None if exceptional_death else guards.budget(c,s,r)
    if limited: return limited
    candidate=copy.deepcopy(s["metrics"])
    touched=set()
    for x in r["changes"]:
        e,m,d=x["entity"],x["metric"],x["delta"]; old=candidate[e][m]; touched.add(e)
        if old is None: return "UNKNOWN_BASELINE"
        if old+d<0: return "INSUFFICIENT_RESOURCE"
        candidate[e][m]=old+d
    for e in touched:
        for m,row in c["entities"][e]["metrics"].items():
            for lim in row.get("limits",[]):
                v,cap=candidate[e][m],candidate[e][lim]
                if v is None: continue
                if cap is None:
                    if v>s["metrics"][e][m]: return "UNKNOWN_CAPACITY"
                elif v>cap: return "CAPACITY_EXCEEDED"
    if not exceptional_death:guards.budget(c,s,r,consume=True)
    s["metrics"]=candidate
    return "APPLIED"
def advance(c,prior,target,interventions=()):
    need(prior["config_sha256"]==digest(c),"Config migration required")
    start=prior["clock"]; end=clock(target)
    need(end>=start and target["sequence"]==prior["head"]["sequence"]+1,"Non-monotonic clock/sequence")
    s=copy.deepcopy(prior); events=[]; rules={r["id"]:r for r in c["rules"]}
    external=sorted(interventions,key=lambda x:(x["minute"],x["id"]))
    ix=0
    while True:
        due=[(v["next_due"],k) for k,v in s["rules"].items()
             if v["runs"]<rules[k]["max_runs"] and v["next_due"]<=end]
        next_rule=min(due) if due else None
        arrival=transport.due(s)
        if arrival is not None and arrival[0]>end: arrival=None
        intervention=external[ix] if ix<len(external) else None
        if next_rule is None and intervention is None and arrival is None: break
        need(len(events)<200000,"Event budget exceeded; no partial state")
        if intervention is not None and (next_rule is None or intervention["minute"]<=next_rule[0]) and (arrival is None or intervention["minute"]<=arrival[0]):
            r=intervention; t=r["minute"]; ix+=1
            need(start<=t<=end and r["kind"] in ("activity","milestone","birth","death"),"Invalid source intervention")
            if r["kind"] in ("birth","death"):
                need(r.get("population_event_review")=="SOURCE_ONLY_NOT_ALREADY_MODELED" and
                    len(r["changes"])==1 and r["changes"][0]["metric"]=="population" and
                    (r["changes"][0]["delta"]>0)==(r["kind"]=="birth"),"Invalid sourced vital event")
            else:need(all(x["metric"]!="population" for x in r["changes"]),"Invalid population assignment")
            guards.accrue(c,s,t)
            result=apply(c,s,r,exceptional_death=r["kind"]=="death" and r.get("exceptional_death") is True)
            need(result=="APPLIED","Unreconciled source intervention: "+result)
            events.append(dict(id=target["episode_id"]+":"+r["id"],minute=t,rule=None,actor=r["actor"],
                kind=r["kind"],cause=r["cause"],status=result,changes=copy.deepcopy(r["changes"]),
                source=r["source"],origin="SOURCE_BOUND_INTERVENTION"))
        elif arrival is not None and (next_rule is None or arrival[0]<=next_rule[0]):
            t,cid=arrival; need(t>start,"Invalid arrival schedule")
            guards.accrue(c,s,t)
            before=transport.balances(s); event=transport.arrive(c,s,cid,t,apply)
            need(transport.balances(s)==before,"Migration arrival conservation failed")
            events.append(event)
        else:
            t,k=next_rule; need(t>start,"Invalid pending schedule")
            guards.accrue(c,s,t)
            r=rules[k]; v=s["rules"][k]
            if r["kind"]=="migration" and transport.enabled(c):
                before=transport.balances(s)
                result,changes,cohort=transport.depart(c,s,r,t,apply)
                need(transport.balances(s)==before,"Migration departure conservation failed")
                event=dict(id=k+":"+str(t),minute=t,rule=k,actor=r["actor"],kind="migration_departure",
                           cause=r["cause"],status=result,changes=changes,cohort=cohort,origin="MODELED_TRANSPORT")
            else:
                result=apply(c,s,r)
                event=dict(id=k+":"+str(t),minute=t,rule=k,actor=r["actor"],kind=r["kind"],
                           cause=r["cause"],status=result,changes=copy.deepcopy(r["changes"]) if result=="APPLIED" else [],
                           origin="MODELED_SCHEDULE")
            v["runs" if result=="APPLIED" else "blocked"]+=1; v["next_due"]+=r["period_minutes"]
            event["model_ref"]=r["model_ref"]
            if result=="APPLIED" and r.get("deliverable"):event["deliverable"]=r["deliverable"]
            events.append(event)
    guards.accrue(c,s,end)
    s["clock"]=end; s["head"]=copy.deepcopy(target)
    return s,events
def replay(root,head,*,verify_snapshot=True):
    d=root/BASE; c=validate(read(d/"config.json"),root); s=initial(c)
    files=sorted((d/"journal").glob("*.json"))
    for p in files:
        j=read(p); h=j["target"]
        need(p.name==f'{h["sequence"]:09d}.json' and j["previous_sha256"]==digest(s),"Journal chain broken")
        closed=closure_check(root,h)
        prior=s; review,lines=load_review(root,h,closed)
        if c.get("require_bound_preparation"):need(review.get("snapshot_sha256")==digest(prior),"Review snapshot differs from replay")
        ext=source_interventions(c,prior,h,review,lines)
        s,events=advance(c,prior,h,ext)
        from .aurora_simulation import append_event
        events=append_event(prior,h,review,lines,events)
        from .world_simulation_revisions import revise
        c,s,revision=revise(root,c,s,h,review,lines)
        need(j.get("revision")==revision and j["events"]==events and j["state_sha256"]==digest(s),"Replay divergence")
        need(validate_claims(c,prior,s,h,review,lines,events,revision)==j["claim_review_sha256"],"Claim review changed")
    need(s["head"]==head_ref(head),"Stale projection; no invented catch-up")
    snap=d/"snapshot.json"
    if verify_snapshot:
        if snap.exists(): need(read(snap)==s,"Snapshot differs from replay")
        elif files: raise SimulationError("Missing snapshot")
    return c,s
def load_review(root,target,closure):
    config=read(root/BASE/"config.json")
    p=(root/"episodes"/target["episode_id"]/"review/world_simulation.json") if config.get("require_bound_preparation") else (root/BASE/"claims"/(target["episode_id"]+".json"))
    r=read(p)
    need(r.get("source_sha256")==closure["story_sha256"] and
         r.get("review_status")=="REVIEWED_ALL_QUANTITATIVE_WORLD_CLAIMS"
         and isinstance(r.get("claims"),list),"Missing quantitative review")
    literal=root/"episodes"/target["episode_id"]/"draft/narrativa_integral.md"
    need(literal.is_file() and not literal.is_symlink(),"Missing draft")
    raw=literal.read_bytes(); lines=raw.decode().splitlines()
    need(hashlib.sha256(raw).hexdigest()==closure["story_sha256"],"Draft source changed")
    if config.get("require_bound_preparation"):
        prep=read(root/"preparations"/(target["episode_id"]+".json"))
        manifest=read(root/"episodes"/target["episode_id"]/"draft/manifesto_imutavel.json")
        copy_prep=dict(prep); seal=copy_prep.pop("preparation_sha256",None)
        need(seal==digest(copy_prep) and prep.get("delivery_id")==target["episode_id"] and
             manifest.get("world_simulation_review_sha256")==digest(r) and
             r.get("snapshot_sha256")==prep.get("world_simulation",{}).get("snapshot_sha256"),"Review not sealed and bound to preparation")
    from .aurora_simulation import closed_binding
    closed_binding(root,target,closure,r)
    return r,lines
def anchor_ok(lines,i,a):
    return integer(i) and 0<i<=len(lines) and isinstance(a,str) and bool(a.strip()) and a in lines[i-1]
def source_interventions(c,prior,target,review,lines):
    ext=review.get("interventions",[]); need(isinstance(ext,list),"Invalid source interventions")
    seen=set()
    for r in ext:
        rid=r.get("id")
        need(ident(rid) and rid not in seen and ident(r.get("actor")) and
             r.get("kind") in ("activity","milestone","birth","death") and r.get("review_status")=="SOURCE_BOUND_CAUSAL_CHANGE",
             "Invalid or duplicate intervention")
        seen.add(rid)
        need(integer(r.get("minute")) and prior["clock"]<=r["minute"]<=clock(target) and
             isinstance(r.get("cause"),str) and r["cause"].strip(),"Invalid intervention clock or cause")
        source=r.get("source",{})
        need(source.get("sha256")==review["source_sha256"] and
             anchor_ok(lines,source.get("line"),source.get("anchor")) and
             anchor_ok(lines,source.get("cause_line"),source.get("cause_anchor")),"Intervention source/cause mismatch")
        changes=r.get("changes"); need(isinstance(changes,list) and changes and not r.get("requires") and not r.get("requires_runs"),"Invalid intervention changes")
        keys=set()
        for x in changes:
            e,m,d=x.get("entity"),x.get("metric"),x.get("delta")
            need(e in prior["metrics"] and m in prior["metrics"][e] and
                 type(d) is int and d!=0 and (e,m) not in keys,"Invalid intervention delta")
            keys.add((e,m))
        if r["kind"] in ("birth","death"):
            x=changes[0];d=x["delta"]
            need(len(changes)==1 and x["metric"]=="population" and (d>0)==(r["kind"]=="birth") and
                 r.get("population_event_review")=="SOURCE_ONLY_NOT_ALREADY_MODELED" and
                 guards.quantity_present(source["anchor"],abs(d)) and
                 re.search(r"nasc|birth" if r["kind"]=="birth" else r"mort|falec|death|morrer|casualt",source["anchor"]+" "+source["cause_anchor"],re.I),
                 "Vital event requires distinct source-bound quantity and cause")
            need(not r.get("exceptional_death") or (r["kind"]=="death" and
                isinstance(r.get("exception_reason"),str) and r["exception_reason"].strip()),"Invalid exceptional vital event")
        else:need(all(x["metric"]!="population" for x in changes),"Unsupported intervention; population must use vital flows or transport")
    return ext
def validate_claims(c,prior,state,target,review,lines,events,revision=None):
    for x in review["claims"]:
        i=x["line"]; a=x["anchor"]; e=x["entity"]; m=x["metric"]
        need(anchor_ok(lines,i,a),"Claim anchor mismatch")
        at=x.get("minute",clock(target))
        need(integer(at) and prior["clock"]<=at<=clock(target),"Claim time outside episode")
        need(e in state["metrics"] and m in state["metrics"][e] and integer(x["value"]),"Unknown claim metric/value")
        if x.get("claim_type")=="CAPACITY":
            pop=c["entities"][e]["metrics"].get("population",{})
            need(m!="population" and m in pop.get("limits",[]),"Capacity is not resident population")
        value=prior["metrics"].get(e,{}).get(m)
        if value is None and revision is not None and at==clock(target):
            values=[x["value"] for x in revision["observations"] if (x["entity"],x["metric"])==(e,m)]
            if values:
                need(values[0]==x["value"],"First observation conflicts with claim")
                continue
        if value is not None:
            value+=sum(d["delta"] for event in events if event["minute"]<=at and event["status"]=="APPLIED"
                       for d in event["changes"] if d["entity"]==e and d["metric"]==m)
        need(value==x["value"],"Claim conflicts with projected state at observation time")
    guards.check_population_review(lines,review,need)
    return digest(review)
def prepare_close(root,head,new_head,closure):
    d=root/BASE
    if not (d/"config.json").exists():
        need(not (d/"snapshot.json").exists() and not (d/"journal").exists(),"Config removed")
        from .world_simulation_lifecycle import prepare_bootstrap
        return prepare_bootstrap(root,head,new_head,closure)
    c,s=replay(root,head); h=head_ref(new_head)
    packet,lines=load_review(root,h,closure)
    if c.get("require_bound_preparation"):need(packet.get("snapshot_sha256")==digest(s),"Review snapshot differs from current state")
    ext=source_interventions(c,s,h,packet,lines)
    nxt,events=advance(c,s,h,ext)
    from .aurora_simulation import append_event
    events=append_event(s,h,packet,lines,events)
    from .world_simulation_revisions import revise
    c,nxt,revision=revise(root,c,nxt,h,packet,lines)
    review=validate_claims(c,s,nxt,h,packet,lines,events,revision)
    entry=dict(schema=VERSION,target=h,previous_sha256=digest(s),events=events,state_sha256=digest(nxt),claim_review_sha256=review,revision=revision)
    p=d/"journal"/f'{h["sequence"]:09d}.json'; need(not p.exists(),"Duplicate closure")
    return p,entry,d/"snapshot.json",nxt
def persist(prepared):
    if prepared is None: return "NOT_CONFIGURED"
    if isinstance(prepared,dict) and prepared.get("bootstrap"):
        from .world_simulation_lifecycle import persist_bootstrap
        return persist_bootstrap(prepared)
    p,j,snap,s=prepared; p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(canonical(j)); snap.write_bytes(canonical(s))
    return "SIMULATED"
def query(root,entity=None):
    h=read(root/"canon/HEAD.json")
    if not (root/BASE/"config.json").exists():
        need(not (root/BASE/"snapshot.json").exists() and not (root/BASE/"journal").exists(),"Config removed")
        from .world_simulation_lifecycle import pending_query
        pending=pending_query(root,h,entity)
        return pending if pending is not None else dict(status="NOT_CONFIGURED",head=head_ref(h),metrics=None)
    c,s=replay(root,h)
    need(entity is None or entity in s["metrics"],"Unknown entity")
    return dict(status="MODEL_PROJECTION",head=s["head"],clock=s["clock"],
        metrics=s["metrics"] if entity is None else s["metrics"][entity],
        coverage={e:x["coverage"] for e,x in c["entities"].items() if entity is None or e==entity},
        in_transit=s.get("transit",{}),model_sha256=s["config_sha256"],baseline_sources={e:{m:v.get("evidence") for m,v in x["metrics"].items()} for e,x in c["entities"].items() if entity is None or e==entity},note="Modeled state, not independently measured census; null is unknown.")
def census(root,entity):
    q=query(root,entity)
    if q["status"]!="MODEL_PROJECTION": return q
    c,s=replay(root,read(root/"canon/HEAD.json"))
    need("population" in s["metrics"][entity],"Entity has no population metric")
    baseline_record=s["population_baselines"][entity]
    baseline=baseline_record["value"]
    flows={"births":0,"deaths":0,"immigration":0,"emigration":0}
    entries=[read(p) for p in sorted((root/BASE/"journal").glob("*.json"))]
    for entry in entries:
        if entry["target"]["sequence"]<=baseline_record["head"]["sequence"]:continue
        for ev in entry["events"]:
            if ev["status"]!="APPLIED": continue
            for x in ev["changes"]:
                if x["entity"]!=entity or x["metric"]!="population": continue
                d=x["delta"]; k=ev["kind"]
                name="births" if k=="birth" else "deaths" if k=="death" else "immigration" if d>0 else "emigration"
                flows[name]+=abs(d)
    current=s["metrics"][entity]["population"]
    if baseline is not None:
        need(current==baseline+flows["births"]-flows["deaths"]+flows["immigration"]-flows["emigration"],"Population balance mismatch")
    limits=c["entities"][entity]["metrics"]["population"]["limits"]
    result=dict(status="UNKNOWN_BASELINE" if baseline is None else "MODEL_PROJECTION",
        entity=entity,head=s["head"],baseline_head=baseline_record["head"],baseline_population=baseline,
        population=current,recorded_model_flows=flows if baseline is not None else None,
        incoming_in_transit=sum(r["people"] for r in s.get("transit",{}).values() if r["destination"]==entity),
        outgoing_in_transit=sum(r["people"] for r in s.get("transit",{}).values() if r["origin"]==entity),
        capacity={k:s["metrics"][entity][k] for k in limits},model_sha256=s["config_sha256"],
        baseline_evidence=baseline_record["evidence"],
        note="Model flows since baseline, not independently measured vital statistics.")
    from .aurora_census import observations
    aurora=observations(entries,entity)
    if aurora is not None:result["aurora_historical_observations"]=aurora
    return result

def verify_state(root,head):
    if not (root/BASE/"config.json").exists():
        return {"status":query(root)["status"]}
    c,s=replay(root,head)
    return {"status":"VERIFIED_REPLAY","sequence":s["head"]["sequence"],
            "snapshot_sha256":digest(s),"config_sha256":digest(c),"entities":len(c["entities"])}

def restore_snapshot(root,head):
    if not (root/BASE/"config.json").exists():return verify_state(root,head)
    c,s=replay(root,head,verify_snapshot=False)
    path=root/BASE/"snapshot.json"
    need(not path.is_symlink(),"Unsafe snapshot")
    path.write_bytes(canonical(s))
    return verify_state(root,head)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--archive-root",type=Path,required=True)
    sub=p.add_subparsers(dest="action",required=True)
    q=sub.add_parser("query"); q.add_argument("--entity")
    sub.add_parser("verify")
    q=sub.add_parser("census"); q.add_argument("--entity",required=True)
    q=sub.add_parser("population-review"); q.add_argument("--literal",type=Path,required=True)
    q=sub.add_parser("preview"); q.add_argument("--day",type=int,required=True); q.add_argument("--hour",required=True)
    a=p.parse_args(argv); root=a.archive_root
    if a.action=="query": result=query(root,a.entity)
    elif a.action=="census": result=census(root,a.entity)
    elif a.action=="verify":result=verify_state(root,read(root/"canon/HEAD.json"))
    elif a.action=="population-review": result={"status":"CANDIDATES_NOT_FACTS","candidates":guards.population_candidates(a.literal.read_text(encoding="utf-8").splitlines())}
    else:
        h=read(root/"canon/HEAD.json"); c,s=replay(root,h)
        target=dict(head_ref(h),sequence=h["sequence"]+1,day=a.day,hour=a.hour)
        projected,events=advance(c,s,target)
        result=dict(status="NON_CANONICAL_PREVIEW",metrics=projected["metrics"],events=events)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
