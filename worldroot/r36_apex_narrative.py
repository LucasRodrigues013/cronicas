"""Noncanonical paired literary development: evidence binding, not a literary judge.
Uses existing narrative diagnostics and adaptive evaluator; no external calls or writes.
"""
import hashlib
from .r36_trust import require,digest,canonical
from .r36_adaptive import compare_experiment
from .literary_experience import measure

# A scene can hold a dimension only if the shared brief explicitly says it is
# not material. No quotas or mandatory comedy, action, romance, or intervention.
DIMENSIONS=("design","pace","extent","voice","system","agency","wonder","adventure","emotion","power","living_world")
PRESERVE=frozenset(("agency","power","living_world"))
def text_sha(s):
    require(isinstance(s,str) and bool(s.strip()),"Nonempty text required")
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def paired_review(brief,baseline,candidate,reviews):
    require(isinstance(brief,dict) and set(brief)=={"case_id","source_sha256","policy_sha256","task","held"},"Invalid shared brief")
    require(isinstance(brief["case_id"],str) and bool(brief["case_id"].strip()) and digest(brief["source_sha256"]) and digest(brief["policy_sha256"]),"Invalid source/policy binding")
    text_sha(brief["task"])
    held=brief["held"]
    require(isinstance(held,list) and len(held)==len(set(held)) and set(held)<=set(DIMENSIONS)-PRESERVE,"Invalid held dimensions")
    require(set(DIMENSIONS)-set(held),"Empty assessment")
    require(text_sha(baseline)!=text_sha(candidate),"Identical versions")
    require(isinstance(reviews,dict) and set(reviews)=={"baseline","candidate"},"Both reviews required")
    rows=[]
    metrics={}
    for name,prose in (("baseline",baseline),("candidate",candidate)):
        r=reviews[name]
        require(isinstance(r,dict) and set(r)==set(DIMENSIONS)-set(held),"Review every applicable dimension")
        for k,v in r.items():
            require(isinstance(v,dict) and set(v)=={"status","reason","evidence"} and v["status"] in ("PASS","FAIL","UNKNOWN"),"Invalid review")
            require(isinstance(v["reason"],str) and len(v["reason"].split())>=4,"Reason required")
            if v["status"]=="PASS":
                require(isinstance(v["evidence"],str) and len(v["evidence"].split())>=3 and v["evidence"] in prose,"Pass must cite exact sample")
            else:
                require(v["evidence"] is None or (isinstance(v["evidence"],str) and bool(v["evidence"].strip()) and v["evidence"] in prose),"Invalid negative evidence")
        m=measure(prose)
        # No prose, speaker names, literal feedback or evidence in aggregate output.
        metrics[name]={"sha256":text_sha(prose),"words_approx":m["words_approx"],"named_dialogue_turns":m["named_dialogue_turns"],"unattributed_turns":m["unattributed_turns"],"speaker_count":len(m["voices"])}
    for k in DIMENSIONS:
        if k in held:continue
        rows.append({"case_id":brief["case_id"]+":"+k,"source_sha256":brief["source_sha256"],"direction":"preserve" if k in PRESERVE else "avoid","baseline":reviews["baseline"][k]["status"],"candidate":reviews["candidate"][k]["status"]})
    out=compare_experiment(rows)
    return {"schema":"worldroot-apex-paired-literary-v1","brief_sha256":hashlib.sha256(canonical(brief)).hexdigest(),"metrics":metrics,"assessment":out,"held_count":len(held),"same_brief":True,"blind":False,"independent":False,"native_generator_comparison":False,"semantic_certification":False,"canon_changed":False,"production_allowed":False}
