"""Two-phase population conservation: departure, transit, arrival/holding."""
import copy
from . import world_simulation_guards as g

def enabled(c): return c.get("transport_mode")=="DEPARTURE_ARRIVAL"
def initialize(c): return {"transit":{}} if enabled(c) else {}
def due(s):
    return min(((r["next_due"],k) for k,r in s.get("transit",{}).items()),default=None)
def reserved(s,entity):
    return sum(r["people"] for r in s.get("transit",{}).values() if r["destination"]==entity)
def check_destination(c,s,dest,people):
    row=s["metrics"][dest]; pop=row["population"]
    if pop is None:return "UNKNOWN_BASELINE"
    for k in c["entities"][dest]["metrics"]["population"]["limits"]:
        cap=row[k]
        if cap is None:return "UNKNOWN_CAPACITY"
        if pop+reserved(s,dest)+people>cap:return "CAPACITY_EXCEEDED"
    return None
def depart(c,s,r,t,apply):
    if any(s["rules"][d]["runs"]==0 for d in r.get("requires",[])) or any(s["rules"][d]["runs"]<n for d,n in r.get("requires_runs",{}).items()):return "DEPENDENCY_PENDING",[],None
    src=next(x for x in r["changes"] if x["delta"]<0)
    dst=next(x for x in r["changes"] if x["delta"]>0)
    route=c["migration_routes"][r["route_ref"]]
    limited=g.budget(c,s,r) or check_destination(c,s,dst["entity"],dst["delta"])
    if limited:return limited,[],None
    result=apply(c,s,dict(kind="activity",changes=[src]))
    if result!="APPLIED":return result,[],None
    g.budget(c,s,r,consume=True)
    cid=r["id"]+":"+str(t)
    if cid in s["transit"]:raise ValueError("Duplicate departure")
    cohort=dict(id=cid,origin=src["entity"],destination=dst["entity"],people=dst["delta"],
                departure=t,earliest_arrival=t+route["travel_minutes"],next_due=t+route["travel_minutes"],
                route_ref=r["route_ref"],actor=r["actor"],cause=r["cause"],status="IN_TRANSIT")
    s["transit"][cid]=cohort
    return "APPLIED",[copy.deepcopy(src)],copy.deepcopy(cohort)
def arrive(c,s,cid,t,apply):
    cohort=s["transit"][cid]
    if t<cohort["earliest_arrival"]:raise ValueError("Premature arrival")
    change=dict(entity=cohort["destination"],metric="population",delta=cohort["people"])
    result=apply(c,s,dict(kind="activity",changes=[change]))
    if result=="APPLIED":
        del s["transit"][cid]
    else:
        # A changed destination cannot erase people: remain in a documented
        # holding state until capacity/resources can be restored or revised.
        cohort["status"]="HOLDING";cohort["next_due"]=t+60
    return dict(id=cid+":arrival:"+str(t),minute=t,rule=None,actor=cohort["actor"],
        kind="migration_arrival",cause=cohort["cause"],status=result,
        changes=[change] if result=="APPLIED" else [],origin="MODELED_TRANSPORT",
        cohort=copy.deepcopy(cohort))
def balances(s):
    return sum(v["population"] for v in s["metrics"].values() if v.get("population") is not None)+sum(x["people"] for x in s.get("transit",{}).values())
