"""Replayable model changes and first observations, never numeric overwrites.
Changes apply at canonical turn boundaries. Model changes require a separate
author approval bound to the exact proposal; first observations require source.
"""
import copy, re
from . import world_simulation as w

def population_baselines(c):
    return {e:{"value":m["value"],"head":copy.deepcopy(c["baseline"]),"evidence":m.get("evidence")}
            for e,row in c["entities"].items() if (m:=row["metrics"].get("population")) is not None}

def check_source(review,lines,source):
    w.need(isinstance(source,dict) and source.get("sha256")==review["source_sha256"]
        and w.anchor_ok(lines,source.get("line"),source.get("anchor"))
        and w.anchor_ok(lines,source.get("cause_line"),source.get("cause_anchor")),"Revision source mismatch")

def observed(root,c,s,target,review,lines):
    """Resolve an unknown metric at the boundary; cannot overwrite known state."""
    observations=review.get("first_observations",[])
    w.need(isinstance(observations,list),"Invalid first observations")
    applied=[]; seen=set()
    for x in sorted(observations,key=lambda item:item.get("metric")=="population"):
        e,m,value=x.get("entity"),x.get("metric"),x.get("value")
        w.need(e in s["metrics"] and m in s["metrics"][e] and (e,m) not in seen
            and s["metrics"][e][m] is None and w.integer(value),"First observation must resolve a unique unknown metric")
        seen.add((e,m)); source=x.get("source");check_source(review,lines,source)
        w.need(x.get("review_status")=="SOURCE_BOUND_MEASURED_OBSERVATION" and x.get("minute")==w.clock(target),
            "First observation requires actual end-of-episode measurement")
        if m=="population":
            w.need(x.get("classification")=="RESIDENT_COUNT" and x.get("scope")=="PERMANENT_RESIDENTS"
                and re.search(r"censo|recenseamento|cadastro|contagem|census|enumeration",source["cause_anchor"],re.I)
                and not re.search(r"capacidade|planejad|proje[cç]|capacity|estim|futur|meta",source["anchor"],re.I)
                and any(a["value"]==value for a in w.guards.population_candidates([source["anchor"]])),
                "Census needs actual resident count, not forecast/capacity")
            if c.get("require_bound_preparation"):
                limits=c["entities"][e]["metrics"][m]["limits"]
                w.need(all(s["metrics"][e][k] is not None and value<=s["metrics"][e][k] for k in limits),
                    "First census requires measured housing and service capacity")
                parts=x.get("components",[])
                w.need(isinstance(parts,list) and len(parts)>=c["entities"][e].get("min_census_components",2),
                    "First census needs independently evidenced sector subtotals")
                ids=set();anchors=set();total=0
                for part in parts:
                    sid=part.get("sector");count=part.get("value");src=part.get("source")
                    check_source(review,lines,src)
                    akey=(src["line"],src["anchor"])
                    w.need(w.ident(sid) and sid not in ids and akey not in anchors and w.integer(count)
                        and w.guards.quantity_present(src["anchor"],count),"Invalid/duplicate sector observation")
                    ids.add(sid);anchors.add(akey);total+=count
                w.need(total==value,"Sector census does not reconcile")
                rec=x.get("historical_reconciliation",{})
                w.need(rec.get("status") in ("FLOW_RECONCILED","HISTORICAL_GAP_EXPLICIT")
                    and isinstance(rec.get("reason"),str) and rec["reason"].strip(),
                    "Historical population discrepancy requires explicit reconciliation or documented gap")
        else:
            w.need(x.get("classification")=="MEASURED_VALUE" and w.guards.quantity_present(source["anchor"],value),
                "Non-population observation requires measured quantity")
        evidence={"episode":target["episode_id"],"line":source["line"],"anchor":source["anchor"],
                  "sha256":review["source_sha256"],"classification":x["classification"],"as_of_sequence":target["sequence"]}
        s["metrics"][e][m]=value
        # Configuration definitions record the original observed number and
        # provenance. Subsequent updates are exclusively journal deltas.
        c["entities"][e]["metrics"][m].update(value=value,evidence=evidence,kind="MEASURED_OBSERVATION")
        if m=="population":
            s["population_baselines"][e]={"value":value,"head":copy.deepcopy(target),"evidence":evidence}
        applied.append(dict(entity=e,metric=m,value=value,source=source))
    return applied

def approved_model_change(root,c,s,target,review,lines):
    change=review.get("model_revision")
    if change is None:return None
    w.need(isinstance(change,dict) and change.get("schema")=="worldroot-model-revision-v1"
           and change.get("previous_config_sha256")==s["config_sha256"],"Model revision is stale")
    approval=w.read(root/"ops/world_simulation_approvals"/(target["episode_id"]+".json"))
    w.need(approval.get("author_source")=="USER_MESSAGE" and approval.get("episode_id")==target["episode_id"]
        and approval.get("proposal_sha256")==w.digest(change) and
        isinstance(approval.get("literal_user_approval"),str) and approval["literal_user_approval"].strip(),
        "Separate exact author approval required for rule/model revisions")
    w.need(set(change)<= {"schema","previous_config_sha256","reason","source","retire_rules",
           "new_rules","demography_policy","migration_routes","new_entities","new_metrics"},"Unsupported model revision operation")
    w.need(isinstance(change.get("reason"),str) and change["reason"].strip(),"Revision reason required")
    check_source(review,lines,change.get("source"))
    for e,row in change.get("new_entities",{}).items():
        w.need(w.ident(e) and e not in c["entities"] and isinstance(row,dict),"Entity already exists or invalid")
        for m,v in row["metrics"].items():
            w.need(v["value"] is None or (v.get("kind")=="MODEL_COUNTER" and v["value"]==0 and m!="population"),
                "New entity starts unknown or model counter, not invented census")
            if v["value"]==0:
                v=copy.deepcopy(v)
                check_source(review,lines,v["evidence"])
        c["entities"][e]=copy.deepcopy(row);s["metrics"][e]={m:v["value"] for m,v in row["metrics"].items()}
        if "population" in row["metrics"]:s["population_baselines"][e]={"value":None,"head":copy.deepcopy(target),"evidence":None}
    for e,metrics in change.get("new_metrics",{}).items():
        w.need(e in c["entities"] and isinstance(metrics,dict),"Unknown entity for new metric")
        for m,v in metrics.items():
            w.need(w.ident(m) and m not in s["metrics"][e] and m!="population" and
                (v["value"] is None or (v.get("kind")=="MODEL_COUNTER" and v["value"]==0)),
                "New metric must be unknown or model counter")
            if v["value"]==0:check_source(review,lines,v["evidence"])
            c["entities"][e]["metrics"][m]=copy.deepcopy(v);s["metrics"][e][m]=v["value"]
    retired=change.get("retire_rules",[])
    w.need(isinstance(retired,list) and len(retired)==len(set(retired)) and set(retired)<=set(s["rules"]),"Unknown rule retirement")
    c["rules"]=[r for r in c["rules"] if r["id"] not in retired]
    for rid in retired:del s["rules"][rid]
    s["retired_rules"]=sorted(set(s.get("retired_rules",[]))|set(retired))
    for r0 in change.get("new_rules",[]):
        r=copy.deepcopy(r0)
        w.need(w.ident(r.get("id")) and r["id"] not in s["rules"] and r["id"] not in s["retired_rules"],
            "New rule must have a distinct versioned ID")
        check_source(review,lines,r["evidence"])
        first=r.pop("first_after_minutes")
        w.need(w.integer(first) and first>0,"New rule starts after revision")
        r["first_due"]=w.clock(target)+first
        c["rules"].append(r);s["rules"][r["id"]]={"next_due":r["first_due"],"runs":0,"blocked":0}
    old_routes=c["migration_routes"];new_routes=change.get("migration_routes",old_routes)
    for cohort in s.get("transit",{}).values():
        k=cohort["route_ref"];w.need(k in new_routes and new_routes[k]==old_routes[k],"Cannot change route with people in transit")
    c["migration_routes"]=copy.deepcopy(new_routes)
    c["demography_policy"]=copy.deepcopy(change.get("demography_policy",c["demography_policy"]))
    s["route_credit"]={k:min(s["route_credit"].get(k,0),r["max_group"]*w.guards.DAY)
        for k,r in c["migration_routes"].items()}
    s["vital_credit"]={e:{k:min(s["vital_credit"].get(e,{}).get(k,0),
          p[k]["max_burst"]*w.guards.VITAL_DENOM) for k in ("birth","death")}
          for e,p in c["demography_policy"].items()}
    return {"proposal_sha256":w.digest(change),"approval_sha256":w.digest(approval)}

def revise(root,c,state,target,review,lines):
    c=copy.deepcopy(c);s=copy.deepcopy(state)
    s.setdefault("population_baselines",population_baselines(c))
    obs=observed(root,c,s,target,review,lines)
    change=approved_model_change(root,c,s,target,review,lines)
    if not obs and change is None:return c,s,None
    c["revision_generation"]=c.get("revision_generation",0)+1
    w.validate(c)
    for e,row in c["entities"].items():
        for m,v in row["metrics"].items():
            current=s["metrics"][e][m]
            for cap in v.get("limits",[]):
                cv=s["metrics"][e][cap]
                w.need(current is None or cv is None or current<=cv,"Revision exceeds current service capacity")
    s["config_sha256"]=w.digest(c)
    return c,s,{"observations":obs,"model_change":change,"config_sha256":s["config_sha256"]}
