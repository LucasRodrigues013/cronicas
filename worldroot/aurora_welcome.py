"""Source-bound aggregate welcome ledger, separate from population and service.

This candidate preserves D597 R2 accommodation/attendance facts in the normal
simulation journal. It deliberately does not fabricate individual occupancy,
permanent residence, service enrolment or new Genesis origins.
"""
import re
from . import world_simulation as w
from . import aurora_manifestation as a
from . import world_simulation_guards as guards

EPISODE="LVI-C12-PIV-D597-R2-AUTHOR-SOURCE"
KEY="aurora_welcome"
SCHEMA="worldroot-aurora-welcome-v1"
FIELDS={
    "shelter":{"accommodated","existing","temporary","sets","per_set","sectors","per_sector","unlocated","without_accommodation"},
    "housing":{"homes","max_per_home","additional_capacity","total_capacity"},
    "assembly":{"new_generation","founders_present","founders_on_duty","other_participants","total"},
}
# Small written quantities not handled by the legacy population scanner.
WORDS={0:r"\b(?:zero|nenhum[ao]?)\b",2:r"\bduas?\b|\bdois\b",10:r"\bdez\b",
       40:r"\bquarenta\b",60:r"\bsessenta\b",200:r"\bduzent[oa]s\b",
       240:r"\bduzent[oa]s e quarenta\b",400:r"\bquatrocent[oa]s\b",
       760:r"\bsetecent[oa]s e sessenta\b",800:r"\b(?:oitocent[oa]s|oito centenas)\b"}
# Each value has a literal quantity plus a field-specific contextual keyword.
CONTEXT={
    "accommodated":r"acomoda|acolh|lugar|presenças",
    "existing":r"alojamento|moradia|existente|permanente",
    "temporary":r"temporári|complementar",
    "sets":r"conjuntos|módulos",
    "per_set":r"lugares|vagas",
    "sectors":r"setores",
    "per_sector":r"setor|cada",
    "unlocated":r"localiz",
    "without_accommodation":r"acomoda",
    "homes":r"moradias|casas",
    "max_per_home":r"cada|moradia|casa",
    "additional_capacity":r"adicion|lugares|capacidade",
    "total_capacity":r"capacidade",
    "new_generation":r"recém|geração|manifestad",
    "founders_present":r"fundadores",
    "founders_on_duty":r"turnos|serviços|atividades",
    "other_participants":r"participantes",
    "total":r"pessoas|participantes",
}

def quantity(anchor,value):
    # Don't treat the word "não" alone as numeric zero outside a specific field.
    return guards.quantity_present(anchor,value) or bool(value in WORDS and re.search(WORDS[value],anchor,re.I))

def validate(prior,target,review,lines):
    event=review.get(KEY)
    if target["episode_id"]!=EPISODE:
        w.need(event is None,"Unexpected Aurora welcome outside the authorized R2")
        return None
    w.need(prior["head"]["episode_id"]==a.EPISODE and prior["head"]["day"]==596
           and target["day"]==597 and target["sequence"]==prior["head"]["sequence"]+1,
           "Welcome must follow the actual closed D596 R2")
    w.need(isinstance(event,dict) and set(event)=={"schema","cohort","source_sha256","shelter","housing","assembly","evidence","clocks","scope"}
           and event["schema"]==SCHEMA and event["cohort"]=="aurora-g2"
           and event["source_sha256"]==review.get("source_sha256")
           and event["scope"]=="AGGREGATE_ONLY_NO_RESIDENCE_MEMBERSHIP_OR_NEW_ORIGINS",
           "Invalid Aurora welcome source/scope")
    for k,fields in FIELDS.items():
        d=event[k]
        w.need(isinstance(d,dict) and set(d)==fields and all(w.integer(v) for v in d.values()),
               "Invalid welcome quantities: "+k)
    s,h,m=(event[k] for k in ("shelter","housing","assembly"))
    w.need(s["accommodated"]==a.TOTAL==s["existing"]+s["temporary"]==s["sectors"]*s["per_sector"]
           and s["temporary"]==s["sets"]*s["per_set"] and s["sectors"]>0 and s["sets"]>0
           and s["unlocated"]==s["without_accommodation"]==0,
           "Shelter capacity or cohort reconciliation mismatch")
    w.need(h["homes"]>0 and h["max_per_home"]>0 and h["additional_capacity"]==h["homes"]*h["max_per_home"]
           and h["total_capacity"]==s["existing"]+s["temporary"]+h["additional_capacity"],
           "Housing double count or capacity mismatch")
    w.need(m["new_generation"]==a.TOTAL and m["founders_present"]+m["founders_on_duty"]==300
           and m["total"]==m["new_generation"]+m["founders_present"]+m["other_participants"],
           "Assembly double count or founder reconciliation mismatch")
    ev=event["evidence"]
    flat={key:value for group in FIELDS for key,value in event[group].items()}
    w.need(isinstance(ev,dict) and set(ev)==set(flat),"Missing individual aggregate source anchors")
    for key,value in flat.items():
        e=ev[key]
        w.need(isinstance(e,dict) and set(e) in ({"line","anchor"},{"line","anchor","context"})
               and w.anchor_ok(lines,e["line"],e["anchor"]) and quantity(e["anchor"],value),
               "Invalid literal welcome evidence: "+key)
        context=e["anchor"]
        if "context" in e:
            extra=e["context"]
            w.need(isinstance(extra,dict) and set(extra)=={"line","anchor"}
                   and w.anchor_ok(lines,extra["line"],extra["anchor"]) and abs(extra["line"]-e["line"])<=3,
                   "Invalid adjacent welcome context: "+key)
            context+=" "+extra["anchor"]
        w.need(re.search(CONTEXT[key],context,re.I),"Invalid literal welcome evidence: "+key)
        # A census/resident count cannot be relabelled as capacity/attendance.
        w.need(not re.search(r"\b(?:popula[cç][aã]o|habitantes?|residentes?|moradores?|censo)\b",context,re.I),
               "Residence/census needs its own evidence")
    clocks=event["clocks"]
    w.need(isinstance(clocks,dict) and set(clocks)==set(FIELDS),"Missing welcome event clocks")
    times=[]
    for key in ("shelter","housing","assembly"):
        t=clocks[key]
        w.need(isinstance(t,dict) and set(t)=={"day","hour"} and t["day"]==(596 if key=="shelter" else 597)
               and isinstance(t["hour"],str) and re.fullmatch(r"(?:[01][0-9]|2[0-3])h[0-5][0-9]",t["hour"]),
               "Invalid welcome event clock")
        times.append(w.clock(t))
    w.need(prior["clock"]<=times[0]<times[1]<times[2]<=w.clock(target),"Welcome event chronology reversed")
    return event,times

def append_events(prior,target,review,lines,events):
    verified=validate(prior,target,review,lines)
    if verified is None:return events
    event,times=verified
    out=list(events)
    for key,at in zip(("shelter","housing","assembly"),times):
        ident=EPISODE+"-"+key
        w.need(not any(e.get("id")==ident for e in out),"Duplicate welcome event")
        ev={k:event["evidence"][k] for k in FIELDS[key]}
        anchor=event["evidence"][{"shelter":"accommodated","housing":"homes","assembly":"total"}[key]]
        for r in review.get("interventions",[]):
            if any(x.get("metric")=="population" for x in r.get("changes",[])):
                w.need(not ({r.get("source",{}).get("line"),r.get("source",{}).get("cause_line")}&{x["line"] for x in ev.values()}),
                       "Welcome quantities cannot be counted again as population")
        out.append({"id":ident,"minute":at,"rule":None,"actor":"lucas","kind":"aurora_"+key,
            "cause":"SOURCE_BOUND_WELCOME_OBSERVATION","status":"APPLIED","changes":[],
            "origin":"SOURCE_BOUND_WELCOME_AGGREGATE","cohort":"aurora-g2","quantities":event[key],
            "source":{"sha256":event["source_sha256"],"line":anchor["line"],"anchor":anchor["anchor"]},
            "evidence":ev,"resident_delta":0,"membership_delta":0,"person_origins":0,
            "individual_assignments":None})
    return sorted(out,key=lambda e:e["minute"])

# Exact repeated references in the recovered D597 R2. No new event is
# created; every reference is reconciled to the sealed aggregate evidence.
REPEAT_REFERENCES={
    "Dez mil pessoas.": ("shelter","accommodated","Agora contemplava as consequências daquele milagre."),
    "A primeira casa de dez mil pessoas": ("shelter","accommodated","Operação de acolhimento · Durante a tarde e a noite"),
    "11.000 pessoas": ("assembly","total","ENCONTRO DO NOVO HORIZONTE · PRESENÇAS NA ESPLANADA"),
    "**LUCAS -** Vocês receberam dez mil pessoas em menos de um dia. Deram a elas comida, água, abrigo, cuidado e companhia.": ("shelter","accommodated",None),
    "**LUCAS -** Mas eu não criei propriedades. Não criei ferramentas. Não criei dez mil pessoas para dizerem sim a tudo que eu pedir.": ("assembly","new_generation",None),
    "Não sabia que, naquele mesmo dia, onze mil pessoas haviam contemplado uma projeção gigantesca em Aurora.": ("assembly","total",None),
}
LINEAGE_CONTEXT="Linhagem mínima identificada: fundadores, manifestações intermediárias recuperadas e nova geração Aurora."

def repeated_reference(candidate,exclusion,lines,review):
    e=review.get(KEY)
    if not isinstance(e,dict) or e.get("schema")!=SCHEMA or e.get("cohort")!="aurora-g2" or e.get("source_sha256")!=review.get("source_sha256"):
        return False
    i=candidate.get("line")
    if type(i) is not int or not 1<=i<=len(lines):return False
    line=lines[i-1]
    if not candidate.get("match") or candidate["match"] not in line:return False
    nearby=lines[max(0,i-5):min(len(lines),i+4)]
    if exclusion.get("classification")=="AURORA_WELCOME_LINEAGE":
        # Historical minimum, not a demographic measurement, occupancy or
        # additional cohort. The original checkpoint states the scope.
        return (line=="10.312 pessoas" and candidate["value"]==10312
                and "LEGADO DA GÊNESE" in nearby and LINEAGE_CONTEXT in nearby
                and e.get("shelter",{}).get("accommodated")==a.TOTAL)
    spec=REPEAT_REFERENCES.get(line)
    if not spec or exclusion.get("classification")!="AURORA_WELCOME_AGGREGATE":return False
    group,field,context=spec
    if (exclusion.get("group"),exclusion.get("field"))!=(group,field) or (context and context not in nearby):return False
    proof=e.get("evidence",{}).get(field,{})
    return (e.get(group,{}).get(field)==candidate["value"]
            and w.anchor_ok(lines,proof.get("line"),proof.get("anchor"))
            and quantity(proof["anchor"],candidate["value"]))

def non_population_exclusion(candidate,exclusion,lines,review):
    if repeated_reference(candidate,exclusion,lines,review):return True
    event=review.get(KEY)
    if not isinstance(event,dict) or exclusion.get("classification")!="AURORA_WELCOME_AGGREGATE":
        return False
    group=exclusion.get("group");field=exclusion.get("field")
    if group not in FIELDS or field not in FIELDS[group]:return False
    proof=event.get("evidence",{}).get(field,{})
    if proof.get("line")!=candidate["line"] or not w.anchor_ok(lines,proof.get("line"),proof.get("anchor")):return False
    line=lines[candidate["line"]-1]
    if re.search(r"\b(?:popula[cç][aã]o|habitantes?|residentes?|moradores?|censo)\b",line,re.I):return False
    return event.get(group,{}).get(field)==candidate["value"] and candidate["match"] in line
