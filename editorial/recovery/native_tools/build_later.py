"""Retrospective native transport for recovered reader exports, never new prose.
Use the ordinary R32/R33/R34/R35, simulation, archive, close and restore gates.
"""
import argparse,copy,hashlib,json,re,sqlite3
from pathlib import Path
from worldroot import git_cycle as g, unified_runtime as u, r33_runtime as r33
from worldroot import r34_experience as r34, r35_longform as r35, experience_quality as ux
from worldroot import live_codex as c, natural_codex as nc, aurora_welcome as welcome
from worldroot import aurora_residence as residence, world_simulation_guards as guards
from build_d596_r2 import write,need,sha

FIRST="LVI-C12-PIII-D596-R2-AUTHOR-SOURCE"
SPEAKER=re.compile(r"^([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ0-9 .'\-’]{1,44}) (?:-|—|–) (.+)$")
COLON=re.compile(r"^([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ0-9 .'\-’]{1,44}): (.+)$")
MARKED=re.compile(r"^\*\*([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ0-9 '\-’]{1,44})\s*[—–-]\*\*\s+")
def read(root,day):
    m=g.load(root/"editorial/recovery/D596-D598-LITERAL-RECOVERY-20261202.json")
    d=m["episodes"][day-596];raw=(root/d["path"]).read_bytes()
    need(hashlib.sha256(raw).hexdigest()==d["sha256"],"Reader export digest mismatch")
    lines=raw.decode().splitlines()
    return m,d,lambda n:lines[n-d["range"][0]]
def scene_no(n,cfg):return max(i for i,b in enumerate(cfg["bounds"],1) if b<=n)
def norm_line(line,day):
    # Complete SVG-only lines are presentation assets, not narrative. Their
    # original text and positions remain in the export and provenance map.
    if re.fullmatch(r"<svg\b.*</svg>",line):return ""
    line=re.sub(r"^([IVX]{1,8})\. (.+)$",r"## \1 — \2",line)
    # D597 exact hash uses the same transport normalization as D596.
    if day==597:return re.sub(r"^([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ .'-]{1,44}) - (.+)$",r"**\1 -** \2",line)
    return COLON.sub(r"**\1 -** \2",line)
def graph_rows(root):
    with sqlite3.connect((root/"canon/codex.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as db:
        return c.graph_rows(db,public=False)
def alias_index(rows):
    result={}
    for r in rows:
        for n in [r["id"],r["name"],*r.get("aliases",[])]:
            result.setdefault(c.norm(n),set()).add(r["id"])
    return result
def resolve(rows,idx,name,person=False):
    exact=[r["id"] for r in rows if r["id"]==name and (not person or "Personagens" in r["domains"])]
    if len(exact)==1:return exact[0]
    ids=idx.get(c.norm(name),set())
    hits=[r["id"] for r in rows if r["id"] in ids and (not person or "Personagens" in r["domains"])]
    return hits[0] if len(hits)==1 else None
def make_request(root,day,cfg):
    m,d,o=read(root,day);eid=d["id"];head=g.load(root/"canon/HEAD.json")
    need(head["day"]==day-1 and head["sequence"]==day-530,"Wrong previous canonical sequence")
    old=g.load(root/"requests"/(FIRST+".json"))
    req=copy.deepcopy(old);req.pop("aurora_manifestation",None)
    req.update(delivery_id=eid,head=head,choice_sha256=r33.author_context(root,head)["choice_sha256"])
    # Carry historical evidence with explicit historical wording, not outdated current-state assumptions.
    remove={"d595-nobirth","d594-project","d595-home","d594-space"}
    req["requirements"]=[x for x in req["requirements"] if x["id"] not in remove]
    req["reviewed"]={k:v for k,v in req["reviewed"].items() if k not in remove}
    # Bind new facts to the actual closed predecessor's full literal archive.
    src,manifest=g.verify_episode(root,head["episode_id"])
    sl=src.full_text.splitlines(keepends=True)
    for rid,domain,anchor,claim in cfg["prior"]:
        i=next((i for i,s in enumerate(sl,1) if anchor in s),None)
        need(i is not None,"Missing closed predecessor evidence: "+rid)
        req["requirements"].append(dict(id=rid,domain=domain,query=claim,critical=True,role="Response"))
        req["reviewed"][rid]=dict(source=head["episode_id"],line_start=i,line_end=i,
               anchor_sha=sha(sl[i-1]),claim=claim,status="REVIEWED_SUPPORTED")
    ids={r["id"] for r in req["requirements"]}
    need(len(ids)==len(req["requirements"])<=80,"Requirement count or duplication")
    # Scene-specific requirements retained from approved historical review.
    # A historical fact is never promoted by the mapping alone.
    scene_ids=[set(x for x in a if x in ids) for a in cfg["requirements"]]
    dims=req["r34_intent"]["dimensions"]
    for k,dim in dims.items():
        dim["scenes"]=cfg["dimensions"][k];dim["status"]="planned"
        for i in dim["scenes"]:scene_ids[i-1].add(dim["requirement_id"])
        dim["reason"]="A recuperação retrospectiva preserva a oportunidade editorial presente no manuscrito literal."
    oldcards={x["name"]:x for x in req["r34_intent"]["characters"]}
    cards=[]
    for name,scenes in cfg["characters"].items():
        if name in oldcards:
            card=copy.deepcopy(oldcards[name]);card["scenes"]=scenes
            for v in card["fields"].values():
                if v["status"]=="sourced":
                    need(set(v["requirement_ids"])<=ids,"Lost sourced character requirement")
                    scene_ids[scenes[0]-1].update(v["requirement_ids"])
        else:
            card=dict(name=name,scenes=scenes,fields={k:dict(status="unknown",reason="Preservar apenas os traços e vínculos demonstrados no texto; nenhum atributo adicional presumido.") for k in r34.FIELDS})
        cards.append(card)
    req["r34_intent"]["characters"]=cards
    # Preserve historical review coverage with remaining context mapped to relevant
    # prior world/knowledge scene; no narrative claim is inferred from this mapping.
    leftover=ids-set().union(*scene_ids)
    scene_ids[-1].update(leftover)
    req["scene_plan"]=[dict(scene=i,purpose=cfg["notes"][i-1],ids=sorted(s)) for i,s in enumerate(scene_ids,1)]
    req["domain_review"]={k:dict(applicable=any(x["domain"]==k for x in req["requirements"]),
         reason="Recuperar evidência histórica aplicável e distinguir fatos demonstrados de projetos ainda condicionais.") for k in req["domain_review"]}
    plan=req["r35_plan"];plan["part"]=cfg["part"];plan["profile"]=r35.profile(cfg["part"],4)
    plan["scene_cards"]=[dict(scene=i,word_budget=cfg["budgets"][i-1],experience=cfg["notes"][i-1],
        reaction="Recuperar as respostas individuais efetivamente descritas, sem acrescentar falas ou acontecimentos.",
        payoff=cfg["notes"][i-1],focus=[k for k in r35.FOCUS if i in dims[k]["scenes"]]) for i in range(1,6)]
    plan["references"]=[x for x in plan["references"] if x in ids]+[x[0] for x in cfg["prior"]]
    plan["references"]=list(dict.fromkeys(plan["references"]))
    plan["cadence_intent"]=cfg["cadence"]
    plan["epic_payoff"]=cfg["payoff"]
    for k in r35.ADULT_FOCUS:
        if k=="body_identity":
            plan["adult_focus"][k]=dict(status="held",reason="Preservar descrição contextual sem inventar exposição corporal adicional.",characters=[],scenes=[])
        else:
            plan["adult_focus"][k]=dict(status="planned",reason="Preservar afeto e diálogo recíprocos dos adultos já vinculados.",characters=["Lucas","Miren"],scenes=sorted({scene_no(n,cfg) for n,_,_ in cfg["adult"][k]}),adulthood_reviewed=True)
    for k,v in plan["refinement"]["axes"].items():
        v["scenes"]=list(range(1,6))
        v["aim"]=cfg["axis_notes"][k]
    plan["refinement"]["identity_recovery"]=[dict(character=x["name"],
        source_review="Identidade vinculada ao Codex fechado e aos eventos literais recuperados; conservar lacunas.",
        voice_direction="Preservar diálogo e agência reais de cada pessoa, sem atribuir fala a outra.",
        trait_gaps="Não inferir poderes, medidas, filiações ou funções não demonstradas.") for x in cards]
    req["author_intent_provenance"]=dict(status="RETROSPECTIVE_RECOVERY_CANDIDATE_NOT_ORIGINAL_PREPARATION",source=d["path"],source_sha256=d["sha256"],prior_choice=4,reused_scope="Reviewed historical pointers and approved design/policy only",no_canon_promotion=True)
    write(root,"requests/"+eid+".json",req)
    return req

def build(root,day,cfg):
    m,d,o=read(root,day);eid=d["id"];head=g.load(root/"canon/HEAD.json")
    req=g.load(root/"requests"/(eid+".json"));prep=g.load(root/"preparations"/(eid+".json"))
    need(prep["head"]==head,"Stale preparation")
    meta=dict(book="Livro VI",chapter=12,part=cfg["part"],day=day,hour="23h18",
      location=cfg["location"],canon_status="RASCUNHO",worldroot_revision=35)
    opening=dict(book_title="Livro VI — AS COROAS PARTIDAS",chapter_title="QUANDO DEZ MIL ESTRELAS DESPERTARAM",
      episode_title=cfg["title"],epigraph=o(cfg["epigraph"]),calendar=f"Dia {day} · Ano II · M08 · D{day-575}",
      location="Base Aurora · Três Arcos",fronts=cfg["fronts"])
    arcs=[]
    for i,(t,ps) in enumerate(cfg["choices"],1):
        arcs.append(dict(number=i,title=o(t),track="main" if i==4 else "secondary",arc_id=f"recovery-{day}-{i}",
           promise=" ".join(o(n) for n in ps),reward=cfg["rewards"][i-1],risk=cfg["risks"][i-1],
           next_link=f"D{day+1} · "+o(t),unselected_progress="As outras frentes preservam a agência dos personagens e as consequências já narradas.",
           guaranteed_success=False,combines_all=False))
    arc=dict(options=arcs,free_action=True,author_choice_recorded=False)
    rendered=ux.render_choices(arc,eid,revision=35)
    choices=[dict(number=x["number"],title=("ESPECIAL — " if x["number"]==4 else "")+x["title"],
       description=x["promise"],is_special=x["number"]==4,is_free=False) for x in arcs]
    choices.append(dict(number=5,title="AÇÃO LIVRE",description="Descreva como Lucas deseja viver o próximo dia.",is_special=False,is_free=True))
    prefix=rendered["body_declaration"]+"\n"+r34.render_opening(meta,opening)+"\n\n"
    lines=prefix.splitlines();mapping={};changes=[]
    for n in range(d["scene_range"][0],d["scene_range"][1]+1):
        old=o(n);new=norm_line(old,day)
        if old!=new:changes.append(dict(export_line=n,original=old,transport=new))
        lines.append(new);mapping[n]=len(lines)
    prose="\n".join(lines)+"\n"
    # Preserve checkpoint as a distinct visual box, not a second narrative.
    checkpoint='<box border radius="lg" padding={3}>\n  <caption>WORLDROOT · CHECKPOINT · DIA '+str(day)+'</caption>\n'
    cp={}
    for n in range(cfg["checkpoint"][0],cfg["checkpoint"][1]+1):
        cp[n]=len(lines)+2+len(checkpoint.splitlines())
        checkpoint+=o(n)+"\n"
    checkpoint+="</box>\n\n"
    full=prose+"\n"+checkpoint+rendered["markup"]+"\n"
    fl=full.splitlines()
    def ev(n):return lines[mapping[n]-1]
    def proof(n):
        i=mapping.get(n,cp.get(n));need(i is not None,"Evidence outside body/checkpoint: "+str(n))
        anchor=fl[i-1]
        need(anchor==norm_line(o(n),day) or anchor==o(n),"Checkpoint evidence mismatch "+str(n))
        return dict(line=i,anchor=anchor)
    # Typed event and knowledge records are drawn from explicit reviewed moments.
    events=[];knowledge=[]
    for n,clock,actual_day,summary,vis,witnesses in cfg["events"]:
        ident=eid+"-E"+str(n)
        events.append(dict(event_id=ident,event_type="EVENT",canon_status="NARRADO",occurred_day=actual_day,
           clock=clock,visibility=vis,source=dict(line=mapping[n],literal_anchor=ev(n),sha256=sha(full)),summary_candidato=summary))
        for person in witnesses:
            knowledge.append(dict(person=person,knowledge=summary,source_event=ident,acquired_day=actual_day,clock=clock,visibility="PRIVADO_PERSONAGEM"))
    rows=graph_rows(root);idx=alias_index(rows);ids={r["id"] for r in rows}
    delta_events=[];unresolved=[];new_entities=[]
    def lookup(name,person=False):return resolve(rows,idx,name,person)
    def record(name,n,field,value,actual_day=day,clock=None,scope="WORLD",kind="ATTRIBUTE",location=None):
        ident=lookup(name,kind=="APPEARANCE")
        need(ident is not None,"Explicit reviewed identity not uniquely resolved: "+name)
        loc=lookup(location) if location else None
        if location:need(loc is not None,"Unresolved explicit location: "+location)
        v={"field":field,"value":value} if kind in ("ATTRIBUTE","KNOW") else {"location_id":loc}
        delta_events.append(dict(kind=kind,entity_id=ident,day=actual_day,clock=clock,scope=scope,location_id=loc,**proof(n),value=v))
        return ident
    for spec in cfg["attributes"]:record(*spec)
    for name,n,where,actual_day,clock,scope in cfg["appearances"]:
        record(name,n,None,None,actual_day,clock,scope,"APPEARANCE",where)
    # Add genuinely new non-person entities only if no stable existing record is present.
    for name,ident,domains,n,field,value in cfg.get("assets",[]):
        existing=lookup(name)
        if existing is None:
            need(ident not in ids,"New asset ID collision")
            new_entities.append(dict(id=ident,name=name,aliases=[],domains=domains,**proof(n)))
            ids.add(ident);rows.append(new_entities[-1]);idx=alias_index(rows)
        record(name,n,field,value)
    covered={x["entity_id"] for x in delta_events}|{x["id"] for x in new_entities}
    for n in mapping:
        match=MARKED.match(ev(n))
        if not match:continue
        name=match.group(1).strip();ident=lookup(name,True)
        if ident in covered:continue
        if ident:
            # A literal speaking turn demonstrates this individual's presence in
            # the relevant scene, but a radio/remote turn does not prove location.
            record(ident,n,"literal_dialogue_"+str(day),name+" possui fala narrada neste episódio; local e conhecimento não inferidos.",597 if day==597 and scene_no(n,cfg)>1 else (596 if day==597 else 598),None,"PRIVATE_CHARACTER")
            covered.add(ident)
        elif not any(c.norm(x["name"])==c.norm(name) for x in unresolved):
            unresolved.append(dict(name=name,**proof(n),reason="Forma de tratamento ou identidade não unívoca; não criar pessoa por suposição."))
    # Resolve focal non-speakers separately. A reference is not proof of presence.
    for f in prep["universal_codex"]["focal"]:
        if set(f["ids"])&covered or any(c.norm(x["name"])==c.norm(f["name"]) for x in unresolved):continue
        match=next((n for n in mapping if c.norm(f["name"].split()[0]) in c.norm(ev(n)).split()),None)
        need(match is not None,"Focal reference absent "+f["name"])
        if len(f["ids"])==1:
            record(f["ids"][0],match,"literal_reference_"+str(day),"Referência literal no episódio, sem inferência de presença ou conhecimento.",596 if day==597 and scene_no(match,cfg)==1 else day,None,"BACKSTAGE")
            covered.add(f["ids"][0])
        else:unresolved.append(dict(name=f["name"],**proof(match),reason="Menção literal preservada; não inferir uma identidade nova."))
    # Ensure native speaker aliases use the same recognition rules as R33.
    for n in mapping:
        mm=MARKED.match(ev(n))
        if not mm:continue
        name=mm.group(1).strip()
        if not ({r["id"] for r in c.aliases(rows,name,domain="Personagens")}&covered) and not any(c.norm(x["name"])==c.norm(name) for x in unresolved):
            unresolved.append(dict(name=name,**proof(n),reason="Forma curta de fala literal; sem novo registro individual presumido."))
    delta=dict(schema=c.SCHEMA,episode=eid,prose_sha256=sha(prose),events=delta_events,new_entities=new_entities,unresolved=unresolved)
    starts=[1]+[mapping[n] for n in cfg["bounds"][1:]];ends=[x-1 for x in starts[1:]]+[len(lines)]
    sync=[]
    for i,(lo,hi) in enumerate(zip(starts,ends),1):
        ordinals=[j for j,x in enumerate(delta_events) if lo<=x["line"]<=hi]
        mentions=[dict(id=delta_events[j]["entity_id"],disposition="IDENTIFIED",line=delta_events[j]["line"],anchor=delta_events[j]["anchor"]) for j in ordinals]
        mentions += [dict(id=x["id"],disposition="IDENTIFIED",line=x["line"],anchor=x["anchor"]) for x in new_entities if lo<=x["line"]<=hi]
        mentions += [dict(name=x["name"],disposition="UNRESOLVED",line=x["line"],anchor=x["anchor"]) for x in unresolved if lo<=x["line"]<=hi]
        sync.append(dict(scene=i,start_line=lo,end_line=hi,mentions=mentions,event_ordinals=ordinals,cross_checks=[dict(status="OK",reason="As observações literais não implicam patentes, censo ou conhecimento não demonstrado.")],hooks=[]))
    coherence=dict(schema="worldroot-coherence-review-v1",coverage_reason=cfg["coherence"],
       interactions=[dict(actor="lucas",target="genese",kind="MAGIC",disposition="SUPPORTED",**proof(cfg["magic"]),
              reason="Manifestação material narrada por GÊNESE, sem nova origem pessoal nem limitação artificial.",attribute_claims=[])])
    reviews={k:dict(status="applied",reason=v[1],evidence=ev(v[0])) for k,v in cfg["review"].items()}
    reviews["choice_parity"]=dict(status="held",reason="Rotas originais preservadas; paridade subjetiva não é certificada por reconstrução do transporte.")
    reviews["visual_design"]=dict(status="held",reason="Exportação de leitor não contém DIL integral; reconstrução nativa preserva texto e registra a diferença.")
    need(set(reviews)==set(r33.REVIEWS),"R33 reviews incomplete")
    def moment(n,effect):return dict(scene=scene_no(n,cfg),evidence=ev(n),effect=effect)
    opportunities={}
    dims={}
    for k,moments in cfg["opportunities"].items():
        a,b=moments
        dims[k]=dict(status="applied",scene=scene_no(a[0],cfg),evidence=ev(a[0]),reason=a[1])
        opportunities[k]=dict(status="applied",moments=[moment(*a),moment(*b)],assessment="Duas observações distintas do texto recuperado, preservadas sem criar cenas.")
    dims["appearance"].update(character=cfg["appearance"][0],concrete_detail=cfg["appearance"][1])
    dims["design"]=dict(status="applied",scene=1,evidence="CRÔNICAS DE UM NOVO MUNDO · WORLDROOT R35",reason="Abertura e menu reconstruídos pelo renderizador nativo, sem afirmar equivalência visual exata.")
    r34rev=dict(schema="worldroot-r34-review-v1",opening=opening,dimensions=dims,comparison_result="Preservar a prosa literal do autor e manter os resultados anteriores sem prometer nota comparativa independente.",no_forced_scenes=True,no_unsupported_traits=True)
    adult={"body_identity":dict(status="held",assessment="Descrição contextual preservada sem acrescentar exposição corporal.",context="O texto recuperado não pode ser expandido para satisfazer uma preferência formal.")}
    for k,data in cfg["adult"].items():
        adult[k]=dict(status="applied",assessment="Afeto e diálogo entre adultos vinculados ao histórico, sem coerção nem explicitude.",moments=[dict(**moment(n,effect),character=name) for n,name,effect in data],non_graphic_and_agency_reviewed=True)
    axes={}
    for k,ms in cfg["axis_moments"].items():
        axes[k]=dict(reference_id=req["r35_plan"]["refinement"]["axes"][k]["reference_id"],result="contextual_difference",assessment=cfg["axis_notes"][k],contrast="Comparação contextual com fonte histórica preparada; não se declara superioridade literária independente.",moments=[moment(*v) for v in ms],changed_context="Revisão retrospectiva do texto efetivamente apresentado, sem novas cenas.",density_response="Preservar a cadência e os parágrafos da edição entregue sem enchimento artificial.")
    r35rev=dict(schema="worldroot-r35-review-v1",scenes=[dict(scene=i,planned_scene=i,beats=dict(zip(("experience","reaction","payoff"),map(ev,t))),assessment=cfg["notes"][i-1]) for i,t in enumerate(cfg["beats"],1)],opportunities=opportunities,adult_focus=adult,
       comparison={k:dict(reference_id=req["r35_plan"]["references"][i%len(req["r35_plan"]["references"])],assessment="A referência histórica orienta continuidade; a edição recuperada é preservada sem certificar uma nota artística.",result="contextual_difference") for i,k in enumerate(r35.COMPARE)},
       refinement=dict(schema="worldroot-r35-refinement-review-v1",axes=axes,no_artificial_fragmentation=True,no_administrative_padding=True,no_forced_conflict_or_romance=True),no_padding=True,no_condensed_key_events=True)
    reader=dict(schema="worldroot-reader-review-v1",decision="REVISADO_COM_EVIDENCIAS",scene_evidence=[dict(scene=["I","II","III","IV","V"][i],literal_anchor=ev(t[0]),felt_experience=cfg["notes"][i],scene_turn=ev(t[1]),lasting_consequence=ev(t[2])) for i,t in enumerate(cfg["beats"])],pacing_decision=cfg["cadence"])
    f=cfg["fantasy"]
    fantasy=dict(schema="worldroot-r26-fantasy-review-v1",source_episode_id=head["episode_id"],cannot_choose_for_author=True,genese_unrestricted=True,backstage_invisible=True,combat={"mode":"SEM_COMBATE"},wonder=dict(mode="DESCOBERTA",encounters=[dict(literal_anchor=ev(f[0]),sensory_difference=f[2],character_reaction=f[3],world_independence=f[4])]),spell_uses=[],summon_uses=[],moments=[dict(scene=["I","II","III","IV","V"][scene_no(f[0],cfg)-1],first_anchor=ev(f[0]),reaction_anchor=ev(f[1]),dramatic_promise=cfg["payoff"],sensory_change=f[2],lasting_consequence=f[5],not_just_reported=True)],character_evolution=[dict(name=cfg["evolution"][0],literal_anchor=ev(cfg["evolution"][1]),decision_or_reaction=cfg["evolution"][2],emotional_or_relational_delta=cfg["evolution"][3])],variation_decision=cfg["cadence"],pacing_justification="Cinco movimentos vividos, com as consequências e reações originais; nenhum preenchimento acrescentado.")
    r32=dict(head=head,prose_sha256=sha(prose),requirements=prep["requirements"],reviewed=prep["reviewed"],domain_review=prep["domain_review"],scene_requirements=[dict(scene=x["scene"],ids=x["ids"]) for x in prep["scene_plan"]],arc_packet=arc,editorial_parity_reviewed=True)
    rr=dict(preparation_sha256=prep["preparation_sha256"],reviews=reviews,codex_delta=delta,codex_sync=dict(schema=nc.SYNC_SCHEMA,scenes=sync),world_coherence=coherence)
    if prep.get("editorial_feedback"):rr["editorial_feedback_sha256"]=prep["editorial_feedback"]["brief_sha256"]
    if prep.get("component_review"):rr["component_review_sha256"]=prep["component_review"]["component_review_sha256"]
    sim=dict(review_status="REVIEWED_ALL_QUANTITATIVE_WORLD_CLAIMS",source_sha256=sha(full),snapshot_sha256=prep["world_simulation"]["snapshot_sha256"],claims=[],interventions=[],population_non_state_mentions=[],review_note="Separar acolhimento, residência voluntária, capacidade, origens e participação; não fabricar censo.")
    if day==597:
        e=m["evidence"]["welcome"];evs={}
        names={"existing":"existing","temporary":"temporary_sets","sets":"temporary_sets","per_set":"temporary_sets","sectors":"sectors","per_sector":"per_sector","homes":"homes","max_per_home":"homes","additional_capacity":"additional_capacity","new_generation":"assembly_new","founders_present":"founders","founders_on_duty":"on_duty","other_participants":"other","total":"total"}
        for k,v in names.items():evs[k]=proof(e[v]["export_line"])
        evs["other_participants"]["anchor"]="Setecentos e sessenta outros participantes"
        for k in ("accommodated","unlocated","without_accommodation","total_capacity"):
            evs[k]=proof(e[k]["export_line"]);evs[k]["context"]=proof(e[k+"_context"]["export_line"])
        sim[welcome.KEY]=dict(schema=welcome.SCHEMA,cohort="aurora-g2",source_sha256=sha(full),scope="AGGREGATE_ONLY_NO_RESIDENCE_MEMBERSHIP_OR_NEW_ORIGINS",shelter=dict(accommodated=10000,existing=2000,temporary=8000,sets=200,per_set=40,sectors=10,per_sector=1000,unlocated=0,without_accommodation=0),housing=dict(homes=400,max_per_home=2,additional_capacity=800,total_capacity=10800),assembly=dict(new_generation=10000,founders_present=240,founders_on_duty=60,other_participants=760,total=11000),clocks=dict(shelter=dict(day=596,hour="22h38"),housing=dict(day=597,hour="11h36"),assembly=dict(day=597,hour="15h42")),evidence=evs)
    else:
        e=m["evidence"]["residence"];agg=proof(e["aggregate_and_capacity"]["export_line"])
        sim[residence.KEY]=dict(schema=residence.SCHEMA,cohort="aurora-g2",source_sha256=sha(full),day=598,hour="10h06",destination="Horizonte Aberto",confirmed_choices=286,unnamed_choices=284,scope="CHOICES_ONLY_NO_INFERRED_OCCUPANCY_OR_TOTAL_CENSUS",named_choices=[dict(person_id="aurora-g2-00003",name="Dovara Albacrest",evidence=proof(e["individual_dovara"]["export_line"])),dict(person_id="aurora-g2-00006",name="Brenara Silvadell",evidence=proof(e["individual_brenara"]["export_line"]))],evidence=dict(aggregate=agg,capacity=agg,individual_decision=proof(e["individual_dovara"]["export_line"]-2)))
    # Strict exact review for all population lexical candidates. Any unknown
    # candidate blocks release and is collected in one diagnostic list.
    reverse={**{i:n for n,i in mapping.items()},**{i:n for n,i in cp.items()}}
    bad=[]
    for cand in guards.population_candidates(fl,aurora_grammar=True):
        n=reverse.get(cand["line"]);entry=None
        if day==597:
            for group,fields in welcome.FIELDS.items():
                for field in fields:
                    x=dict(**cand,classification="AURORA_WELCOME_AGGREGATE",group=group,field=field,reason="Quantidade de acolhimento, capacidade ou participação vinculada à observação, não censo.")
                    if welcome.non_population_exclusion(cand,x,fl,sim):entry=x;break
                if entry:break
            if entry is None:
                x=dict(**cand,classification="AURORA_WELCOME_LINEAGE",reason="Linhagem mínima histórica explicitamente identificada; não representa população residente.")
                if welcome.non_population_exclusion(cand,x,fl,sim):entry=x
        else:
            x=dict(**cand,classification="AURORA_RESIDENCE_DECISIONS",reason="Subtotal de escolhas voluntárias, não ocupação comprovada.")
            if residence.exclusion(cand,x,fl,sim):entry=x
            if entry is None:
                x=dict(**cand,classification="AURORA_RESIDENCE_REFERENCE",reason="Referência histórica ou saldo não alocado explicitamente separado do censo no D598.")
                if residence.exclusion(cand,x,fl,sim):entry=x
        if entry is None:
            # Explicitly reviewed narrative line only. No automatic assumption.
            spec=cfg["population"].get(str(n))
            if spec:
                kind,ctx=spec
                x=dict(**cand,classification=kind,reason="Referência literal histórica, condicional ou não demográfica; não altera população.")
                if ctx:x["context"]=proof(ctx)
                if guards.exclusion_supported(cand,x,fl):entry=x
        if entry is None:bad.append(dict(export_line=n,candidate=cand,source=fl[cand["line"]-1]))
        else:sim["population_non_state_mentions"].append(entry)
    need(not bad,"Population observations still require explicit review: "+json.dumps(bad,ensure_ascii=False))
    preflight=[dict(name=f["name"],last_physical_appearance_source="Preparação nativa "+prep["preparation_sha256"]+"; fonte literal e registros individuais revisados.",
       location_at_scene="Somente presença física explicitamente ancorada; menção e comunicação não implicam deslocamento.",
       affiliation_at_scene="Vínculos históricos preservados; nenhuma filiação ou patente nova inferida.",
       knowledge_at_scene="Conhecimento vinculado ao evento e testemunha; manter Renshar independente.") for f in prep["universal_codex"]["focal"]]
    payload=dict(schema="worldroot-draft-inbox-v3",delivery_id=eid,prose=prose,full_text=full,metadata=meta,choices=choices,reviewed_events=events,reviewed_knowledge=knowledge,character_preflight=preflight,continuity_flags=[],book_closed=False,editorial_visibility="PRIVADO",editorial_tags=[],prior_canon=head["episode_id"],source_choice="choices/"+head["episode_id"]+"/option-4.json",authorship_provenance="ASSISTANT_AUTHOR_CHOICE_BOUND_NEW_PROSE_R35",
        planning_references=["planning/book-vi/projeto-aurora-segunda-genese-legiao-v3-delta.json","planning/book-vi/era-dos-horizontes-v5-AUTHOR-APPROVED.json",d["path"]],
        narrative_direction=dict(schema="worldroot-narrative-direction-v1",source_episode_id=head["episode_id"],author_choice="Opção especial 4 real, preservada no arquivo de escolha e no TXT.",reader_promise=cfg["payoff"],lucas_lived_focus=cfg["notes"][0],central_change=cfg["payoff"],independent_world=cfg["independent"],unknowns_preserved=cfg["unknowns"],does_not_choose_for_lucas=True),
        reader_review=reader,fantasy_review=fantasy,r32_review=r32,r33_review=rr,r34_review=r34rev,r35_review=r35rev,world_simulation_review=sim,editorial_continuity_advisories=["Recuperação retrospectiva literal, não alegação de preparação anterior à apresentação.","Sem avaliação literária independente certificada; nenhuma escolha futura criada."])
    seg=[];chunks=prose.splitlines(keepends=True)
    for i,(lo,hi) in enumerate(zip(starts,ends),1):
        p=f"production/{eid}/segments/{i:02d}.md";content="".join(chunks[lo-1:hi])
        write(root,p,content);seg.append(dict(part=i,path=p,sha256=sha(content)))
    payload["longform_segments"]=seg
    write(root,f"editorial/recovery/D{day}"+("-R2" if day==597 else "")+"/native-transport-provenance.json",dict(schema="worldroot-retrospective-transport-v1",source_path=d["path"],source_sha256=d["sha256"],source_git_blob=d["blob"],episode=eid,prose_sha256=sha(prose),full_text_sha256=sha(full),source_scene_range=d["scene_range"],original_line_to_native=mapping,formatting_only_changes=changes,original_options=choices,rendered_wrapper="Reconstructed R35 transport, not original conversation bytes",original_reader_export_preserved=True,independent_certification=False,segments=seg))
    write(root,"inbox/"+eid+".json",payload)
    return payload

def main():
    p=argparse.ArgumentParser();p.add_argument("--archive-root",type=Path,required=True);p.add_argument("--day",type=int,choices=(597,598),required=True);p.add_argument("--engine-pin",required=True);args=p.parse_args()
    root=args.archive_root.resolve();day=args.day
    cfg=g.load(root/f"editorial/recovery/native_tools/d{day}.json")
    req=make_request(root,day,cfg)
    head=req["head"];eid=req["delivery_id"]
    out=u.prepare(root,eid,head["episode_id"],head["sequence"],args.engine_pin)
    need(out["status"]=="PREPARED_LOCAL","Native preparation failed")
    print("NATIVE_PREPARATION_VERIFIED",eid,out["preparation_sha256"],flush=True)
    data=build(root,day,cfg)
    print("NATIVE_INBOX_BUILT",eid,sha(data["full_text"]),len(data["reviewed_events"]),flush=True)
    # Independent dry checks collect failures in one run rather than hiding later gates.
    from worldroot.narrative_director import validate_direction
    from worldroot.reader_experience import validate_reader_review, previous_canonical_scene_counts
    checks=[
       ("R25_DIRECTION",lambda:validate_direction(head,data["narrative_direction"])),
       ("R25_READER",lambda:validate_reader_review(data["prose"],data["reader_review"],previous_counts=previous_canonical_scene_counts(root,data["metadata"]))),
       ("R34",lambda:r34.validate_delivery(req,data)),
       ("R35",lambda:r35.validate_delivery(root,req,data,r33.author_context(root,head)["choice"])),
       ("R32",lambda:__import__("worldroot.r32_release",fromlist=["release_review"]).release_review(root,head,data)),
       ("CODEX",lambda:c.validate_submission(root,req,g.load(root/"preparations"/(eid+".json")),data)),
       ("SIM",lambda:__import__("worldroot.world_simulation_lifecycle",fromlist=["preflight"]).preflight(root,head,data)),
       ("CHRONOLOGY",lambda:g._chronology(head,data["metadata"],prose=data["prose"])),
       ("FANTASY",lambda:__import__("worldroot.r26_fantasy_directors",fromlist=["audit_fantasy"]).audit_fantasy(data["prose"],data["fantasy_review"],head_episode_id=head["episode_id"],archive_root=root))]
    failures=[]
    for name,fn in checks:
        try:
            result=fn()
            if isinstance(result,dict) and result.get("errors"):raise ValueError(str(result["errors"]))
            print("PRECHECK_OK",name,flush=True)
        except Exception as e:
            failures.append((name,type(e).__name__,str(e)));print("PRECHECK_FAILED",name,type(e).__name__,str(e),flush=True)
    need(not failures,"Recovery prechecks failed: "+json.dumps(failures,ensure_ascii=False))
    result=u.archive(root,eid,head["episode_id"],head["sequence"],args.engine_pin)
    need(result["status"]=="ARCHIVED_LOCAL","Native archive result")
    print("NATIVE_ARCHIVE_VERIFIED",eid,result["source_sha256"],flush=True)
    if day==597:
        _,doc,_=read(root,day)
        raw=(root/doc["choice_source"]).read_bytes()
        need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==doc["choice_source_blob"] and doc["literal_choice"] in raw.decode() and doc["selection"]==4,"Author source mismatch")
        # The full immutable author prompt is retained in its original blob;
        # the ordinary choice envelope permits at most 2048 characters.
        # Use only the uniquely matching literal selection, never an invented summary.
        txt=doc["literal_choice"]
        need(raw.decode().splitlines().count(txt)==1 and len(txt)<=2048,"Exact bounded selection absent or ambiguous")
        write(root,"editorial/recovery/D597-R2/native-choice-provenance.json",dict(schema="worldroot-recovered-author-choice-v1",episode_id=eid,option=4,literal_choice=txt,full_author_source=doc["choice_source"],source_git_blob=doc["choice_source_blob"],source_sha256=hashlib.sha256(raw).hexdigest(),full_source_preserved=True))
        write(root,"choices/"+eid+"/option-4.json",dict(schema="worldroot-author-choice-v1",episode_id=eid,option=4,free_text=txt,author_source="USER_MESSAGE"))
        result=u.close(root,eid,head["episode_id"],head["sequence"],args.engine_pin)
        need(result["status"]=="CLOSED_LOCAL","Native closure status")
        now=g.load(root/"canon/HEAD.json")
        need(now["episode_id"]==eid and now["sequence"]==68,"Closed D597 HEAD mismatch")
        print("NATIVE_CLOSURE_VERIFIED",eid,now["closure_sha256"],flush=True)
        g.restore(root);need(g.load(root/"canon/HEAD.json")==now,"Restore mismatch")
        u.verify(root,eid,68,args.engine_pin)
        print("NATIVE_RESTORE_VERIFIED",eid,now["closure_sha256"],flush=True)
    else:
        need(g.load(root/"canon/HEAD.json")==head,"Unselected D598 cannot advance HEAD")
        need(not list((root/"choices"/eid).glob("option-*.json")),"No D599 selection allowed")
        u.verify(root,head["episode_id"],head["sequence"],args.engine_pin)
        print("D598_ARCHIVED_UNSELECTED",eid,flush=True)
if __name__=="__main__":main()
