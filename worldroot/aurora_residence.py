"""Source-bound D598 residence decisions, distinct from population or service.
A recorded aggregate does not identify its unnamed members or prove occupancy.
Only the two explicitly identified decisions are stored by stable cohort ID.
"""
import re
from . import world_simulation as w
from . import aurora_manifestation as a
from . import aurora_welcome as welcome
from . import world_simulation_guards as guards

EPISODE="LVI-C12-PV-D598-AUTHOR-SOURCE"
KEY="aurora_residence"
SCHEMA="worldroot-aurora-residence-v1"
NAMED={"aurora-g2-00003":"Dovara Albacrest","aurora-g2-00006":"Brenara Silvadell"}

def validate(prior,target,review,lines):
    x=review.get(KEY)
    if target["episode_id"]!=EPISODE:
        w.need(x is None,"Unexpected Aurora residence observation outside D598")
        return None
    w.need(prior["head"]["episode_id"]==welcome.EPISODE and prior["head"]["day"]==597
           and target["day"]==598 and target["sequence"]==prior["head"]["sequence"]+1,
           "Residence must follow actual closed D597 R2")
    w.need(isinstance(x,dict) and set(x)=={"schema","cohort","source_sha256","day","hour","destination",
           "confirmed_choices","named_choices","unnamed_choices","evidence","scope"}
           and x["schema"]==SCHEMA and x["cohort"]=="aurora-g2"
           and x["source_sha256"]==review.get("source_sha256")
           and x["scope"]=="CHOICES_ONLY_NO_INFERRED_OCCUPANCY_OR_TOTAL_CENSUS"
           and x["destination"]=="Horizonte Aberto" and x["day"]==598
           and x["hour"]=="10h06","Invalid Aurora residence source/scope")
    at=w.clock({"day":x["day"],"hour":x["hour"]})
    w.need(prior["clock"]<=at<=w.clock(target),"Residence observation outside chronology")
    w.need(type(x["confirmed_choices"]) is int and x["confirmed_choices"]==286
           and type(x["unnamed_choices"]) is int and x["unnamed_choices"]==284
           and isinstance(x["named_choices"],list) and len(x["named_choices"])==len(NAMED)
           and x["confirmed_choices"]==len(x["named_choices"])+x["unnamed_choices"]
           and x["confirmed_choices"]<=a.TOTAL,"Invalid residence count or inferred identities")
    ev=x["evidence"]
    w.need(isinstance(ev,dict) and set(ev)=={"aggregate","individual_decision","capacity"},
           "Residence evidence incomplete")
    for e in [*ev.values(),*(n.get("evidence",{}) for n in x["named_choices"])]:
        w.need(isinstance(e,dict) and set(e)=={"line","anchor"} and w.anchor_ok(lines,e["line"],e["anchor"]),
               "Residence source changed")
    agg=ev["aggregate"]["anchor"]; cap=ev["capacity"]["anchor"]; dec=ev["individual_decision"]["anchor"]
    w.need(guards.quantity_present(agg,286) and re.search(r"decisões residenciais confirmadas",agg,re.I)
           and re.search(r"nova geração",agg,re.I)
           and re.search(r"moradia e dos serviços necessários",cap,re.I)
           and re.search(r"verificada antes da aceitação das escolhas",cap,re.I)
           and re.search(r"residência habitual para o Horizonte Aberto",dec,re.I)
           and re.search(r"capacidade disponível",dec,re.I),"Residence consent/capacity not literally evidenced")
    seen=set()
    for n in x["named_choices"]:
        w.need(set(n)=={"person_id","name","evidence"} and NAMED.get(n["person_id"])==n["name"]
               and n["person_id"] not in seen and n["name"].split()[0] in n["evidence"]["anchor"],
               "Invalid, duplicate or unsupported named residence")
        w.need(ev["individual_decision"]["line"]<=n["evidence"]["line"]<ev["aggregate"]["line"],
               "Named residence not bound to the observed decisions")
        seen.add(n["person_id"])
    w.need(seen==set(NAMED),"Missing named residence evidence")
    return x,at

def append_event(prior,target,review,lines,events):
    found=validate(prior,target,review,lines)
    if found is None:return events
    x,at=found; ident=EPISODE+"-residence-choices"
    w.need(not any(e.get("id")==ident for e in events),"Duplicate residence observation")
    source=x["evidence"]["aggregate"]
    for intervention in review.get("interventions",[]):
        if any(c.get("metric")=="population" for c in intervention.get("changes",[])):
            w.need(not ({intervention.get("source",{}).get("line"),intervention.get("source",{}).get("cause_line")}
                        & {p["line"] for p in x["evidence"].values()}),
                   "Residence decision subtotal cannot be counted as city population")
    event={"id":ident,"minute":at,"rule":None,"actor":"lysa","kind":"aurora_residence_choices",
           "cause":"SOURCE_BOUND_VOLUNTARY_RESIDENCE_DECISION","status":"APPLIED","changes":[],
           "origin":"SOURCE_BOUND_RESIDENCE_SUBTOTAL","cohort":"aurora-g2",
           "confirmed_choices":x["confirmed_choices"],"named_choices":x["named_choices"],
           "unnamed_choices":x["unnamed_choices"],"destination":x["destination"],
           "source":{"sha256":x["source_sha256"],**source},"evidence":x["evidence"],
           "resident_delta":0,"membership_delta":0,"person_origins":0,"occupancy":None}
    return sorted([*events,event],key=lambda e:e["minute"])


def reference_exclusion(candidate, exclusion, lines, review):
    """Exact D598 source-bound non-census references, not population changes."""
    x=review.get(KEY)
    if (not isinstance(x,dict) or x.get("schema")!=SCHEMA or x.get("cohort")!="aurora-g2"
            or x.get("day")!=598 or not x.get("source_sha256")
            or x.get("source_sha256")!=review.get("source_sha256")
            or x.get("scope")!="CHOICES_ONLY_NO_INFERRED_OCCUPANCY_OR_TOTAL_CENSUS"
            or x.get("confirmed_choices")!=286
            or exclusion.get("classification")!="AURORA_RESIDENCE_REFERENCE"):
        return False
    proof=x.get("evidence",{}).get("aggregate",{})
    if not w.anchor_ok(lines,proof.get("line"),proof.get("anchor","")):
        return False
    if not guards.quantity_present(proof["anchor"],286) or "decisões residenciais confirmadas" not in proof["anchor"]:
        return False
    i=candidate.get("line")
    if type(i) is not int or not 1<=i<=len(lines):return False
    line=lines[i-1]
    if not candidate.get("match") or candidate["match"] not in line:return False
    # Accept only the original two utterances, raw or native speaker transport.
    promise="Lembro de você prometendo um milhão de habitantes e sendo corrigido por Lysa."
    remainder="Neste primeiro conjunto conciliado, sim. Não são toda a população nova, e não vou adicionar automaticamente os outros 9.714 ao total residencial."
    if line in ("KAEL: "+promise,"**KAEL -** "+promise):
        return candidate.get("value")==1000000 and i<proof["line"]
    if line in ("LYSA: "+remainder,"**LYSA -** "+remainder):
        return candidate.get("value")==a.TOTAL-x["confirmed_choices"] and 0<i-proof["line"]<=8
    return False

def exclusion(candidate,exclusion,lines,review):
    if reference_exclusion(candidate,exclusion,lines,review):return True
    x=review.get(KEY)
    if not isinstance(x,dict) or exclusion.get("classification")!="AURORA_RESIDENCE_DECISIONS":return False
    proof=x.get("evidence",{}).get("aggregate",{})
    return (proof.get("line")==candidate["line"] and candidate["value"]==x.get("confirmed_choices")
            and w.anchor_ok(lines,proof["line"],proof["anchor"])
            and "decisões residenciais confirmadas" in proof["anchor"]
            and candidate["match"] in lines[proof["line"]-1])
