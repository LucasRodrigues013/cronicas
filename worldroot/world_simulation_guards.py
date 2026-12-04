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
SPELLED = {"um":1,"uma":1,"dois":2,"duas":2,"três":3,"tres":3,"quatro":4,"cinco":5,"seis":6,"sete":7,"oito":8,"nove":9,"dez":10,"onze":11,"doze":12,"treze":13,"catorze":14,"quatorze":14,"quinze":15,"dezesseis":16,"dezassete":17,"dezessete":17,"dezoito":18,"dezenove":19,"vinte":20,"trinta":30,"quarenta":40,"cinquenta":50,"sessenta":60,"setenta":70,"oitenta":80,"noventa":90,"cem":100,"cento":100,"duzentos":200,"duzentas":200,"trezentos":300,"trezentas":300,"quatrocentos":400,"quinhentos":500,"seiscentos":600,"setecentos":700,"oitocentos":800,"novecentos":900}
SCALE_WORDS={"mil":1000,"milhão":1000000,"milhoes":1000000,"milhões":1000000,"milhao":1000000,"bilhão":1000000000,"bilhões":1000000000,"bilhao":1000000000,"bilhoes":1000000000}
WORD_NUM=r"(?:(?:"+"|".join(SPELLED)+r"|e|"+ "|".join(SCALE_WORDS)+r")\b[ \t]*){1,16}"
WORD_NEAR=re.compile(r"(?:"+TERMS+r"[^\n.!?;]{0,40}?\b(?P<after>"+WORD_NUM+r")|(?P<before>"+WORD_NUM+r")(?:(?:de|novos?|permanentes?)\s+){0,3}"+TERMS+r")",re.I)
def spelled_number(value):
    words=value.strip().lower().split()
    # Restrict spelled-number recognition to actual population scales. Small
    # conversational counts remain the ordinary editorial review's responsibility.
    if not any(x in SCALE_WORDS for x in words) or (not any(x in SPELLED for x in words) and words!=["mil"]):return None
    total=0; group=0; last_scale=10**12
    for x in words:
        if x=="e":continue
        if x in SPELLED:group+=SPELLED[x]
        elif x in SCALE_WORDS:
            scale=SCALE_WORDS[x]
            if scale>=last_scale:return None
            total+=(group or 1)*scale;group=0;last_scale=scale
        else:return None
    return total+group
def quantity_present(anchor,value):
    return any(parse_number(m.group(0))==value for m in re.finditer(NUMBER,anchor,re.I)) or any(
        spelled_number(m.group(0))==value for m in re.finditer(r"\b"+WORD_NUM,anchor,re.I))
def population_candidates(lines, *, aurora_grammar=False):
    # New Aurora grammar is scoped to the new sealed review; replay of older
    # immutable reviews retains its historical lexical coverage rules.
    # Match population nouns as words, not prefixes of unrelated adjectives
    # (e.g. "criações pessoais intermediárias identificadas 12").
    bounded=r"\b"+TERMS+r"\b"
    near=re.compile(NEAR.pattern.replace(TERMS,bounded),re.I) if aurora_grammar else NEAR
    word_near=re.compile(WORD_NEAR.pattern.replace("novos?","nov[oa]s?").replace(TERMS,bounded),re.I) if aurora_grammar else WORD_NEAR
    out=[]
    for i,line in enumerate(lines,1):
        for m in near.finditer(line):
            number=m.group("after") or m.group("before")
            val=parse_number(number)
            if val is not None: out.append({"line":i,"value":val,"match":m.group(0)})
        for m in word_near.finditer(line):
            group="after" if m.group("after") is not None else "before"
            if re.search(r"\d[ \t]*$",line[:m.start(group)]):continue
            val=spelled_number(m.group(group))
            item={"line":i,"value":val,"match":m.group(0)}
            if val is not None and not any(x["line"]==i and x["value"]==val for x in out):out.append(item)
    return out
def exclusion_supported(candidate,exclusion,lines):
    kind=exclusion.get("classification")
    i=candidate["line"]; context=lines[i-1]
    extra=exclusion.get("context")
    if isinstance(extra,dict):
        line=extra.get("line");anchor=extra.get("anchor")
        if type(line) is int and 1<=line<=len(lines) and abs(line-i)<=3 and isinstance(anchor,str) and anchor.strip() and anchor in lines[line-1]:
            context+=" "+anchor
    patterns={
        "HISTORICAL":r"\b(?:dia\s+\d+|d\d{1,4}|anterior|antigamente|havia|passado|naquela época|históric)\b",
        "HYPOTHETICAL":r"hip[oó]t|meta|futur|imagina|poderia|poss[ií]vel|proje[cç]|pretend|sonh|um dia|talvez|não tinha|não havia|não representa|não é",
        "ESTIMATE":r"estim|aproximad|cerca de|talvez|entre|intervalo|proje[cç]",
        "NOT_POPULATION":r"visitantes|passageiros|turistas|soldados|trabalhadores|viajantes|pacientes|estudantes|participantes|transport|grupo|equipe|delegação|caravana|público|feridos|refugiados|capacidade"
    }
    if kind not in patterns:return False
    if kind=="NOT_POPULATION" and re.search(r"\b(?:popula[cç][aã]o|habitantes?|residentes?|moradores?)\b",context,re.I):
        return False
    return bool(re.search(patterns[kind],context,re.I))
def check_population_review(lines,review,need):
    """Lexical coverage floor, not semantic completeness or autonomous fact extraction."""
    claims=review["claims"]; exclusions=review.get("population_non_state_mentions",[])
    need(isinstance(exclusions,list),"Invalid non-state review")
    for x in population_candidates(lines,aurora_grammar=any(k in review for k in ("genesis_manifestation","aurora_welcome","aurora_residence"))):
        matches=[c for c in claims if c.get("line")==x["line"] and c.get("value")==x["value"]
                 and (c.get("metric")=="population" or c.get("claim_type")=="CAPACITY")]
        skip=[c for c in exclusions if c.get("line")==x["line"] and c.get("value")==x["value"]
              and c.get("match")==x["match"] and c.get("classification") in ("HISTORICAL","HYPOTHETICAL","ESTIMATE","NOT_POPULATION")
              and isinstance(c.get("reason"),str) and c["reason"].strip() and exclusion_supported(x,c,lines)]
        from .aurora_simulation import origin_exclusion
        origins=[c for c in exclusions if c.get("line")==x["line"] and c.get("value")==x["value"]
                 and c.get("match")==x["match"] and c.get("classification")=="GENESIS_ORIGIN"
                 and isinstance(c.get("reason"),str) and c["reason"].strip()
                 and origin_exclusion(x,c,lines,review)]
        from .aurora_welcome import non_population_exclusion
        welcome=[c for c in exclusions if c.get("line")==x["line"] and c.get("value")==x["value"]
                 and c.get("match")==x["match"] and isinstance(c.get("reason"),str) and c["reason"].strip()
                 and non_population_exclusion(x,c,lines,review)]
        from .aurora_residence import exclusion as residence_exclusion
        residence=[c for c in exclusions if c.get("line")==x["line"] and c.get("value")==x["value"]
                   and c.get("match")==x["match"] and isinstance(c.get("reason"),str) and c["reason"].strip()
                   and residence_exclusion(x,c,lines,review)]
        need(bool(matches or skip or origins or welcome or residence),"Unreviewed numeric population mention at line "+str(x["line"]))
