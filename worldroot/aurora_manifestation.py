"""Aurora V3 source-bound manifestation candidate (AUR-02 preflight).

Uses the existing R33 preparation and receipt, never promotes persons, writes
census, or confers institutional membership. Semantic review and native close,
replay and rollout remain separate required gates.
"""
from pathlib import Path
import re
from . import aurora_persistence as persistence
from . import aurora_intake as intake
from . import git_cycle as g
from .live_codex import check_anchor

EPISODE = "LVI-C12-PIII-D596-R2-AUTHOR-SOURCE"
PLAN = "editorial/revisions/LVI-C12-PIII-D596-AUTHOR-SOURCE/R2/revision_plan.json"
APPROVAL = "editorial/revisions/LVI-C12-PIII-D596-AUTHOR-SOURCE/R2/approval.json"
SCHEMA = "worldroot-aurora-manifestation-v1"
TOTAL = 10000

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def bind_request(root, request):
    root = Path(root)
    decl = request.get("aurora_manifestation")
    if request.get("delivery_id") != EPISODE:
        need(decl is None, "Aurora manifestation outside authorized episode")
        return None
    need(isinstance(decl, dict) and set(decl) == {"schema","cohort","planned_count","location_evidence"}
         and decl["schema"] == SCHEMA and decl["cohort"] == "aurora-g2"
         and type(decl["planned_count"]) is int and decl["planned_count"] == TOTAL,
         "Exact Aurora cohort request required")
    head = request["head"]
    need(g.load(root/"canon/HEAD.json") == head and head["sequence"] == 66
         and head["episode_id"] == "LVI-C12-PII-D595-AUTHOR-SOURCE",
         "Aurora request stale or outside approved boundary")
    plan, raw = intake.read(root, PLAN)
    approval, approval_raw = intake.read(root, APPROVAL)
    need(plan["episode_id"] == EPISODE
         and approval.get("schema") == "worldroot-aurora-r2-author-approval-v1"
         and approval.get("author_source") == "USER_MESSAGE"
         and approval.get("status") == "APPROVED_EDITORIAL_NOT_CANON"
         and approval.get("episode_id") == EPISODE
         and approval.get("head") == head["episode_id"]
         and approval.get("plan_git_blob") == intake.native.git_blob(raw)
         and approval.get("canon_promotion") is False,
         "Aurora author approval missing or mismatched")
    ev = decl["location_evidence"]
    need(isinstance(ev,dict) and set(ev) == {"episode","line","anchor","source_sha256"},
         "Exact prior Base Aurora evidence required")
    g.check_id(ev["episode"])
    closure = g.load(root/"canon/episodes"/(ev["episode"]+".json"))
    draft, manifest = g.verify_episode(root, ev["episode"])
    need(closure["sequence"] <= head["sequence"]
         and closure["story_sha256"] == manifest["original_readback_sha256"] == ev["source_sha256"],
         "Base Aurora source not closed at this HEAD")
    check_anchor(draft.prose, ev["line"], ev["anchor"])
    need("base aurora" in ev["anchor"].casefold(), "Base Aurora name not evidenced")
    records, receipt = persistence.expected(root)
    need(len(records) == TOTAL and receipt["profiles"] == TOTAL
         and receipt["manifested"] == 0 and receipt["native_collisions"] == 0,
         "Aurora prospective registry not verified")
    return {"schema":SCHEMA,"status":"PROSPECTIVE_BOUND_NOT_MANIFESTED",
            "cohort":"aurora-g2","episode":EPISODE,"head":head,
            "creator_id":"lucas","power_id":"genese","planned_count":TOTAL,
            "location_evidence":ev,"plan_sha256":persistence.sha(raw),
            "approval_sha256":persistence.sha(approval_raw),
            "roster_record_digest":receipt["record_digest"],
            "sources":receipt["sources"],"native_codex_sha256":receipt["native_codex_sha256"]}

def seal_review(binding, payload):
    review = payload.get("r33_review",{}).get("aurora_manifestation")
    need(isinstance(review,dict) and set(review) == {
         "schema","cohort","event_id","creator_id","power_id","count",
         "day","clock","location","cause","result","prose_sha256",
         "full_text_sha256","roster_record_digest","scope",
         "semantic_review_status"}, "Missing or unexpected Aurora review fields")
    prose = payload["prose"]
    full = payload["full_text"]
    day = payload["metadata"]["day"]
    clock = review["clock"]
    need(binding["status"] == "PROSPECTIVE_BOUND_NOT_MANIFESTED"
         and payload["delivery_id"] == binding["episode"] == EPISODE
         and review["schema"] == SCHEMA
         and review["cohort"] == binding["cohort"]
         and review["event_id"] == EPISODE+"-aurora-g2"
         and review["creator_id"] == binding["creator_id"] == "lucas"
         and review["power_id"] == binding["power_id"] == "genese"
         and type(review["count"]) is int and review["count"] == binding["planned_count"] == TOTAL
         and type(review["day"]) is int and review["day"] == day == binding["head"]["day"]+1
         and isinstance(clock,str) and re.fullmatch(r"(?:[01][0-9]|2[0-3])h[0-5][0-9]",clock)
         and clock <= payload["metadata"]["hour"]
         and review["location"] == "Base Aurora"
         and review["scope"] == "MANIFESTATION_ONLY_NO_RESIDENCE_OR_MEMBERSHIP"
         and review["semantic_review_status"] == "REVIEWED_CAUSE_AND_RESULT"
         and review["roster_record_digest"] == binding["roster_record_digest"],
         "Aurora count, event, creator, date, location or scope mismatch")
    need(full.startswith(prose)
         and review["prose_sha256"] == persistence.sha(prose.encode())
         and review["full_text_sha256"] == persistence.sha(full.encode()),
         "Aurora narrative digest mismatch")
    for key in ("cause","result"):
        anchor = review[key]
        need(isinstance(anchor,dict) and set(anchor)=={"line","anchor"} and isinstance(anchor["anchor"],str) and "\n" not in anchor["anchor"],
             "Exact manifestation source anchors required")
        check_anchor(prose,anchor["line"],anchor["anchor"])
    need(review["cause"]["line"] < review["result"]["line"],
         "Cause must precede manifestation result")
    need("gênese" in review["cause"]["anchor"].casefold(),
         "Cause must explicitly identify GÊNESE")
    count_text=review["result"]["anchor"].casefold()
    need(any(x in count_text for x in ("dez mil","10.000","10000")),
         "Actual ten-thousand result needs explicit literal evidence")
    return {"schema":SCHEMA,"status":"SOURCE_BOUND_DRAFT_MANIFESTATION_REVIEW",
            "binding_sha256":persistence.sha(persistence.encoded(binding).encode()),
            "review":review,"review_sha256":persistence.sha(persistence.encoded(review).encode()),
            "planned_count":TOTAL,"manifested_candidate_count":TOTAL,
            "native_persons_promoted":0,"resident_delta":0,"membership_delta":0,
            "canon_promotion":False,"semantic_certification":False}

def verify_submission(root, request, packet, payload):
    bound = bind_request(root, request)
    review = payload.get("r33_review",{}).get("aurora_manifestation")
    if bound is None:
        need(review is None and "aurora_manifestation" not in packet,
             "Unprepared Aurora manifestation review")
        return None
    need(packet.get("aurora_manifestation") == bound,
         "Aurora immutable preparation binding changed")
    return seal_review(bound,payload)
