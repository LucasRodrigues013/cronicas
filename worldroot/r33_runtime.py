"""R33 immutable preparation contract, inspired by engineering patterns only.
No author choice creation, canon promotion, or narrative generation.
"""
from __future__ import annotations
import json,hashlib,os,tempfile,re
from pathlib import Path
from .git_cycle import canonical,sha,check_id,verify_episode
from .editorial_guard import POLICY_PATH
from .memory_continuity import DOMAINS,review_creation
from .r32_release import release_review

REVIEWS=("continuity","causality","identity_voice","relationships","power_inventory","world_agency","sensory_wonder","arc_payoff","choice_parity","visual_design","knowledge_location")
def read(path):
    if not path.is_file() or path.is_symlink():raise ValueError("Missing or unsafe source")
    return json.loads(path.read_text(encoding="utf-8"))
def digest(obj):return sha(canonical(obj))
def author_context(root,head):
    root=Path(root)
    if read(root/"canon/HEAD.json")!=head:raise ValueError("Stale HEAD")
    ident=head["episode_id"];check_id(ident)
    closure=read(root/"canon/episodes"/(ident+".json"))
    if closure.get("episode_id")!=ident or digest(closure)!=head.get("closure_sha256"):raise ValueError("Closure mismatch")
    if closure.get("ratification_kind")=="R36_EXPLICIT_RATIFICATION_NO_CONTINUATION":
        from .r36_authority import continuation
        from .git_cycle import _journal
        chain=list(_journal(root))
        if not chain or chain[-1][1]!=head:raise ValueError("Journal HEAD mismatch")
        later=continuation(root,ident)
        if later["choice"] is None:raise ValueError("Explicit continuation choice required")
        choice=later["choice"]
        draft,manifest=verify_episode(root,ident)
        if manifest["original_readback_sha256"]!=head.get("source_sha256"):raise ValueError("Draft source mismatch")
        return {"choice":choice,"choice_sha256":digest(choice),"menu_sha256":sha((root/"episodes"/ident/"draft/opcoes.json").read_bytes()),"closure_sha256":digest(closure),"policy_sha256":sha(POLICY_PATH.read_bytes())}
    option=closure.get("chosen_option")
    if type(option) is not int or option not in range(1,6):raise ValueError("Explicit normal choice required; exceptional ratifications use legacy flow")
    path=root/"choices"/ident/f"option-{option}.json"
    choice=read(path)
    if choice.get("schema")!="worldroot-author-choice-v1" or choice.get("author_source")!="USER_MESSAGE" or choice.get("episode_id")!=ident or choice.get("option")!=option or digest(choice)!=closure.get("choice_sha256"):raise ValueError("Author choice not bound to closed HEAD")
    draft,manifest=verify_episode(root,ident)
    if manifest["original_readback_sha256"]!=head.get("source_sha256"):raise ValueError("Draft source mismatch")
    return {"choice":choice,"choice_sha256":digest(choice),"menu_sha256":sha((root/"episodes"/ident/"draft/opcoes.json").read_bytes()),"closure_sha256":digest(closure),"policy_sha256":sha(POLICY_PATH.read_bytes())}
def preparation(root,head,delivery_id,requirements,reviewed,domain_review,scene_plan):
    check_id(delivery_id)
    if delivery_id==head["episode_id"]:raise ValueError("Cannot prepare already closed episode")
    if (Path(root)/"episodes"/delivery_id/"draft/manifesto_imutavel.json").exists():raise ValueError("Cannot prepare archived draft")
    auth=author_context(root,head)
    if not isinstance(requirements,list) or not 1<=len(requirements)<=80 or not all(isinstance(r,dict) for r in requirements):raise ValueError("Invalid requirements")
    ids=[r["id"] for r in requirements]
    if len(ids)!=len(set(ids)) or not any(r.get("critical") is True for r in requirements):raise ValueError("Require unique IDs and critical facts")
    if any(not isinstance(r.get("query"),str) or not r["query"].strip() for r in requirements):raise ValueError("Empty query")
    if not isinstance(domain_review,dict) or set(domain_review)!=set(DOMAINS):raise ValueError("Review all domains")
    for k,v in domain_review.items():
        if not isinstance(v,dict) or type(v.get("applicable")) is not bool or not isinstance(v.get("reason"),str) or not v["reason"].strip() or v["applicable"]!=any(r["domain"]==k for r in requirements):raise ValueError("Invalid domain justification")
    if not isinstance(scene_plan,list) or not 1<=len(scene_plan)<=30:raise ValueError("Missing scene plan")
    covered=set()
    for i,p in enumerate(scene_plan,1):
        if not isinstance(p,dict) or p.get("scene")!=i or not isinstance(p.get("purpose"),str) or not p["purpose"].strip() or not isinstance(p.get("ids"),list) or not p["ids"] or not set(p["ids"])<=set(ids):raise ValueError("Invalid scene plan")
        covered.update(p["ids"])
    if covered!=set(ids):raise ValueError("Unmapped requirements")
    report=review_creation(root,head,requirements,reviewed)
    if report["status"]!="REVIEWED_EVIDENCE_THRESHOLD_MET":raise ValueError("Memory threshold or critical evidence failed")
    result={"schema":"worldroot-r33-preparation-v1","project":"CRONICAS_DE_UM_NOVO_MUNDO","delivery_id":delivery_id,"head":head,"authority":auth,"requirements":requirements,"reviewed":reviewed,"domain_review":domain_review,"scene_plan":scene_plan,"memory":report,"canon_changed":False,"semantic_certification":False}
    result["preparation_sha256"]=digest(result)
    return result
def persist(path,packet):
    """Atomic no-clobber publication; concurrent exact retries are idempotent."""
    path=Path(path)
    if path.is_symlink():raise ValueError("Unsafe preparation path")
    path.parent.mkdir(parents=True,exist_ok=True)
    body=canonical(packet)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".r33-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(body);f.flush();os.fsync(f.fileno())
        try:os.link(tmp,path)
        except FileExistsError:
            if path.is_symlink() or path.read_bytes()!=body:raise ValueError("Conflicting immutable preparation")
            return "IDEMPOTENT"
        return "CREATED"
    finally:os.unlink(tmp)
def scene_review_context(request,packet):
    """One scene index into existing preparation lanes; no duplicated source text.

    Opt-in via existing R36 editorial/component options. This is a director
    routing view, not a replacement for reviewed evidence, Codex or policy.
    """
    if not any(k in request for k in ("r36_editorial_feedback","r36_component_review")):return None
    from .r36_history_advisory import check_binding
    advisory=packet.get("historical_editorial_recovery")
    check_binding(request,advisory)
    reqs={r["id"]:r for r in request["requirements"]}
    history={r["requirement_id"]:r for r in (advisory or {}).get("requirements",[])}
    expected={k for k,r in reqs.items() if r.get("role","Response")=="Response"}
    if advisory is not None and (set(history)!=expected or len(history)!=len(advisory["requirements"])):
        raise ValueError("Incomplete historical scene routing")
    feedback={r["requirement_id"]:r for r in packet.get("editorial_feedback",{}).get("rules",[])}
    components={r["requirement_id"]:r for r in packet.get("component_review",{}).get("requirements",[])}
    missing=set(packet["memory"]["missing"])
    codex=packet.get("universal_codex",{}).get("scene_context",{})
    codex_scenes={s["scene"]:s for s in codex.get("scenes",[])}
    scenes=[]
    for plan in request["scene_plan"]:
        n=plan["scene"];items=[]
        for rid in dict.fromkeys(plan["ids"]):
            req=reqs[rid];role=req.get("role","Response")
            item={"requirement_id":rid,"role":role,"critical":req["critical"],
                  "reviewed_reference":"MISSING" if rid in missing else "REVIEWED_ANCHOR_NOT_SEMANTIC_PROOF"}
            if role=="Response":
                lane=history.get(rid)
                item["historical_candidates"]={"status":lane["status"] if lane is not None else "NOT_CONFIGURED",
                                               "count":len(lane["locators"]) if lane is not None else 0}
            if rid in feedback:
                rule=feedback[rid]
                item["editorial_rule"]={"id":rule["rule_id"],"stance":rule["stance"],
                    "status":"PLANNED" if n in rule["scenes"] else "HELD" if rule["status"]=="held" else "OTHER_SCENE"}
            if rid in components:
                group=components[rid]
                item["component_review"]={"status":group["status"],
                    "anchored_ids":[c["id"] for c in group["components"] if c["status"]=="REVIEWED_SUPPORTED"],
                    "unresolved_ids":[c["id"] for c in group["components"] if c["status"]=="UNRESOLVED"],
                    "use":"REVIEW_COMPONENT_SCOPE_BEFORE_PARENT_CLAIM"}
            items.append(item)
        scenes.append({"scene":n,"requirements":items,
                       "codex_scene":n if n in codex_scenes else None,
                       "codex_source_status":codex_scenes.get(n,{}).get("source_status","NOT_BOUND")})
    return {"scope":"DIRECTOR_ONLY_SCENE_ROUTING_NOT_CHARACTER_KNOWLEDGE",
            "scenes":scenes,"knowledge_injection":False,"semantic_certification":False,"canon_changed":False}

def prepare_from_request(root,request):
    if request.get("schema")!="worldroot-r33-request-v1" or request.get("project")!="CRONICAS_DE_UM_NOVO_MUNDO":raise ValueError("Invalid request/project")
    ident=request["delivery_id"];check_id(ident)
    if read(Path(root)/"requests"/(ident+".json"))!=request:raise ValueError("Request must be persisted before preparation")
    packet=preparation(root,request["head"],ident,request["requirements"],request["reviewed"],request["domain_review"],request["scene_plan"])
    if packet["authority"]["choice_sha256"]!=request.get("choice_sha256"):raise ValueError("Request choice differs")
    if "r34_intent" in request:
        from .r34_experience import validate_intent
        packet["r34_intent"] = request["r34_intent"]
        packet["r34_intent_structure"] = validate_intent(request)
    if "r35_plan" in request:
        from .r35_longform import validate_plan
        if "r34_intent" not in packet:raise ValueError("R35 requires R34 intent")
        packet["r35_plan"]=request["r35_plan"]
        packet["r35_plan_structure"]=validate_plan(request,packet["authority"]["choice"])
    from .character_design import bind_request
    design=bind_request(root,request)
    if design is not None:packet["character_design"]=design
    from .live_codex import bind_request as bind_codex
    codex=bind_codex(root,request)
    if codex is not None:packet["universal_codex"]=codex
    from .r36_history_advisory import configured
    advisory=configured(root,request)
    if advisory is not None:packet["historical_editorial_recovery"]=advisory
    from .r36_adaptive import approved_policy_brief
    if "r36_editorial_feedback" in request:
        packet["editorial_feedback"]=approved_policy_brief(request,POLICY_PATH.read_text(encoding="utf-8"),packet["authority"]["policy_sha256"])
    if "r36_component_review" in request:
        from .r36_reconciliation import review_requirement_components
        packet["component_review"]=review_requirement_components(root,request)
    context=scene_review_context(request,packet)
    if context is not None:packet["scene_review_context"]=context
    from .world_simulation_lifecycle import brief
    simulation=brief(Path(root),request["head"])
    if simulation is not None:packet["world_simulation"]=simulation
    from .aurora_manifestation import bind_request as bind_aurora
    aurora=bind_aurora(root,request)
    if aurora is not None:packet["aurora_manifestation"]=aurora
    packet.pop("preparation_sha256")
    packet["request_sha256"]=digest(request)
    packet["preparation_sha256"]=digest(packet)
    result={"result":persist(Path(root)/"preparations"/(ident+".json"),packet),"preparation_sha256":packet["preparation_sha256"],"delivery_id":ident,"canon_changed":False}
    if "editorial_feedback" in packet:result["editorial_feedback"]=packet["editorial_feedback"]
    if "component_review" in packet:result["component_review"]=packet["component_review"]
    if context is not None:result["scene_review_context"]=context
    return result
def verify_submission(root,head,payload):
    ident=payload["delivery_id"];check_id(ident)
    packet=read(Path(root)/"preparations"/(ident+".json"))
    copy=dict(packet);recorded=copy.pop("preparation_sha256",None)
    if recorded!=digest(copy) or packet.get("delivery_id")!=ident or packet.get("head")!=head or packet.get("project")!="CRONICAS_DE_UM_NOVO_MUNDO":raise ValueError("Invalid or stale preparation")
    if author_context(root,head)!=packet["authority"]:raise ValueError("Changed source authority")
    request=read(Path(root)/"requests"/(ident+".json"))
    if digest(request)!=packet.get("request_sha256"):raise ValueError("Preparation request changed")
    from .r36_history_advisory import check_binding
    check_binding(request,packet.get("historical_editorial_recovery"))
    review=payload.get("r33_review")
    if not isinstance(review,dict) or review.get("preparation_sha256")!=recorded:raise ValueError("Preparation not bound to submission")
    from .r36_adaptive import verify_policy_brief
    feedback_sha=verify_policy_brief(request,POLICY_PATH.read_text(encoding="utf-8") if "r36_editorial_feedback" in request else "",
                                   packet["authority"].get("policy_sha256"),packet.get("editorial_feedback"),review)
    component_sha=None
    if "r36_component_review" in request:
        from .r36_reconciliation import review_requirement_components
        component=review_requirement_components(root,request)
        if packet.get("component_review")!=component or review.get("component_review_sha256")!=component["component_review_sha256"]:raise ValueError("Component review binding mismatch")
        component_sha=component["component_review_sha256"]
    elif "component_review" in packet or "component_review_sha256" in review:raise ValueError("Unrequested component review")
    if packet.get("scene_review_context")!=scene_review_context(request,packet):raise ValueError("Scene review context mismatch")
    r32=payload["r32_review"]
    for key in ("requirements","reviewed","domain_review"):
        if r32.get(key)!=packet[key]:raise ValueError("Preparation changed: "+key)
    if r32.get("scene_requirements")!=[{"scene":p["scene"],"ids":p["ids"]} for p in packet["scene_plan"]]:
        if not isinstance(review.get("scene_plan_revision_reason"),str) or len(review["scene_plan_revision_reason"].split())<4:raise ValueError("Explain organic scene plan adjustment; requirements must remain intact")
    for option,stored in zip(r32["arc_packet"]["options"],payload["choices"][:4]):
        if stored.get("description")!=option["promise"]:raise ValueError("Stored choice intent differs from displayed promise")
    reviews=review.get("reviews")
    if not isinstance(reviews,dict) or set(reviews)!=set(REVIEWS):raise ValueError("Review all eleven dimensions")
    prose=payload["prose"]
    for k,v in reviews.items():
        if not isinstance(v,dict) or v.get("status") not in ("applied","held") or not isinstance(v.get("reason"),str) or len(v["reason"].split())<4:raise ValueError("Invalid literary review: "+k)
        if v["status"]=="applied" and (not isinstance(v.get("evidence"),str) or len(v["evidence"].split())<4 or v["evidence"] not in prose):raise ValueError("Missing literal literary evidence: "+k)
    from .character_design import verify_binding
    design=verify_binding(root,request,packet)
    r=release_review(root,head,payload)
    extra={}
    from .aurora_manifestation import verify_submission as verify_aurora
    aurora=verify_aurora(root,request,packet,payload)
    if aurora is not None:extra["aurora_manifestation"]=aurora
    if feedback_sha is not None:extra["editorial_feedback_sha256"]=feedback_sha
    if component_sha is not None:extra["component_review_sha256"]=component_sha
    from .live_codex import validate_submission as validate_codex_submission
    codex=validate_codex_submission(root,request,packet,payload)
    if codex is not None:extra.update(codex)
    if design is not None:extra["character_design_sha256"]=design["sha256"]
    if payload.get("metadata",{}).get("worldroot_revision") in (34,35) or "r34_review" in payload:
        if payload.get("metadata",{}).get("worldroot_revision") not in (34,35):raise ValueError("R34 review requires revision 34 or 35 metadata")
        from .r34_experience import validate_intent,validate_delivery
        if "r34_intent" not in packet or packet["r34_intent"]!=request.get("r34_intent"):raise ValueError("R34 intent must be bound before prose")
        validate_intent(request)
        extra["r34"] = validate_delivery(request,payload)
    elif "r34_intent" in packet:raise ValueError("R34 preparation requires R34 delivery")
    if payload.get("metadata",{}).get("worldroot_revision")==35 or "r35_review" in payload:
        from .r35_longform import validate_plan,validate_delivery
        if payload.get("metadata",{}).get("worldroot_revision")!=35 or "r35_plan" not in packet or packet["r35_plan"]!=request.get("r35_plan"):raise ValueError("R35 plan must be bound before prose")
        validate_plan(request,packet["authority"]["choice"])
        extra["r35"]=validate_delivery(root,request,payload,packet["authority"]["choice"])
    elif "r35_plan" in packet:raise ValueError("R35 preparation requires R35 delivery")
    return {**extra,"schema":"worldroot-r33-receipt-v1","preparation_sha256":recorded,"request_sha256":packet["request_sha256"],"source_head_sha256":digest(head),"choice_sha256":packet["authority"]["choice_sha256"],"prose_sha256":hashlib.sha256(prose.encode()).hexdigest(),"r32":r,"reviews":reviews,"canon_changed":False,"semantic_certification":False}
def verify_history(root):
    """Read back archived R33 receipts, their requests, preparations and immutable prose.
    No replay of old choices or old policy as current state.
    """
    root=Path(root);count=0
    for file in sorted((root/"episodes").glob("*/review/preparation_r33.json")):
        ident=file.parent.parent.name;check_id(ident)
        receipt=read(file);request=read(root/"requests"/(ident+".json"));prep=read(root/"preparations"/(ident+".json"))
        value=dict(prep);seal=value.pop("preparation_sha256",None)
        if not seal or digest(value)!=seal or digest(request)!=prep.get("request_sha256"):raise ValueError("Historic request/preparation mismatch")
        if receipt.get("preparation_sha256")!=seal or receipt.get("request_sha256")!=digest(request) or receipt.get("source_head_sha256")!=digest(prep["head"]) or receipt.get("choice_sha256")!=prep["authority"]["choice_sha256"]:raise ValueError("Historic receipt mismatch")
        draft,manifest=verify_episode(root,ident)
        if receipt.get("source_sha256")!=manifest["original_readback_sha256"] or receipt.get("prose_sha256")!=hashlib.sha256(draft.prose.encode()).hexdigest():raise ValueError("Historic prose mismatch")
        if "r34" in receipt:
            inbox=read(root/"inbox"/(ident+".json"))
            if inbox.get("metadata",{}).get("worldroot_revision") not in (34,35) or receipt.get("r34_input_sha256")!=digest(inbox.get("r34_review")) or prep.get("r34_intent")!=request.get("r34_intent"):
                raise ValueError("Historic R34 intent/review mismatch")
        if "r35" in receipt:
            from .longform_segments import verify_longform_segments
            inbox=read(root/"inbox"/(ident+".json"))
            if inbox.get("metadata",{}).get("worldroot_revision")!=35 or receipt.get("r35_input_sha256")!=digest(inbox.get("r35_review")) or prep.get("r35_plan")!=request.get("r35_plan") or not verify_longform_segments(root,ident,inbox)["verified"]:
                raise ValueError("Historic R35 plan/review/segments mismatch")
        if "character_design" in prep and receipt.get("character_design_sha256")!=prep["character_design"]["sha256"]:raise ValueError("Historic character design binding mismatch")
        if "editorial_feedback" in prep and receipt.get("editorial_feedback_sha256")!=prep["editorial_feedback"]["brief_sha256"]:raise ValueError("Historic editorial brief binding mismatch")
        if "component_review" in prep and receipt.get("component_review_sha256")!=prep["component_review"]["component_review_sha256"]:raise ValueError("Historic component review binding mismatch")
        if "aurora_manifestation" in prep:
            from .aurora_native import verify_archive
            events=read(root/"episodes"/ident/"review/eventos_revisados.json")["events"]
            verify_archive(root,ident,prep["head"],draft,events)
        count+=1
    return {"verified_r33_receipts":count,"canon_changed":False}

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--archive-root",type=Path,required=True);p.add_argument("--request",type=Path);p.add_argument("--verify-history",action="store_true");a=p.parse_args()
    if bool(a.request)==a.verify_history:p.error("Choose --request or --verify-history")
    result=verify_history(a.archive_root) if a.verify_history else prepare_from_request(a.archive_root,read(a.request))
    # Detailed writer context lives in the immutable preparation, not CI logs.
    print(json.dumps({k:v for k,v in result.items() if k not in ("editorial_feedback","component_review","scene_review_context")},ensure_ascii=False))
if __name__=="__main__":main()
