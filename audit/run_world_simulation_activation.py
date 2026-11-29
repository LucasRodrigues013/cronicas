"""Read-only archive validation, no literal passages or personal data in CI output."""
import argparse, collections, hashlib, json, re
from pathlib import Path
from worldroot import world_simulation as w
from worldroot import world_simulation_lifecycle as lifecycle
from worldroot.history_index import read_verified_sources
from worldroot.world_simulation_guards import population_candidates

CENSUS=re.compile(r"\b(?:censo|popula[cç][aã]o|habitantes?|residentes?|moradores?)\b",re.I)
SCALE=re.compile(r"\d|cem mil|milh[ãõ]|mil\b|centenas|dezenas",re.I)
QUAL=re.compile(r"capacidade|proje[cç]|meta|futur|estim|planejad|hip[oó]t|poderia|poss[ií]vel",re.I)
CITY=re.compile(r"tr[eê]s arcos|horizonte aberto",re.I)
def scan(lines, ident, *, exact_canon):
    candidates=[]
    for i,line in enumerate(lines,1):
        if not CENSUS.search(line) or not SCALE.search(line): continue
        context=" ".join(lines[max(0,i-3):i+2])
        if not CITY.search(context): continue
        numeric=population_candidates([line])
        candidates.append({"source":ident,"line":i,"line_sha256":hashlib.sha256(line.encode()).hexdigest(),
            "numbers":[x["value"] for x in numeric],"qualified":bool(QUAL.search(line)),
            "source_kind":"CANONICAL_LITERAL" if exact_canon else "LEGACY_UNREVIEWED"})
    return candidates
def run(root):
    head=w.read(root/"canon/HEAD.json"); spec=lifecycle.specification(root)
    assert spec is not None
    assert w.head_ref(head)==spec["verified_head"]
    target=spec["start_after"]
    meta=w.read(root/"episodes"/target["episode_id"]/"draft/checkpoint_candidato.json")
    proposed=dict(w.head_ref(head),episode_id=target["episode_id"],sequence=target["sequence"],
        day=meta["day"],hour=meta["hour"],closure_sha256="0"*64)
    model=lifecycle.model(root,spec,proposed)
    state=w.initial(model)
    later=dict(proposed,episode_id="AUDIT_ONLY",sequence=proposed["sequence"]+1,day=proposed["day"]+7)
    next_state,events=w.advance(model,state,later)
    assert next_state["metrics"]["tres-arcos"]["population"] is None
    assert next_state["metrics"]["forja-aurora"]["engineering_work"]>next_state["metrics"]["vale-dos-oficios-baixos"]["archive_work"]
    assert not (root/w.BASE/"config.json").exists()
    manifest,sources=read_verified_sources(root)
    legacy=[]
    for src,raw in sources:
        legacy+=scan(raw.splitlines(),src["source_name"],exact_canon=False)
    canonical=[]; count=0; seq=[]
    for p in sorted((root/"canon/episodes").glob("*.json")):
        r=w.read(p)
        if r["sequence"]>head["sequence"]:continue
        literal=root/"episodes"/r["episode_id"]/"draft/narrativa_integral.md"
        raw=literal.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==r["story_sha256"]
        canonical+=scan(raw.decode().splitlines(),r["episode_id"],exact_canon=True)
        count+=1;seq.append(r["sequence"])
    assert len(seq)==len(set(seq)) and max(seq)==head["sequence"]
    out={"status":"ARCHIVE_PREACTIVATION_PASS","head_day":head["day"],"head_sequence":head["sequence"],
        "legacy_sources_verified":len(sources),"legacy_bytes_verified":manifest["total_source_bytes"],
        "canonical_packages_verified":count,"canonical_sequences":sorted(seq),
        "staged_entities":len(model["entities"]),"staged_rules":len(model["rules"]),
        "frozen_artifacts":len(spec["frozen_git_blobs"]),
        "preview_days":7,"preview_events":len(events),
        "preview_work_blocks":{e:{m:v for m,v in row.items() if m.endswith("_work")} for e,row in next_state["metrics"].items()},
        "population_unknown":True,"population_candidate_counts":{"legacy":len(legacy),"canon":len(canonical)},
        "canonical_population_candidate_locations":canonical[:100],
        "legacy_numeric_candidate_locations":[x for x in legacy if x["numbers"] and not x["qualified"]][-35:],
        "note":"Numeric hits are review candidates, not censuses. No story, choice or canonical file modified."}
    print(json.dumps(out,ensure_ascii=False,sort_keys=True))
    return out
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive-root",type=Path,required=True)
    run(p.parse_args().archive_root)
