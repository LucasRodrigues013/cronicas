"""Calibrated demographic limits and quantitative prose review helpers.
Rates are author-approved modeling assumptions, never historical census evidence.
All arithmetic uses integer credits; partitioning a turn cannot mint capacity.
"""
import re
from decimal import Decimal, InvalidOperation
DAY=1440
VITAL_DENOM=1_000_000*DAY
TERMS=r"(?:popula(?:ç|c)[aã]o|habitantes?|residentes?|moradores?|pessoas?|population|residents?)"
NUMBER=r"\d+(?:[.,]\d+)*(?:\s+(?:milh(?:ão|ões|ao|oes)|bilh(?:ão|ões|ao|oes)|mil))?"
NEAR=re.compile(r"(?:"+TERMS+r"[^\n.!?;]{0,65}?(?P<after>"+NUMBER+r")|(?P<before>"+NUMBER+r")[^\n.!?;]{0,25}?"+TERMS+r")",re.I)
def positive(x): return type(x) is int and x>0
def validate_rates(c,need):
    entities=c["entities"]; policies=c.get("demography_policy",{}); routes=c.get("migration_routes",{})
    pop_entities={e for e,r in entities.items() if "population" in r["metrics"]}
    need(isinstance(policies,dict) and set(policies)==pop_entities and isinstance(routes,dict),"Explicit calibrated demographic policy required")
    for e,p in policies.items():
        need(isinstance(p.get("model_ref"),str) and p["model_ref"].strip(),"Demographic assumptions need model reference")
        for k in ("birth","death"):
            v=p.get(k,{})
            need(type(v.get("per_million_per_day")) is int and v["per_million_per_day"]>=0
                 and positive(v.get("max_burst")),"Invalid vital-rate bound")
    for key,r in routes.items():
        need(isinstance(key,str) and key and r.get("origin") in pop_entities and r.get("destination") in pop_entities
             and r["origin"]!=r["destination"] and all(positive(r.get(k)) for k in ("travel_minutes","max_group","max_people_per_day"))
             and isinstance(r.get("model_ref"),str) and r["model_ref"].strip(),"Invalid migration route calibration")
    for rule in c["rules"]:
        kind=rule["kind"]
        if kind in ("birth","death"):
            change=rule["changes"][0]; p=policies[change["entity"]][kind]
            need(abs(change["delta"])<=p["max_burst"],"Vital event exceeds approved burst bound")
        elif kind=="migration":
            src=next(x for x in rule["changes"] if x["delta"]<0)
            dst=next(x for x in rule["changes"] if x["delta"]>0)
            route=routes.get(rule["route_ref"],{})
            need(route.get("origin")==src["entity"] and route.get("destination")==dst["entity"]
                 and dst["delta"]<=route.get("max_group",0),"Migration exceeds route or cohort bound")
            from .world_simulation import clock
            if c.get("transport_mode")!="DEPARTURE_ARRIVAL":
                need(rule["first_due"]>=clock(c["baseline"])+route["travel_minutes"],"Migration completes before feasible travel time")
def initial_rates(c,start):
    return {"rate_clock":start,
            "vital_credit":{e:{"birth":0,"death":0} for e in c.get("demography_policy",{})},
            "route_credit":{k:r["max_group"]*DAY for k,r in c.get("migration_routes",{}).items()}}
def accrue(c,s,t):
    elapsed=t-s["rate_clock"]
    if elapsed<0: raise ValueError("Rate clock reversed")
    for e,p in c.get("demography_policy",{}).items():
        pop=s["metrics"][e]["population"]
        if pop is None: continue
        for kind in ("birth","death"):
            v=p[kind]; old=s["vital_credit"][e][kind]
            s["vital_credit"][e][kind]=min(v["max_burst"]*VITAL_DENOM,old+pop*v["per_million_per_day"]*elapsed)
    for k,r in c.get("migration_routes",{}).items():
        s["route_credit"][k]=min(r["max_group"]*DAY,s["route_credit"][k]+r["max_people_per_day"]*elapsed)
    s["rate_clock"]=t
def budget(c,s,r,consume=False):
    kind=r["kind"]
    if kind in ("birth","death"):
        x=r["changes"][0]; e=x["entity"]; cost=abs(x["delta"])*VITAL_DENOM
        if s["vital_credit"][e][kind]<cost: return "VITAL_RATE_LIMIT"
        if consume: s["vital_credit"][e][kind]-=cost
    elif kind=="migration":
        k=r["route_ref"]; cost=abs(r["changes"][0]["delta"])*DAY
        if s["route_credit"][k]<cost: return "ROUTE_RATE_LIMIT"
        if consume: s["route_credit"][k]-=cost
    return None
def parse_number(text):
    s=text.strip().lower().split(); raw=s[0]; scale=1
    if len(s)>1:
        scale=1_000 if s[1]=="mil" else 1_000_000_000 if s[1].startswith("bilh") else 1_000_000
    # Portuguese grouping and decimal comma. English commas followed by
    # groups of three also work for integer counts without scale.
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+",raw):
        raw=raw.replace(".","").replace(",","")
    elif "," in raw: raw=raw.replace(".","").replace(",",".")
    try:
        n=Decimal(raw)*scale
        return int(n) if n>=0 and n==n.to_integral_value() else None
    except InvalidOperation: return None
def population_candidates(lines):
    out=[]
    for i,line in enumerate(lines,1):
        for m in NEAR.finditer(line):
            number=m.group("after") or m.group("before")
            val=parse_number(number)
            if val is not None: out.append({"line":i,"value":val,"match":m.group(0)})
    return out
def check_population_review(lines,review,need):
    """Lexical coverage floor, not semantic completeness or autonomous fact extraction."""
    claims=review["claims"]; exclusions=review.get("population_non_state_mentions",[])
    need(isinstance(exclusions,list),"Invalid non-state review")
    for x in population_candidates(lines):
        matches=[c for c in claims if c.get("line")==x["line"] and c.get("value")==x["value"]
                 and (c.get("metric")=="population" or c.get("claim_type")=="CAPACITY")]
        skip=[c for c in exclusions if c.get("line")==x["line"] and c.get("value")==x["value"]
              and c.get("match")==x["match"] and c.get("classification") in ("HISTORICAL","HYPOTHETICAL","ESTIMATE","NOT_POPULATION")
              and isinstance(c.get("reason"),str) and c["reason"].strip()]
        need(bool(matches or skip),"Unreviewed numeric population mention at line "+str(x["line"]))
