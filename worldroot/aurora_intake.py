"""Read-only Aurora V3 prospective intake. No canonical identities or events."""
from __future__ import annotations
import argparse, collections, hashlib, json
from pathlib import Path
from . import natural_codex as native
from .live_codex import norm

BASE="editorial/codex-staging/aurora-v3/"
V2="planning/book-vi/projeto-aurora-segunda-genese-legiao-v2.json"
V3="planning/book-vi/projeto-aurora-segunda-genese-legiao-v3-delta.json"
LINEAGE="editorial/registries/genese-lineage-d579-v1.json"
TOTAL=10000
EXPECTED={"valquirias":(2000,0),"guardioes":(700,1500),"arcanos":(750,750),
          "horizonte":(400,800),"forjados":(400,800),"escudos-vida":(450,450),
          "vigias":(200,500),"academia-comando":(100,200)}
COLUMNS="reserved_id name_design gender_design division_target regime_target role_index apparent_age_design height_cm_design hair_index eyes_index complexion_index build_index voice_index strength_index challenge_index hobby_index goal_index affinity_index vocation_index named_concept_id".split()
NULL_FIELDS="canonical_id manifestation_day manifestation_event actual_name actual_gender species chronological_age residence citizenship actual_membership actual_division actual_rank actual_service_regime actual_location actual_power actual_equipment knowledge".split()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(root,path):
    root=Path(root).resolve();p=root/path
    need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root),"Unsafe or missing intake file")
    raw=p.read_bytes()
    return json.loads(raw),raw
def hash_json(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def legacy_names(root):
    """Read existing native records, approved historical overlays and staged aliases.
    No overlay switch or SQLite write. All names here are collision candidates."""
    names=set()
    def add(value):
        if isinstance(value,str) and value.strip():names.add(norm(value))
    def collect(row):
        if not isinstance(row,dict):return
        for key in ("name","id","existing_name","proposed_full_name","historical_name"):
            add(row.get(key))
        for alias in row.get("aliases",[]):
            if isinstance(alias,str):add(alias)
        identity=row.get("fields",{}).get("identity",{}).get("value")
        if isinstance(identity,str):add(identity)
        elif isinstance(identity,dict):
            for key in ("name","full_name","canonical_name"):add(identity.get(key))
    base,_=read(root,"editorial/registries/universal-codex-design-d580-v1.json")
    for row in base.get("records",[])+base.get("characters",[]):collect(row)
    manifest,_=read(root,native.MANIFEST)
    for key in ("character_overlay","world_overlay"):
        spec=manifest[key];doc,raw=read(root,spec["path"])
        need(native.git_blob(raw)==spec["git_blob"],"Active overlay digest mismatch")
        for row in doc.get("characters",[])+doc.get("records",[]):collect(row)
        for decision in doc.get("alias_decisions",[]):add(decision.get("alias"))
    for p in ("editorial/registries/r35-legacy-name-reconciliation-v11.json",
              "editorial/registries/r30-character-identity.json"):
        doc,_=read(root,p)
        for row in doc.get("roster",[])+doc.get("characters",[]):collect(row)
    return names

def expanded(row,index,named):
    """Expand one candidate; actual state never inherits design."""
    d=index["dictionaries"];v=dict(zip(COLUMNS,row));special=named.get(v["named_concept_id"])
    out={**index["profile_defaults"],"reserved_id":v["reserved_id"],"design":{
        "name":v["name_design"],"gender":v["gender_design"],"division":v["division_target"],
        "regime":d["regimes"][v["regime_target"]],"role":d["division_roles"][v["division_target"]][v["role_index"]],
        "apparent_age":v["apparent_age_design"],"height_cm":v["height_cm_design"],
        "hair":d["hair"][v["hair_index"]],"eyes":d["eyes"][v["eyes_index"]],
        "skin":d["complexion"][v["complexion_index"]],"build":d["build"][v["build_index"]],
        "voice":d["voice"][v["voice_index"]],"strength":d["strengths"][v["strength_index"]],
        "challenge":d["challenges"][v["challenge_index"]],"hobby":d["hobbies"][v["hobby_index"]],
        "goal":d["goals"][v["goal_index"]],"affinity":d["affinities"][v["affinity_index"]],
        "vocation":d["vocations"][v["vocation_index"]]},
        "named_concept":special,"scope":"AUTHOR_ONLY","not_a_native_entity":True}
    # The iconic authored concept wins over generic seed data. Do not infer
    # design age, face or precise biology where the original concept is silent.
    if special:
        out["design"]["role"]=special.get("title",special.get("epithet"))
        out["design"]["affinity"]=special["affinity"]
        out["design"]["name"]=special["name"]
        out["design"]["personality"]=special["personality"]
        out["design"]["appearance"]=special.get("appearance","PENDENTE_DEFINICAO_VISUAL")
        out["design"]["generic_seeds_are_nonbinding"]=True
    return out

def candidate_fields(p):
    """Prepare all R35 CHAR_FIELDS for a future native card, never publish one.
    Historical/current fields are explicitly unresolved, not invented facts.
    """
    d=p["design"]; n=p.get("named_concept") or {}
    source={"path":BASE+"index.json","reserved_id":p["reserved_id"],"scope":"EDITORIAL_PROSPECTIVE"}
    values={"identity":{"name_design":d["name"],"gender_design":d["gender"]},
      "lineage":"AURORA_G2_PROPOSED","origin":"GÊNESE futura, não manifestada",
      "age_apparent":d["apparent_age"],"height_cm":d["height_cm"],"body":d["build"],
      "hair":d["hair"],"eyes":d["eyes"],"skin":d["skin"],"voice":d["voice"],
      "occupation":d["vocation"],"roles":{"division_target":d["division"],"role_design":d["role"]},
      "goals":n.get("arc",n.get("trajectory",d["goal"])),"contradictions":d["challenge"],
      "preferences":d["hobby"],"attributes":d["strength"],"values":"Autonomia e liberdade",
      "wardrobe":"Identidade visual Aurora V2; design, não equipamento adquirido"}
    if n:
        values["identity"]["concept_id"]=n["proposal_id"]
        # preserve authored personality and affinity as potential, not spells learned
        values["attributes"]={"personality":n["personality"],"potential_affinity":n["affinity"]}
        for k in ("age_apparent","body","hair","eyes","skin","voice","height_cm","contradictions","preferences","occupation"):
            values.pop(k,None)
        if n.get("height_m"):values["height_cm"]=round(n["height_m"]*100)
        if n["proposal_id"]=="dravenn-tharion":values["height_cm"]=214
        if n["proposal_id"]=="aurelith-vaelora":
            values["hair"]="Cabelos castanho-escuros, tranças militares"
            values["eyes"]="Âmbar"
    fields={}
    for key in sorted(native.CHAR_FIELDS):
        v=values.get(key)
        fields[key]={"value":v if v is not None else "PENDENTE_FONTE_NAO_MANIFESTADO",
                     "status":"COMPLETADO" if v is not None else "PENDENTE_FONTE",
                     "origin":source,"scope":"AUTHOR_ONLY",
                     "justification":"Proposta para futura manifestação, não estado canônico."}
    return native.validate_fields(fields,native.CHAR_FIELDS)

def audit(root,*,check_legacy=True):
    idx,_=read(root,BASE+"index.json")
    v2,v2raw=read(root,V2);v3,_=read(root,V3);lineage,_=read(root,LINEAGE)
    need(idx["schema"]=="worldroot-aurora-prospective-roster-v1" and idx["status"]=="PREPARED_EDITORIAL_NOT_NATIVE_NOT_CANON","Invalid intake status")
    need(idx["columns"]==COLUMNS and idx["record_count"]==TOTAL and idx["canon_promotion"] is False,"Wrong roster authority")
    need(idx["base_v2"]["git_blob"]==native.git_blob(v2raw) and v3["base_v2"]==idx["base_v2"],"V2 changed")
    need(v3["target"]["new_lives"]==TOTAL and lineage["counts"]["historical_person_origins_min"]==312 and
         lineage["counts"]["after_next_person_origins_min"]==10312 and lineage["counts"]["after_next_including_niraven_min"]==10313 and
         lineage["population_guard"]["conditional_after_10000_new_residents"]==21007,"Lineage or census mismatch")
    defaults=idx["profile_defaults"]
    need(all(k in defaults and defaults[k] is None for k in NULL_FIELDS) and defaults["status"]=="PROSPECTIVE_DESIGN" and defaults["free_choice"] is True and defaults["history"]==[] and defaults["actual_relationships"]==[],"Intake contains actual state")
    doc,_=read(root,BASE+"named-concepts.json")
    named={p["proposal_id"]:p for p in doc["profiles"]}
    original={p["proposal_id"]:p for p in v2["champions"]}
    original[v2["hierarchy"]["aurelith"]["proposal_id"]]=v2["hierarchy"]["aurelith"]
    need(len(named)==11 and set(named)==set(original),"Missing named concepts")
    for k,p in named.items():
        need(p["name"]==original[k]["name"] and p["affinity"]==original[k]["affinity"] and p["canonical_id"] is None and p["history"]==[],"Named concept changed")
    legacy=legacy_names(root) if check_legacy else set()
    ids=set();names=set();named_seen=set();counter=collections.Counter();reg=collections.Counter();digests=[];collisions=[];n=0
    need(len(idx["rows_files"])==10,"Wrong chunk count")
    for i,c in enumerate(idx["rows_files"],1):
        path=BASE+f"profiles-{i:02d}.json"
        need(c["path"]==path and c["first"]==(i-1)*1000+1 and c["last"]==i*1000 and c["count"]==1000,"Chunk index invalid")
        chunk,raw=read(root,path)
        need(chunk["schema"]=="worldroot-aurora-profile-chunk-v1" and chunk["status"]=="PROSPECTIVE_ONLY" and chunk["cohort"]=="aurora-g2" and chunk["first"]==c["first"] and chunk["last"]==c["last"] and len(chunk["rows"])==1000,"Chunk content invalid")
        digests.append(hashlib.sha256(raw).hexdigest())
        for row in chunk["rows"]:
            n+=1
            need(len(row)==len(COLUMNS) and row[0]==f"aurora-g2-{n:05d}" and row[0] not in ids,"ID overlap or omitted profile")
            name=norm(row[1]);need(name and name not in names,"Duplicate proposed name")
            ids.add(row[0]);names.add(name)
            if name in legacy or norm(row[0]) in legacy:collisions.append(row[0])
            need(row[2] in ("F","M") and row[3] in EXPECTED and type(row[4]) is int and 0<=row[4]<3,"Invalid allocation")
            counter[(row[3],row[2])]+=1;reg[row[4]]+=1
            if row[-1] is not None:
                p=named.get(row[-1]);need(p is not None and row[-1] not in named_seen and p["reserved_id"]==row[0] and p["name"]==row[1] and p["gender"]==row[2] and p["division"]==row[3],"Iconic profile binding mismatch")
                named_seen.add(row[-1])
            # Validate every dictionary index and actual native field shape.
            p=expanded(row,idx,named);candidate_fields(p)
    need(n==TOTAL and len(named_seen)==11 and all((counter[(k,"F")],counter[(k,"M")])==v for k,v in EXPECTED.items()) and tuple(reg[k] for k in range(3))==(4000,3500,2500),"Allocation mismatch")
    need(not collisions,"Native name collision candidates: "+",".join(collisions[:20]))
    return {"status":"AURORA_INTAKE_PASS_NOT_NATIVE_PROMOTION","profiles":n,"named":len(named_seen),
            "full_native_field_shape":len(native.CHAR_FIELDS),"unique_names":len(names),"unique_ids":len(ids),
            "legacy_names_checked":len(legacy),"native_collisions":0,"chunks":len(digests),
            "chunk_sha256":digests,"canon_writes":0}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--archive-root",type=Path,required=True)
    print(json.dumps(audit(ap.parse_args().archive_root),sort_keys=True))
if __name__=="__main__":main()
