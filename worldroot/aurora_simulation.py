"""Distinct source-bound Aurora origins in the existing simulation journal.

Manifested people are not vital births, migrants, residents or legionaries.
This lane records the actual event without assigning a population baseline.
"""
from pathlib import Path
import re
from . import aurora_manifestation as a
from . import git_cycle as g
from . import world_simulation as w

KEY="genesis_manifestation"
def expected(receipt):
    review=receipt["review"]
    return {"schema":a.SCHEMA,"event_id":review["event_id"],"cohort":review["cohort"],
        "count":review["count"],"day":review["day"],"clock":review["clock"],
        "creator_id":review["creator_id"],"power_id":review["power_id"],
        "location":review["location"],"source_sha256":review["full_text_sha256"],
        "cause":review["cause"],"result":review["result"],
        "review_sha256":receipt["review_sha256"],"resident_delta":0,"membership_delta":0}

def draft_binding(prep,payload,review):
    if payload["delivery_id"]!=a.EPISODE:
        w.need(KEY not in review,"Unexpected unprepared GÊNESE cohort simulation event")
        return
    receipt=a.seal_review(prep["aurora_manifestation"],payload)
    w.need(review.get(KEY)==expected(receipt),"Simulation GÊNESE event not bound to R33 review")

def closed_binding(root,target,closure,review):
    if target["episode_id"]!=a.EPISODE:
        w.need(KEY not in review,"Unexpected closed GÊNESE cohort event")
        return
    root=Path(root)
    from .aurora_native import verify_archive
    prep=g.load(root/"preparations"/(a.EPISODE+".json"))
    draft,_=g.verify_episode(root,a.EPISODE)
    binding,receipt=verify_archive(root,a.EPISODE,prep["head"],draft,closure["events"])
    w.need(closure["previous_head_sha256"]==g.sha(g.canonical(prep["head"]))
        and closure["aurora_manifestation_sha256"]==g.sha(g.canonical({"binding":binding,"receipt":receipt}))
        and review.get(KEY)==expected(receipt),"Closed simulation GÊNESE seal mismatch")

def append_event(prior,target,review,lines,events):
    from .aurora_welcome import append_events as welcome_events
    events=welcome_events(prior,target,review,lines,events)
    from .aurora_residence import append_event as residence_event
    events=residence_event(prior,target,review,lines,events)
    event=review.get(KEY)
    if event is None:
        w.need(target["episode_id"]!=a.EPISODE,"Missing distinct GÊNESE manifestation in simulation review")
        return events
    w.need(target["episode_id"]==a.EPISODE and event.get("schema")==a.SCHEMA
        and event.get("cohort")=="aurora-g2" and event.get("event_id")==a.EPISODE+"-aurora-g2"
        and type(event.get("count")) is int and event["count"]==a.TOTAL
        and event.get("creator_id")=="lucas" and event.get("power_id")=="genese"
        and event.get("location")=="Base Aurora" and event.get("day")==target["day"]
        and event.get("source_sha256")==review.get("source_sha256")
        and event.get("resident_delta")==0 and event.get("membership_delta")==0,
        "Invalid distinct GÊNESE manifestation review")
    t=w.clock({"day":event["day"],"hour":event["clock"]})
    w.need(prior["clock"]<=t<=w.clock(target),"GÊNESE event outside episode clock")
    for k in ("cause","result"):
        e=event[k]
        w.need(w.anchor_ok(lines,e["line"],e["anchor"]),"GÊNESE simulation source changed")
    for intervention in review.get("interventions",[]):
        source=intervention.get("source",{})
        if intervention.get("kind") in ("birth","death"):
            w.need(not ({source.get("line"),source.get("cause_line")}&
                       {event["cause"]["line"],event["result"]["line"]}),
                   "GÊNESE manifestation cannot be counted again as a vital event")
    w.need(not any(x.get("id")==event["event_id"] for x in events),"Duplicate GÊNESE event")
    result=dict(id=event["event_id"],minute=t,rule=None,actor="lucas",
        kind="genesis_manifestation",cause="SOURCE_BOUND_CREATION_OF_PERSONS",
        status="APPLIED",changes=[],origin="SOURCE_BOUND_GENESIS_MANIFESTATION",
        cohort=event["cohort"],person_origins=event["count"],location=event["location"],
        source={"sha256":event["source_sha256"],"line":event["result"]["line"],
                "anchor":event["result"]["anchor"],"cause_line":event["cause"]["line"],
                "cause_anchor":event["cause"]["anchor"]},
        manifestation_review_sha256=event["review_sha256"],resident_delta=0,membership_delta=0)
    return sorted([*events,result],key=lambda e:e["minute"])

def origin_exclusion(candidate,exclusion,lines,review):
    event=review.get(KEY)
    if not isinstance(event,dict) or event.get("count")!=candidate["value"] or exclusion.get("event_id")!=event.get("event_id"):
        return False
    line=candidate["line"];context=lines[line-1]
    # A line discussing residency/census is never silently reclassified as origin.
    if re.search(r"popula[cç][aã]o|habitantes?|residentes?|moradores?|censo|recenseamento",context,re.I):
        return False
    # Exact references in the recovered D596 R2, including pre-event intent
    # and subsequent dialogue. These do not assert another manifestation.
    references={
        "**LUCAS -** Eu vou criar dez mil pessoas daqui a pouco!": "before",
        "E, onde antes existia uma imensidão de luz, permaneceram dez mil pessoas.": "after",
        "Não sabia que dez mil pessoas haviam aberto os olhos naquele dia.": "after",
        "**LUCAS -** Não dá pra conhecer dez mil pessoas num dia, né?": "after",
        "Dez mil pessoas que não existiam antes daquele acontecimento.": "after",
    }
    phase=references.get(context.strip())
    if phase:
        cause=event.get("cause",{}); result=event.get("result",{})
        return bool(event.get("event_id")==a.EPISODE+"-aurora-g2"
            and event.get("cohort")=="aurora-g2" and event.get("count")==a.TOTAL
            and event.get("resident_delta")==0 and event.get("membership_delta")==0
            and event.get("source_sha256")==review.get("source_sha256")
            and w.anchor_ok(lines,cause.get("line"),cause.get("anchor"))
            and w.anchor_ok(lines,result.get("line"),result.get("anchor"))
            and (line<cause["line"] if phase=="before" else line>result["line"]))
    extra=exclusion.get("context")
    if isinstance(extra,dict) and type(extra.get("line")) is int and abs(extra["line"]-line)<=3 and w.anchor_ok(lines,extra["line"],extra.get("anchor")):
        context+=" "+extra["anchor"]
    return bool(re.search(r"gênese|manifest|despert|nasc|criadas?|criados?|novas vidas",context,re.I))
