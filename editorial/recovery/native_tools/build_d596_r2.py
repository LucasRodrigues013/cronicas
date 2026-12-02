"""Recover the literal reader prose into native transport, without rewriting story.
The export remains the primary immutable source. Review metadata is retrospective
assistant evidence, not a claim of independent certification or original DIL bytes.
"""
import argparse, hashlib, json, re, sqlite3
from pathlib import Path
from worldroot import git_cycle as g, unified_runtime as u
from worldroot import r34_experience as r34, r35_longform as r35
from worldroot import experience_quality as ux, live_codex as c
from worldroot import aurora_native as native, aurora_manifestation as a
from worldroot import aurora_simulation as sim, natural_codex as nc
from worldroot import world_simulation_guards as guards
from worldroot.r33_runtime import REVIEWS

def need(x,msg):
    if not x: raise ValueError(msg)
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def write(root,path,obj):
    p=root/path;p.parent.mkdir(parents=True,exist_ok=True)
    raw=obj.encode() if isinstance(obj,str) else g.canonical(obj)
    if p.exists():need(p.read_bytes()==raw,"Immutable recovery conflict: "+path)
    else:p.write_bytes(raw)
def source(root):
    doc=g.load(root/"editorial/recovery/D596-D598-LITERAL-RECOVERY-20261202.json")["episodes"][0]
    raw=(root/doc["path"]).read_bytes()
    need(hashlib.sha256(raw).hexdigest()==doc["sha256"],"Reader source hash")
    return doc,raw.decode().splitlines()
def build(root):
    eid=a.EPISODE; doc,raw=source(root)
    prep=g.load(root/"preparations"/(eid+".json"));req=g.load(root/"requests"/(eid+".json"))
    head=g.load(root/"canon/HEAD.json")
    need(prep["head"]==head and head["sequence"]==66,"Stale recovery head")
    meta=dict(book="Livro VI",chapter=12,part="III",day=596,hour="20h17",
              location="Base Aurora; central médica; Renshar em investigação independente",
              canon_status="RASCUNHO",worldroot_revision=35)
    def original(n):return raw[n-doc["range"][0]]
    opening=dict(book_title="Livro VI — AS COROAS PARTIDAS",
        chapter_title="QUANDO DEZ MIL ESTRELAS DESPERTARAM",episode_title="A GRANDE GÊNESE",
        epigraph=original(441),calendar="Dia 596 · Ano II · M08 · D21",
        location="Torre do Criador · Três Arcos",fronts="Constelação da Vida · Aurora · Renshar")
    titles=[4299,4303,4307,4313];promises=[original(4301),original(4305),original(4309),
                                              original(4315)+" "+original(4317)]
    rewards=["Conhecer os recém-chegados e fortalecer seus vínculos.",
             "Desenvolver organização voluntária e formação inicial.",
             "Observar novas evidências na investigação independente.",
             "Viver o primeiro amanhecer e as escolhas dos novos companheiros."]
    risks=["A condição física de Lucas ainda requer observação.",
           "A transição judicial de Varo ainda precisa de resolução legítima.",
           "A abertura lateral não foi confirmada como acesso seguro.",
           "As vocações não equivalem a patentes, poderes ou filiações confirmadas."]
    arc={"options":[dict(number=i+1,title=original(n).split(". ",1)[1],
              track="main" if i==3 else "secondary",arc_id=["acolhimento","legiao","renshar","amanhecer"][i],
              promise=promises[i],reward=rewards[i],risk=risks[i],
              next_link="D597 · "+original(n).split(". ",1)[1],
              unselected_progress="Os demais personagens continuam suas próprias atividades sem resultados garantidos.",
              guaranteed_success=False,combines_all=False) for i,n in enumerate(titles)],
              "free_action":True,"author_choice_recorded":False}
    rendered=ux.render_choices(arc,eid,revision=35)
    choices=[dict(number=o["number"],title=("ESPECIAL — " if o["number"]==4 else "")+o["title"],
                  description=o["promise"],is_special=o["number"]==4,is_free=False) for o in arc["options"]]
    choices.append(dict(number=5,title="AÇÃO LIVRE",description=original(4321),is_special=False,is_free=True))
    prefix=rendered["body_declaration"]+"\n"+r34.render_opening(meta,opening)+"\n\n"
    lines=prefix.splitlines();mapping={};changes=[]
    start,end=doc["scene_range"]
    for n in range(start,end+1):
        old=original(n);new=re.sub(r"^([IVX]{1,8})\. (.+)$",r"## \1 — \2",old)
        new=re.sub(r"^([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ .'-]{1,44}) - (.+)$",r"**\1 -** \2",new)
        if new!=old:changes.append(dict(export_line=n,original=old,transport=new))
        lines.append(new);mapping[n]=len(lines)
    prose="\n".join(lines)+"\n"
    for n,i in mapping.items():
        v=lines[i-1]
        expected=next((x["original"] for x in changes if x["export_line"]==n),v)
        need(expected==original(n),"Narrative transport changed")
    checkpoint='<box border radius="lg" padding={3}>\n  <caption>WORLDROOT · CHECKPOINT · DIA 596</caption>\n'
    checkpoint+="\n".join(original(n) for n in range(4211,4294))+"\n</box>\n\n"
    full=prose+"\n"+checkpoint+rendered["markup"]+"\n"
    def ev(n):return lines[mapping[n]-1]
    def proof(n):return {"line":mapping[n],"anchor":ev(n)}
    def event(n,summary,kind="EVENT",clock=None,visibility="PUBLICO",ident=None):
        return dict(event_id=ident or eid+"-E"+str(n),event_type=kind,canon_status="NARRADO",
                    occurred_day=596,clock=clock,visibility=visibility,
                    source=dict(line=mapping[n],literal_anchor=ev(n),sha256=sha(full)),
                    summary_candidato=summary)
    event_specs=[
      (471,"Lucas e Miren compartilham carinho ao despertar.",None,"PRIVADO_PERSONAGEM"),
      (553,"Lucas prepara café da manhã para o casal.","06h04","PRIVADO_PERSONAGEM"),
      (607,"NÓX auxilia Lucas sem se reduzir a equipamento doméstico.",None,"PRIVADO_PERSONAGEM"),
      (671,"Sistema explica em particular que possibilidade não equivale à manifestação.",None,"PRIVADO_PERSONAGEM"),
      (725,"Miren coordena sua participação com Astra sem abandonar atribuições.",None,"PRIVADO_PERSONAGEM"),
      (797,"Lucas reencontra os veteranos que estavam disponíveis.","07h23","PUBLICO"),
      (973,"Companheiros disponíveis são convidados e a Base recebe informação de acolhimento.","08h36","PUBLICO"),
      (1055,"A torre existente da Base Aurora é observada durante a chegada.","09h27","PUBLICO"),
      (1095,"Naira preserva procedimentos aeronáuticos e exige comunicação prévia.",None,"PUBLICO"),
      (1125,"Kael e Lysa participam da avaliação de acolhimento e circulação.",None,"PUBLICO"),
      (1227,"Companheiros presentes escolhem testemunhar a manifestação.",None,"PUBLICO"),
      (1457,"GÊNESE produz expansão luminosa nos espaços preparados.","10h47","PUBLICO"),
      (1791,"Matriz Germinal II é demonstrada na manifestação coletiva; individualidade preservada.",None,"BASTIDORES"),
      (1887,"Rhem auxilia um recém-chegado que aceita sua mão.",None,"PUBLICO"),
      (1937,"Aurelith toma a iniciativa de apoiar uma desconhecida.",None,"PUBLICO"),
      (2259,"GÊNESE manifesta dez mil novas vidas distintas em Base Aurora, sem atribuir residência ou filiação.","11h16","PUBLICO"),
      (2397,"Autoridade de GÊNESE permanece plena apesar da fadiga física.",None,"BASTIDORES"),
      (2517,"Lucas pronuncia a frase final antes do colapso.","11h16","PUBLICO"),
      (2521,"Lucas perde a consciência depois da manifestação.","11h16","PUBLICO"),
      (2531,"Varo, Káiron e Maelis amparam Lucas após o colapso.",None,"PUBLICO"),
      (2571,"Maelis organiza a transferência para atendimento na central médica.",None,"PUBLICO"),
      (2739,"Lucas é acomodado na central médica para avaliações.","11h34","PUBLICO"),
      (2817,"Lucas recupera resposta verbal durante atendimento.",None,"PRIVADO_PERSONAGEM"),
      (2897,"Maelis mantém Lucas em observação e proíbe o retorno imediato ao campo.",None,"PRIVADO_PERSONAGEM"),
      (2971,"Varo relata a ajuda espontânea de Aurelith a Lucas.",None,"PRIVADO_PERSONAGEM"),
      (3025,"Seraphyne escolhe experimentar corrida após receber água.","13h08","PUBLICO"),
      (3071,"Dravenn mostra curiosidade pela estrutura existente.",None,"PUBLICO"),
      (3297,"Elyssara observa os hangares à distância.",None,"PUBLICO"),
      (3397,"Isolde permanece perto dos pontos de apoio.",None,"PUBLICO"),
      (3419,"Nyssara observa árvores nos limites permitidos.",None,"PUBLICO"),
      (3487,"Velkar examina o caminho indicado pelo trabalhador, sem informação de Aurora.","15h26","PRIVADO_PERSONAGEM"),
      (3495,"Orelia traz disponibilidade futura do trabalhador; terreno permanece não verificado.",None,"PRIVADO_PERSONAGEM"),
      (3523,"Velkar decide procurar referência adicional antes de concluir.",None,"PRIVADO_PERSONAGEM"),
      (3695,"Aurelith aceita voluntariamente seu nome.","17h12","PRIVADO_PERSONAGEM"),
      (3985,"Lucas permanece em repouso na central médica com Miren.","20h17","PRIVADO_PERSONAGEM"),
      (4149,"Lucas expressa alegria pelo dia vivido.",None,"PRIVADO_PERSONAGEM"),
      (4197,"Aurelith contempla a primeira noite de sua vida.",None,"PUBLICO")]
    events=[event(n,s,"GENESIS_MANIFESTATION" if n==2259 else "EVENT",cl,vis,
             eid+"-aurora-g2" if n==2259 else None) for n,s,cl,vis in event_specs]
    by_n={n:e for (n,*_),e in zip(event_specs,events)}
    knowledge=[]
    for n,persons in [(471,["Lucas","Miren"]),(671,["Lucas"]),(725,["Miren"]),
                      (1095,["Naira","Lucas"]),(2259,["Lucas"]),
                      (2521,["Miren","Varo","Káiron","Maelis"]),(2897,["Lucas","Miren","Maelis"]),
                      (2971,["Varo","Lucas"]),(3487,["Velkar"]),(3495,["Orelia","Velkar","Rhazek","Lethira","Serakh"]),
                      (3523,["Velkar","Lethira","Serakh"]),(3695,["Aurelith","Lucas","Miren","Varo"])]:
        e=by_n[n]
        for person in persons:knowledge.append(dict(person=person,knowledge=e["summary_candidato"],
                  source_event=e["event_id"],acquired_day=596,clock=e["clock"],visibility="PRIVADO_PERSONAGEM"))
    genesis=dict(schema=a.SCHEMA,cohort="aurora-g2",event_id=eid+"-aurora-g2",creator_id="lucas",
      power_id="genese",count=10000,day=596,clock="11h16",location="Base Aurora",
      cause=proof(1451),result=proof(2259),prose_sha256=sha(prose),full_text_sha256=sha(full),
      roster_record_digest=prep["aurora_manifestation"]["roster_record_digest"],
      scope="MANIFESTATION_ONLY_NO_RESIDENCE_OR_MEMBERSHIP",semantic_review_status="REVIEWED_CAUSE_AND_RESULT")
    graph=root/"canon/codex.sqlite"
    with sqlite3.connect(graph.resolve().as_uri()+"?mode=ro",uri=True) as db:
        rows=c.graph_rows(db,public=False)
    ids={x["id"] for x in rows}
    def loc(*names):
        # Stable registry ID is stronger than an ambiguous alias.
        for name in names:
            if name in ids:return name
        for name in names:
            found=[x["id"] for x in rows if c.norm(name) in {c.norm(x["name"]),c.norm(x["id"]),*[c.norm(y) for y in x.get("aliases",[])]}
                   and set(x["domains"]) & {"Atlas mundial","Ambientes"}]
            if len(set(found))==1:return found[0]
        raise ValueError("Location not uniquely recovered: "+str(names)+"; candidates "+str([(x["id"],x["name"]) for x in rows if any(c.norm(n) in c.norm(x["name"]) for n in names)]))
    torre=loc("torre-criador","Torre do Criador")
    campo=loc("Campo da Legião","Campo da Legiao","Campo de Treinamento","Três Arcos","tres-arcos")
    base=loc("Base Aurora","base-aurora","Campo Aurora","campo-aurora")
    renshar=loc("Renshar","renshar")
    cards=[];named_lines=[1947,1983,1985,1999,2011,2023,2033,2043,2051,2057,2063]
    roster=native.manifest_rows(root,prep["aurora_manifestation"])
    for rr in roster:
        p=json.loads(rr[5])["profile"]
        if not p.get("named_concept"):continue
        name=p["design"]["name"];matches=[n for n in named_lines if name in original(n)]
        need(len(matches)==1,"Named identity missing in literal manifestation: "+name)
        n=matches[0];first,last=name.split(" ",1)
        fields={k:dict(status="PENDENTE_FONTE",value="Não estabelecido pelo manuscrito nesta etapa",
                  origin=proof(n),justification="Campo não promovido por afinidade ou desenho prospectivo.") for k in nc.CHAR_FIELDS}
        fields["identity"]=dict(status="CANONICO",value=name,origin=proof(n),
              justification="Designação do personagem explicitada pelo narrador na manifestação; não prova patente.")
        fields["origin"]=dict(status="CANONICO",value="GÊNESE, geração Aurora, D596",origin=proof(2259),
              justification="Origem coletiva, identidade separada, sem filiação ou residência inferida.")
        if name.startswith("Aurelith "):
            fields["hair"]=dict(status="CANONICO",value="castanho-escuros em tranças",origin=proof(1909),justification="Descrição física literal da manifestação.")
            fields["eyes"]=dict(status="CANONICO",value="âmbar",origin=proof(3661),justification="Descrição literal em encontro posterior.")
        identity=dict(schema="worldroot-name-identity-v1",given_name=first,additional_name=last,
          full_name=name,additional_kind="CHOSEN",culture_id="unknown",basis="Designação autoral narrada; sem parentesco presumido.",
          species_id="unknown",birth_region_id="unknown",residence_region_id="unknown",citizenship_region_id="unknown",
          status="NARRATED_IDENTITY" if name.startswith("Aurelith ") else "PROSPECTIVE_DESIGN")
        cards.append(dict(id=rr[0],name=name,aliases=[first],domains=["Personagens"],**proof(n),
                          profile=dict(fields=fields,name_identity=identity)))
    delta_events=[];unresolved=[]
    def appearance(ident,n,where,private=False):
        need(ident in ids or any(x["id"]==ident for x in cards),"Unknown character ID "+ident)
        delta_events.append(dict(kind="APPEARANCE",entity_id=ident,day=596,clock=None,
             scope="PRIVATE_CHARACTER" if private else "WORLD",location_id=where,**proof(n),value={"location_id":where}))
    for ident,n,where,priv in [
       ("lucas",451,torre,True),("miren",451,torre,True),("lucas",753,campo,False),
       ("cirn",761,campo,False),("rhem",759,campo,False),("seron",779,campo,False),("tavren",779,campo,False),("varo",799,campo,False),
       ("lucas",1065,base,False),("naira",1091,base,False),("brannik",1105,base,False),("sael",1115,base,False),
       ("kael",1125,base,False),("lysa",1125,base,False),("maelis",1127,base,False),
       ("miren",1227,base,False),("varo",1227,base,False),("kairon",1227,base,False),
       ("astra",1425,base,False),("lucas",2739,base,True),("miren",2741,base,True),
       ("maelis",2739,base,True),("kairon",2765,base,True),
       ("velkar",3487,renshar,True),("lethira",3505,renshar,True),("lucas",3985,base,True)]:
        if ident in ids:appearance(ident,n,where,priv)
        else:unresolved.append(dict(name=ident,line=mapping[n],anchor=ev(n),reason="ID nativo não encontrado; não criado por suposição."))
    for n,name in [(3495,"Orelia Voss"),(3517,"Serakh Il-Varenn"),(3497,"Rhazek Korr"),(621,"Sistema")]:
        unresolved.append(dict(name=name,**proof(n),reason="Referência literal preservada; identidade nativa não resolvida nesta revisão."))
    for n,name in [(3495,"Orelia"),(3519,"Serakh"),(3497,"Rhazek"),(3039,"Companheira")]:
        unresolved.append(dict(name=name,**proof(n),reason="Nome curto ou função observada, sem criação de identidade duplicada."))
    for n,field,value,ident,scope in [(1791,"genese_expressao_demonstrada","Matriz Germinal II — Constelação da Vida","lucas","BACKSTAGE"),
        (2521,"condition","Perda de consciência após manifestação; autoridade preservada","lucas","PRIVATE_CHARACTER"),
        (2817,"condition","Resposta verbal recuperada; permanece em observação","lucas","PRIVATE_CHARACTER"),
        (3985,"condition","Repouso em central médica de Aurora","lucas","PRIVATE_CHARACTER"),
        (3523,"renshar_investigacao","Buscar referência adicional; abertura não confirmada","velkar","PRIVATE_CHARACTER")]:
        delta_events.append(dict(kind="ATTRIBUTE",entity_id=ident,day=596,clock=None,scope=scope,location_id=None,
           **proof(n),value={"field":field,"value":value}))
    delta_events.append(dict(kind="KNOW",entity_id="nox",day=596,clock=None,scope="PRIVATE_CHARACTER",location_id=None,
            **proof(2565),value={"field":"lucas_condicao_observada","value":"Perda de consciência após manifestação, alteração de respiração e estabilidade física."}))
    # Capture remaining explicitly labelled speakers, retaining unknowns as unresolved
    # and never interpreting a title or unnamed service role as a new person.
    known_names={c.norm(x["name"]):x["id"] for x in rows+cards}
    for row in rows+cards:
        for alias in row.get("aliases",[]):known_names.setdefault(c.norm(alias),row["id"])
    covered={x["entity_id"] for x in delta_events}|{x["id"] for x in cards}
    for n,i in mapping.items():
        m=re.match(r"^\*\*([A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ0-9 '\-’]{1,44})\s*-\*\*\s+",ev(n))
        if not m:continue
        name=m.group(1).strip();ident=known_names.get(c.norm(name))
        if any(x["id"]==ident for x in cards):
            # A new manifested person is not in the prior HEAD alias index.
            # Anchor the speaker to the already declared stable identity.
            appearance(ident,n,base)
            # R33's speaker check matches exact full name or explicit short
            # form disposition; keep that alias reference without creating a person.
            if not any(c.norm(x["name"])==c.norm(name) for x in unresolved):
                unresolved.append(dict(name=name,**proof(n),reason="Forma curta de identidade Aurora já declarada: "+ident+"; vínculo ao registro individual confirmado, sem nova pessoa."))
            continue
        if ident in covered:continue
        if not any(c.norm(x["name"])==c.norm(name) for x in unresolved):
            unresolved.append(dict(name=name,**proof(n),reason="Diálogo literal identificado; vínculo nativo ou localização não inferidos automaticamente."))
    for f in prep["universal_codex"]["focal"]:
        if set(f["ids"])&covered or any(c.norm(x["name"])==c.norm(f["name"]) for x in unresolved):continue
        match=next((n for n in mapping if c.norm(f["name"].split()[0]) in c.norm(ev(n)).split()),None)
        need(match is not None,"Focal reference absent "+f["name"])
        unresolved.append(dict(name=f["name"],**proof(match),reason="Menção literal sem inferir presença adicional ou conhecimento."))
    delta=dict(schema=c.SCHEMA,episode=eid,prose_sha256=sha(prose),new_entities=cards,events=delta_events,unresolved=unresolved)
    bounds=[mapping[n] for n in (447,749,1325,2281,3021)]
    starts=[1,*bounds[1:]];ends=[x-1 for x in bounds[1:]]+[len(prose.splitlines())]
    sync=[]
    for i,(lo,hi) in enumerate(zip(starts,ends),1):
        ordinals=[j for j,x in enumerate(delta_events) if lo<=x["line"]<=hi]
        mentions=[dict(id=x["entity_id"],disposition="IDENTIFIED",line=x["line"],anchor=x["anchor"]) for j,x in enumerate(delta_events) if j in ordinals]
        mentions+=[dict(id=x["id"],disposition="IDENTIFIED",line=x["line"],anchor=x["anchor"]) for x in cards if lo<=x["line"]<=hi]
        mentions+=[dict(name=x["name"],disposition="UNRESOLVED",line=x["line"],anchor=x["anchor"]) for x in unresolved if lo<=x["line"]<=hi]
        sync.append(dict(scene=i,start_line=lo,end_line=hi,mentions=mentions,event_ordinals=ordinals,
            cross_checks=[dict(status="OK",reason="Âncoras revisadas; sem filiação, censo, poderes adicionais ou transferência de conhecimento entre frentes inferidos.")],hooks=[]))
    coherence=dict(schema="worldroot-coherence-review-v1",coverage_reason="Carinho, manifestação por GÊNESE, colapso, ajuda dos veteranos e Renshar separados; sem atributos físicos numéricos inventados.",
         interactions=[dict(actor="miren",target="lucas",kind="TOUCH",disposition="SUPPORTED",**proof(471),
                       reason="Carinho conjugal recíproco narrado.",attribute_claims=[]),
                       dict(actor="lucas",target="genese",kind="MAGIC",disposition="SUPPORTED",**proof(1451),
                       reason="Autoridade do Criador demonstrada na manifestação coletiva.",attribute_claims=[])])
    reviewspec={
        "continuity":(507,"Caderno do D595 preservado como memória e concepção, sem manifestação antecipada."),
        "causality":(2531,"Colapso seguido de amparo e atendimento, não punição artificial."),
        "identity_voice":(945,"Lucas deseja diversidade e capacidade de discordância."),
        "relationships":(533,"Afeto conjugal observado sem mudar os vínculos anteriores."),
        "power_inventory":(2397,"Autoridade permanece plena; fadiga física não elimina poderes."),
        "world_agency":(3495,"Orelia obtém informações sem contato com Lucas."),
        "sensory_wonder":(1457,"A expansão luminosa é vivida no terreno preparado."),
        "arc_payoff":(2259,"Manifestação coletiva efetivamente realizada, não prometida."),
        "knowledge_location":(3529,"Velkar não recebe o conhecimento de Aurora.")}
    reviews={k:dict(status="applied",reason=v[1],evidence=ev(v[0])) for k,v in reviewspec.items()}
    reviews["choice_parity"]=dict(status="held",reason="Rotas originais preservadas literalmente; apresentação nativa reconstruída, sem certificar paridade artística independente.")
    reviews["visual_design"]=dict(status="held",reason="Exportação contém texto e rótulos, não o DIL original; reconstrução de transporte identificada e não confundida com a renderização entregue.")
    need(set(reviews)==set(REVIEWS),"Review dimensions differ")
    dims={
      "daily_life":dict(status="applied",scene=1,evidence=ev(553),reason="Café vivido com humor e cumplicidade doméstica."),
      "appearance":dict(status="held",reason="A aparência de Aurelith está no texto, mas a preparação focal R34 não contém sua ficha como pessoa manifestada.",changed_context="Não atribuir uma descrição a personagem diferente para satisfazer o gate."),
      "relationships":dict(status="applied",scene=1,evidence=ev(533),reason="Carinho conjugal ligado à conversa sobre o primeiro dia."),
      "cast":dict(status="applied",scene=2,evidence=ev(797),reason="Veteranos recebem Lucas sem abandonar suas responsabilidades."),
      "wonder":dict(status="applied",scene=3,evidence=ev(1457),reason="Manifestação luminosa observada e vivida pelos presentes."),
      "rhythm":dict(status="applied",scene=4,evidence=ev(2531),reason="O resultado grandioso dá lugar a consequência física e cuidado."),
      "design":dict(status="applied",scene=1,evidence="CRÔNICAS DE UM NOVO MUNDO · WORLDROOT R35",reason="Transporte nativo reconstruído, com abertura e cinco escolhas verificáveis.")}
    r34rev=dict(schema="worldroot-r34-review-v1",opening=opening,dimensions=dims,
       comparison_result="Preservação literal da narrativa entregue; recuperação do formato de transporte não certifica o design original.",
       no_forced_scenes=True,no_unsupported_traits=True)
    beats=[(451,533,733),(753,945,1227),(1457,1937,2259),(2521,2531,2897),(3025,3689,3985)]
    notes=["Intimidade e humor levam Lucas a pedir companhia, não a um relatório.",
           "Reencontro e escolha dos veteranos levam à Base existente.",
           "A manifestação reúne forma, experiência sensorial e nascimento comprovado.",
           "O colapso produz atendimento e repouso em vez de uma regressão de poder.",
           "Novas pessoas agem por vontade própria e Lucas permanece em observação."]
    r35sc=[dict(scene=i,planned_scene=i,beats=dict(zip(["experience","reaction","payoff"],map(ev,t))),assessment=notes[i-1]) for i,t in enumerate(beats,1)]
    def moment(sc,n,effect):return dict(scene=sc,evidence=ev(n),effect=effect)
    moments={
      "daily_life":[moment(1,553,"Café compartilhado mostra vida doméstica anterior à manifestação."),moment(5,3025,"Primeira água e corrida tornam uma nova vida concreta.")],
      "relationships":[moment(1,533,"Afeto conjugal sustenta a decisão sem coerção."),moment(4,2531,"Amigos amparam Lucas durante perda de consciência.")],
      "cast":[moment(2,797,"Veteranos disponíveis conversam como pessoas independentes."),moment(5,3495,"Orelia avança investigação distante com informação própria.")],
      "wonder":[moment(3,1457,"Luz se espalha pelo terreno sem destruir estruturas existentes."),moment(3,2259,"A escala se torna dez mil vidas realmente manifestadas.")],
      "rhythm":[moment(2,973,"O reencontro avança para deslocamento e acolhimento."),moment(4,2531,"A celebração converte-se em cuidado físico vivido.")]}
    opportunities={k:dict(status="applied",moments=v,assessment="Dois momentos distintos recuperados do manuscrito, sem acrescentar cenas.") for k,v in moments.items()}
    opportunities["appearance"]=dict(status="held",assessment="Descrição nova existe, mas não está ligada à ficha focal preparada para R34.",context="Não atribuir detalhes físicos de Aurelith a personagem diferente.")
    adult={"body_identity":dict(status="held",assessment="A intimidade não requer exposição corporal adicional nesta recuperação.",context="Preservar exatamente a prosa escolhida pelo autor."),
        "adult_conversation":dict(status="applied",assessment="Casal conversa sobre responsabilidade, medo e dependência recíproca.",moments=[
          dict(**moment(1,519,"Lucas reconhece a vulnerabilidade do primeiro dia."),character="Lucas"),
          dict(**moment(1,529,"Miren valoriza a necessidade humana dos outros."),character="Miren")],non_graphic_and_agency_reviewed=True),
        "reciprocal_attraction":dict(status="applied",assessment="Afeto entre adultos estabelecidos, voluntário e não explícito.",moments=[
          dict(**moment(1,471,"A aproximação espontânea ao despertar estabelece intimidade recíproca."),character="Lucas"),
          dict(**moment(1,533,"O beijo após a conversa emocional preserva o vínculo conjugal."),character="Lucas")],non_graphic_and_agency_reviewed=True)}
    axis_moments={"cadence":[moment(1,733,"Saída da Torre conduz ao reencontro."),moment(4,2531,"Consequência física desacelera a cena grandiosa.")],
       "voice_identity":[moment(2,945,"Lucas defende diversidade com humor e linguagem própria."),moment(5,3523,"Velkar procura evidência em vez de impor uma resposta.")],
       "emotion_adult":[moment(1,533,"Afeto conjugal depois de uma conversa sobre responsabilidade."),moment(4,2531,"Amizade demonstrada no amparo físico.")],
       "wonder_payoff":moments["wonder"],"exposition":[moment(2,973,"Convites tornam o planejamento ação."),moment(5,3689,"Nome preparado é experimentado pela própria pessoa.")]}
    axis_notes={"cadence":"A prosa alterna convivência, deslocamento, fenômeno e colapso; muitos parágrafos curtos permanecem como característica da edição entregue.",
       "voice_identity":"O humor direto de Lucas contrasta com a investigação cautelosa de Velkar.",
       "emotion_adult":"A intimidade do amanhecer e o amparo após o desmaio oferecem momentos afetivos distintos.",
       "wonder_payoff":"A luz observada termina em pessoas conscientes, não apenas uma descrição de poder.",
       "exposition":"A preparação histórica é transformada em convites e na escolha concreta de um nome."}
    axes={k:dict(reference_id=req["r35_plan"]["refinement"]["axes"][k]["reference_id"],result="contextual_difference",
       assessment=axis_notes[k],contrast="A fonte histórica vinculada orienta a continuidade; não se afirma uma nota literária comparativa independente.",
       moments=v,changed_context="Momento literal recuperado; revisão retrospectiva sem novas cenas.",
       density_response="Preservar parágrafos originais e registrar a fragmentação como questão editorial, não preencher artificialmente.") for k,v in axis_moments.items()}
    r35rev=dict(schema="worldroot-r35-review-v1",scenes=r35sc,opportunities=opportunities,adult_focus=adult,
        comparison={k:dict(reference_id=req["r35_plan"]["references"][0],assessment="A fonte histórica vinculada permanece referência; o texto original é preservado sem afirmar superioridade estética.",result="contextual_difference") for k in r35.COMPARE},
        refinement=dict(schema="worldroot-r35-refinement-review-v1",axes=axes,no_artificial_fragmentation=True,no_administrative_padding=True,no_forced_conflict_or_romance=True),
        no_padding=True,no_condensed_key_events=True)
    reader=dict(schema="worldroot-reader-review-v1",decision="REVISADO_COM_EVIDENCIAS",
          scene_evidence=[dict(scene=["I","II","III","IV","V"][i],literal_anchor=ev(t[0]),
            felt_experience=notes[i],scene_turn=ev(t[1]),lasting_consequence=ev(t[2])) for i,t in enumerate(beats)],
          pacing_decision="Cinco cenas originais: intimidade, reencontro, manifestação, consequência física e acolhimento; preservar a cadência sem aumentar a extensão.")
    fantasy=dict(schema="worldroot-r26-fantasy-review-v1",source_episode_id=head["episode_id"],
      cannot_choose_for_author=True,genese_unrestricted=True,backstage_invisible=True,combat={"mode":"SEM_COMBATE"},
      wonder=dict(mode="DESCOBERTA",encounters=[dict(literal_anchor=ev(1457),sensory_difference="Claridade branca se expande no terreno e encontra as estruturas preservadas.",
               character_reaction="Miren e Astra observam diferenças entre os centros luminosos.",world_independence="Os presentes observam o fenômeno sem receber conhecimento automático.")]),
      spell_uses=[],summon_uses=[],moments=[dict(scene="III",first_anchor=ev(1457),reaction_anchor=ev(2235),
           dramatic_promise="A manifestação dá origem a dez mil pessoas distintas.",sensory_change="Luz se expande sobre o campo e termina em corpos e respiração.",lasting_consequence="Dez mil pessoas passam a viver sem filiação compulsória.",not_just_reported=True)],
      character_evolution=[dict(name="Aurelith",literal_anchor=ev(1937),decision_or_reaction="Apoia uma desconhecida por iniciativa própria.",emotional_or_relational_delta="A primeira decisão de cuidado antecede qualquer título militar.")],
      variation_decision="Intimidade, reencontro, criação, atendimento e exploração distante alternam experiências.",
      pacing_justification="A extensão do acontecimento e das reações justifica as cinco cenas; nenhuma cena adicional foi inserida para cumprir volume.")
    r32=dict(head=head,prose_sha256=sha(prose),requirements=prep["requirements"],reviewed=prep["reviewed"],
       domain_review=prep["domain_review"],scene_requirements=[dict(scene=x["scene"],ids=x["ids"]) for x in prep["scene_plan"]],
       arc_packet=arc,editorial_parity_reviewed=True)
    r33=dict(preparation_sha256=prep["preparation_sha256"],reviews=reviews,codex_delta=delta,codex_sync=dict(schema=nc.SYNC_SCHEMA,scenes=sync),
       world_coherence=coherence,aurora_manifestation=genesis)
    if prep.get("editorial_feedback"):r33["editorial_feedback_sha256"]=prep["editorial_feedback"]["brief_sha256"]
    if prep.get("component_review"):r33["component_review_sha256"]=prep["component_review"]["component_review_sha256"]
    receipt=a.seal_review(prep["aurora_manifestation"],dict(delivery_id=eid,metadata=meta,prose=prose,full_text=full,r33_review=r33))
    simulation=dict(review_status="REVIEWED_ALL_QUANTITATIVE_WORLD_CLAIMS",source_sha256=sha(full),
        snapshot_sha256=prep["world_simulation"]["snapshot_sha256"],claims=[],interventions=[],
        population_non_state_mentions=[],review_note="Origem por GÊNESE e contagens históricas não são população medida.",
        genesis_manifestation=sim.expected(receipt))
    fl=full.splitlines()
    reverse={i:n for n,i in mapping.items()}
    for cand in guards.population_candidates(fl,aurora_grammar=True):
        n=reverse.get(cand["line"]);line=fl[cand["line"]-1]
        entry=dict(**cand,classification="GENESIS_ORIGIN",event_id=genesis["event_id"],
                   reason="Referência ao mesmo acontecimento de origem, não residência.")
        if n==1215:
            entry.update(reason="Intenção explícita do mesmo acontecimento posteriormente demonstrado, não população.")
        if not (sim.origin_exclusion(cand,entry,fl,simulation) if entry["classification"]=="GENESIS_ORIGIN" else guards.exclusion_supported(cand,entry,fl)):
            contexts=[{"line":i,"anchor":fl[i-1]} for i in range(max(1,cand["line"]-3),min(len(fl),cand["line"]+3)+1) if fl[i-1].strip()]
            found=False
            for ctx in contexts:
                entry["context"]=ctx
                if (sim.origin_exclusion(cand,entry,fl,simulation) if entry["classification"]=="GENESIS_ORIGIN" else guards.exclusion_supported(cand,entry,fl)):
                    found=True;break
            if not found:
                # Specific original, non-demographic claims remain a review blocker.
                raise ValueError("Unclassified quantitative reader line "+str(n)+": "+line)
        simulation["population_non_state_mentions"].append(entry)
    preflight=[dict(name=f["name"],last_physical_appearance_source="Preparação nativa "+prep["preparation_sha256"]+"; ocorrência literal no manuscrito recuperado ou referência não resolvida.",
        location_at_scene="Local conforme evento de presença explicitamente ancorado; menções e comunicação não implicam presença física.",
        affiliation_at_scene="Vínculos históricos mantidos; nenhuma patente ou filiação nova inferida.",
        knowledge_at_scene="Somente conhecimento vinculado a evento e testemunha, sem transferência de Renshar.") for f in prep["universal_codex"]["focal"]]
    payload=dict(schema="worldroot-draft-inbox-v3",delivery_id=eid,prose=prose,full_text=full,metadata=meta,choices=choices,
        reviewed_events=events,reviewed_knowledge=knowledge,character_preflight=preflight,continuity_flags=[],
        book_closed=False,editorial_visibility="PRIVADO",editorial_tags=[],prior_canon=head["episode_id"],
        source_choice="choices/"+head["episode_id"]+"/option-1.json",
        authorship_provenance="ASSISTANT_AUTHOR_CHOICE_BOUND_NEW_PROSE_R35",
        planning_references=["planning/book-vi/projeto-aurora-segunda-genese-legiao-v3-delta.json",
            "editorial/revisions/LVI-C12-PIII-D596-AUTHOR-SOURCE/R2/revision_plan.json",
            "editorial/recovery/D596-R2/export-literal.txt"],
        narrative_direction=dict(schema="worldroot-narrative-direction-v1",source_episode_id=head["episode_id"],
          author_choice="Opção 1 real do D595 e revisão R2 aprovada editorialmente.",
          reader_promise="A Grande GÊNESE vivida pelos companheiros, com acolhimento e consequências físicas.",
          lucas_lived_focus="Intimidade, reencontro, manifestação, desmaio e recuperação observada.",
          central_change="Dez mil novas vidas distintas nascem em Aurora por GÊNESE.",
          independent_world=["Veteranos orientam e acolhem voluntariamente os recém-chegados.","Velkar prossegue investigação própria em Renshar."],
          unknowns_preserved=["Residência permanente, censo e efetivo militar não determinados.","Origem do vestígio ancestral não demonstrada."],
          does_not_choose_for_lucas=True),
        reader_review=reader,fantasy_review=fantasy,r32_review=r32,r33_review=r33,r34_review=r34rev,r35_review=r35rev,
        world_simulation_review=simulation,editorial_continuity_advisories=["Recuperação retrospectiva, não alegação de preparação anterior à entrega.","As designações dos dez candidatos não provam aceitação pessoal; nenhuma filiação inferida."])
    segments=[]
    chunks=prose.splitlines(keepends=True)
    for i,(lo,hi) in enumerate(zip(starts,ends),1):
        content="".join(chunks[lo-1:hi]);path=f"production/{eid}/segments/{i:02d}.md"
        write(root,path,content);segments.append(dict(part=i,path=path,sha256=sha(content)))
    need("".join((root/x["path"]).read_text(encoding="utf-8") for x in segments)==prose,"Segment reconstruction")
    payload["longform_segments"]=segments
    write(root,"editorial/recovery/D596-R2/native-transport-provenance.json",dict(
      schema="worldroot-retrospective-transport-v1",source_path=doc["path"],source_sha256=doc["sha256"],
      source_git_blob=doc["blob"],episode=eid,prose_sha256=sha(prose),full_text_sha256=sha(full),
      source_scene_range=doc["scene_range"],original_line_to_native=mapping,formatting_only_changes=changes,
      original_options=choices,rendered_wrapper="Reconstructed R35 presentation, not original conversation bytes",
      original_reader_export_preserved=True,independent_certification=False,segments=segments))
    write(root,"inbox/"+eid+".json",payload)
    return payload
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive-root",type=Path,required=True);args=p.parse_args()
    data=build(args.archive_root.resolve())
    print("RECOVERED_NATIVE_INBOX",data["delivery_id"],sha(data["full_text"]),len(data["reviewed_events"]))
