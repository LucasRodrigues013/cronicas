function buildAdapter(graph,reconciliation,activation){
 const need=(ok,msg)=>{if(!ok)throw Error(msg)},safe=/^[a-zA-Z0-9_-]{1,120}$/,nodes=graph.nodes,ids=new Set(nodes.map(n=>n.id));
 need(nodes.length===195&&ids.size===195,"registry identity drift");
 const aliases={aerun:{codex:"aerun-instituto",label:"Instituto AERÚN"},halvern:{codex:"halvern-region",label:"Halvern"},"vale-dos-oficios-baixos":{codex:"vale-oficios",label:"Vale dos Ofícios Baixos"}};
 const namespaceRows=nodes.map(n=>({codex_id:n.id,syntax_valid:safe.test(n.id),simulation_id:null,route:safe.test(n.id)?"UNSELECTED_REFERENCE_ONLY":"EXCLUDE_NAMESPACE_FROM_SIMULATION"}));
 const lookup=new Map(namespaceRows.map(n=>[n.codex_id,n])), used=new Set(),model=activation.model;
 for(const [id,e] of Object.entries(model.entities)){
   const alias=aliases[id],target=alias?alias.codex:id;
   need(!alias||e.label===alias.label,"typed alias label mismatch "+id);
   need(safe.test(id)&&ids.has(target)&&safe.test(target)&&!used.has(target),"invalid/colliding mapping "+id);
   used.add(target);let row=lookup.get(target);row.simulation_id=id;row.route=alias?"EXPLICIT_TYPED_ALIAS_STAGING":"EXACT_ID_STAGING";
 }
 need(!lookup.get("aerun-guardiao").simulation_id,"guardian conflation");
 const domains=new Set("demography economy housing infrastructure health education defense technology culture science industry society diplomacy factions characters guilds dungeons fauna flora trade".split(" "));
 const metricRows=[],ruleRows=[],ruleIds=new Set(),metrics=new Map();
 for(const [e,row] of Object.entries(model.entities)){
   need(Object.keys(row.coverage).length===domains.size&&Object.entries(row.coverage).every(([k,v])=>domains.has(k)&&["MODELED","UNKNOWN","NOT_APPLICABLE"].includes(v)),"coverage "+e);
   for(const [m,v] of Object.entries(row.metrics)){
      need(safe.test(m)&&domains.has(v.domain)&&typeof v.unit==="string"&&v.unit.length>0,"metric schema "+m);
      need(v.value===null||Number.isSafeInteger(v.value)&&v.value>=0,"bad metric "+m);
      need(v.value===null?v.kind==="UNKNOWN":!!v.evidence&&["HISTORICAL_OBSERVATION","MODEL_COUNTER"].includes(v.kind),"value provenance "+m);
      if(v.kind==="MODEL_COUNTER")need(v.value===0&&["scheduled_work_block","modeled_work_product"].includes(v.unit),"counter must start zero");
      if(m==="population")need(v.value===null&&v.domain==="demography"&&v.limits?.length&&v.limits.every(l=>row.metrics[l]?.value===null),"unreconciled population");
      if(v.limits)need(v.limits.every(l=>l!==m&&Object.hasOwn(row.metrics,l)),"missing limit");
      const category=v.kind==="HISTORICAL_OBSERVATION"?(m.includes("design_capacity")?"HISTORICAL_DESIGN_CAPACITY":"HISTORICAL_CREATION_NOT_CURRENT_STOCK"):v.kind;
      metrics.set(e+"|"+m,{kind:v.kind,unit:v.unit});
      metricRows.push({simulation_id:e,codex_id:namespaceRows.find(n=>n.simulation_id===e).codex_id,metric:m,category,value:v.value,unit:v.unit,route:v.kind==="HISTORICAL_OBSERVATION"?"HISTORICAL_REFERENCE_ONLY":"STAGED_NO_ACTIVATION"});
   }
 }
 const popEntities=Object.entries(model.entities).filter(([id,e])=>e.metrics.population).map(([id])=>id);
 need(Object.keys(model.demography_policy).length===popEntities.length&&popEntities.every(id=>{let p=model.demography_policy[id];return p&&p.birth.per_million_per_day===0&&p.death.per_million_per_day===0&&p.birth.max_burst>0&&p.death.max_burst>0}),"demographic hold");
 need(Object.keys(model.migration_routes).length===0,"migration hold");
 for(const r of model.rules){
   need(safe.test(r.id)&&!ruleIds.has(r.id)&&safe.test(r.actor)&&["activity","milestone"].includes(r.kind)&&r.cause&&r.model_ref&&r.evidence,"rule identity");ruleIds.add(r.id);
   need([r.period_minutes,r.first_after_minutes,r.max_runs].every(x=>Number.isSafeInteger(x)&&x>0),"schedule");
   need(r.changes.length>0&&r.changes.every(x=>x.metric!=="population"&&metrics.get(x.entity+"|"+x.metric)?.kind==="MODEL_COUNTER"&&x.delta===1),"unsafe delta");
   need(new Set(r.changes.map(x=>x.entity+"|"+x.metric)).size===r.changes.length,"duplicate delta");
   let hold=r.kind==="milestone"||Object.hasOwn(r,"requires_runs");
   if(hold)need(r.max_runs===1&&Object.entries(r.requires_runs??{}).length>0&&Object.entries(r.requires_runs).every(([id,n])=>{let dep=model.rules.find(x=>x.id===id);return dep?.kind==="activity"&&Number.isSafeInteger(n)&&n>0&&n<=dep.max_runs&&r.first_after_minutes>=dep.first_after_minutes+(n-1)*dep.period_minutes}),"invalid cumulative milestone");
   ruleRows.push({id:r.id,kind:r.kind,actor:r.actor,actor_registry_status:ids.has(r.actor)?"EXACT_REFERENCE":"EXTERNAL_ROLE_NOT_IDENTITY",route:hold?"HOLD_NATIVE_REQUIRES_RUNS_UNSUPPORTED":"STAGED_RELATIVE_SCHEDULE_NO_BASELINE"});
 }
 const dispositions=reconciliation.dispositions.map(d=>({id:d.id,subject_id:null,contextual_ids:d.existing_entity_refs.slice(),group:d.group,route:d.disposition,scope:"DIRECTOR_REFERENCE_ONLY_NO_EXPORT"}));
 need(dispositions.length===46&&new Set(dispositions.map(d=>d.id)).size===46&&dispositions.every(d=>d.contextual_ids.every(id=>ids.has(id))),"observation drift");
 return {schema:"omega-simulation-adapter-staging-v1",mode:"DIRECTOR_ONLY_NO_NATIVE_CONFIG",identity:namespaceRows,metrics:metricRows,rules:ruleRows,observations:dispositions,counts:{registry:ids.size,namespace_excluded:namespaceRows.filter(n=>!n.syntax_valid).length,mapped:used.size,aliases:Object.keys(aliases).length,metrics:metricRows.length,rules:ruleRows.length,held_milestones:ruleRows.filter(r=>r.route.startsWith("HOLD")).length,unknown_metrics:metricRows.filter(m=>m.value===null).length,observations:dispositions.length},production_activation:false};
}

function buildAdapterV2(graph,reconciliation,activation,contract){
 const need=(ok,msg)=>{if(!ok)throw Error(msg)};
 need(contract?.engine==="3fd09258c449275e667c38b909bad24a1021f022"&&contract?.requires_runs===true,"unsupported engine contract");
 const result=buildAdapter(graph,reconciliation,activation),rules=activation.model.rules,lookup=new Map(rules.map(r=>[r.id,r])),deps=new Map();
 for(const rule of rules){
   const threshold=rule.requires_runs??{},requires=rule.requires??[];
   need(Array.isArray(requires)&&requires.every(k=>typeof k==="string"&&lookup.has(k)),"unknown dependency");
   need(threshold&&typeof threshold==="object"&&!Array.isArray(threshold)&&Object.entries(threshold).every(([k,n])=>lookup.has(k)&&Number.isSafeInteger(n)&&n>0&&n<=lookup.get(k).max_runs),"invalid threshold");
   const d=new Set([...requires,...Object.keys(threshold)]);need(!d.has(rule.id),"self dependency");deps.set(rule.id,d);
   const row=result.rules.find(x=>x.id===rule.id);
   if(rule.kind==="milestone"){need(rule.changes.every(x=>activation.model.entities[x.entity].metrics[x.metric].unit==="modeled_work_product"),"milestone must produce modeled work product");row.route="CUMULATIVE_DEPENDENCY_STAGED_NO_BASELINE";}
   row.requires_runs={...threshold};row.requires=[...requires];row.period_minutes=rule.period_minutes;row.first_after_minutes=rule.first_after_minutes;row.max_runs=rule.max_runs;row.changes=rule.changes.map(x=>({...x}));
 }
 const pending=new Map(deps);while(pending.size){let ready=[...pending].filter(([k,v])=>[...v].every(d=>!pending.has(d))).map(([k])=>k);need(ready.length,"dependency cycle");for(let k of ready)pending.delete(k);}
 const obsIds=new Set(graph.observation_nodes.map(o=>o.id)),nodeIds=new Set(graph.nodes.map(n=>n.id));need(obsIds.size===161&&graph.observation_nodes.length===161,"observation registry drift");
 need(graph.original_links.length===32&&graph.original_links.every(l=>nodeIds.has(l.from)&&nodeIds.has(l.to)),"original links invalid");
 const overlay=new Map(result.observations.map(o=>[o.id,o]));need([...overlay.keys()].every(id=>obsIds.has(id)),"overlay orphan");
 result.observations=graph.observation_nodes.map(o=>({id:o.id,reference:o.ref,original_reference_ids:o.targets.slice(),contextual_ids:overlay.get(o.id)?.contextual_ids??[],group:overlay.get(o.id)?.group??null,subject_id:null,scope:"DIRECTOR_REFERENCE_ONLY_NO_EXPORT",route:overlay.get(o.id)?.route??"ORIGINAL_REFERENCE_ONLY"}));
 result.links=graph.original_links.map(l=>({from:l.from,to:l.to,relation:l.relation,scope:"DIRECTOR_REFERENCE_ONLY_NO_EXPORT"}));
 result.schema="omega-simulation-adapter-staging-v2";result.contract={...contract};result.counts={...result.counts,observations:161,overlay_observations:46,original_links:32,held_milestones:0,cumulative_milestones:result.rules.filter(r=>r.kind==="milestone").length};result.native_config=false;return result;
}
export { buildAdapter, buildAdapterV2 };
