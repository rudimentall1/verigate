"use strict";
// Authority semantics: historical authority + deterministic learning transition
// (core/proof_validators/common.py), historical evaluation windows.
const ADV=new Set(["EXECUTION_FAILED","AUTHORIZATION_REJECTED","POLICY_VIOLATION","TAMPER_DETECTED"]);
const CRIT=new Set(["TAMPER_DETECTED","POLICY_VIOLATION"]);
async function verifyHistorical(sn,ent,pol,hd){
  try{
    if(!sn||!pol)return[false,"historical authority policy or snapshot is malformed"];
    const ea=Number(sn.evaluated_at),hi=Number(sn.history_start_at),w=Number(pol.window_seconds);
    const ps=parseInt(pol.probation_successes,10),
      ss=parseInt(pol.standard_successes,10),
      la=parseInt(pol.limited_adverse_events,10),
      sc=parseInt(pol.suspension_critical_events,10);
    const mu={PROBATION:Number(pol.probation_multiplier),
      LIMITED:Number(pol.limited_multiplier),
      STANDARD:Number(pol.standard_multiplier),
      ELEVATED:Number(pol.elevated_multiplier),SUSPENDED:0};
    if(!isNum(ea)||!isNum(hi)||!isNum(w)||
        [ps,ss,la,sc].some(v=>!Number.isInteger(v))||
        Object.values(mu).some(v=>!isNum(v)))
      return[false,"historical authority policy or snapshot is malformed"];
    if(hi!==ea-w)return[false,"historical authority history boundary is not policy-derived"];
    if(sn.authority_policy_sha256!==await sha(pol))
      return[false,"historical authority policy binding mismatch"];
    const cm=[];
    if(hd!==ZERO){
      for(const r of ent){
        cm.push(r);
        if(r.event_hash===hd)break}
      if(!cm.length||cm[cm.length-1].event_hash!==hd)
        return[false,"historical authority ledger head is not present"]}
    for(const r of ent.slice(cm.length)){
      const e=r?.event;
      if(!e||typeof e!=="object")return[false,"historical authority future event is malformed"];
      const t=e.occurred_at;
      if(!isNum(t))return[false,"historical authority future event timestamp is invalid"];
      if(t<=ea)return[false,"historical authority head is inconsistent with the evaluation time"]}
    let su=0,ad2=0,cr2=0;
    for(const r of cm){
      const e=r?.event;
      if(!e||typeof e!=="object")return[false,"historical authority ledger contains malformed event"];
      const t=e.occurred_at;
      if(!isNum(t))return[false,"historical authority event timestamp is invalid"];
      if(hi<=t&&t<=ea){
        if(e.event_type==="EXECUTION_CONFIRMED")su++;
        if(ADV.has(e.event_type))ad2++;
        if(CRIT.has(e.event_type))cr2++}}
    if(sn.successes!==su||sn.adverse_events!==ad2||sn.critical_events!==cr2)
      return[false,"historical authority counters do not match ledger history"];
    let st,rs;
    if(cr2>=sc){st="SUSPENDED";rs="critical authority event observed"}
    else if(ad2>=la){st="LIMITED";rs="adverse outcome threshold reached"}
    else if(su>=ss&&ad2<=1){st="ELEVATED";rs="verified success threshold reached with bounded adverse history"}
    else if(su>=ps&&ad2<=1){st="STANDARD";rs="probation success threshold reached"}
    else{st="PROBATION";rs="insufficient verified history for broader authority"}
    if(sn.state!==st)return[false,"historical authority state is not deterministically justified"];
    if(sn.multiplier!==mu[st])return[false,"historical authority multiplier is inconsistent"];
    if(sn.reason!==rs)return[false,"historical authority reason is inconsistent"];
    return[true,"valid historical authority"]}
  catch{return[false,"historical authority policy or snapshot is malformed"]}}
async function verifyLearning(cl,at2,ev2,bf,af,ent,pol,hd){
  let et;
  if(cl.status==="SUCCEEDED")et="EXECUTION_CONFIRMED";
  else if(cl.status==="FAILED")et="EXECUTION_FAILED";
  else return[false,"authority lifecycle learning requires a terminal independent outcome"];
  const ag=cl.agent_id,cp2=bf.capability_id,cid=cl.claim_id;
  if(ev2.agent_id!==ag||ev2.capability_id!==cp2||ev2.event_type!==et||ev2.evidence_ref!==cid)
    return[false,"authority event does not match canonical outcome"];
  const eid=await h(new TextEncoder().encode(ag+":"+cp2+":"+et+":"+cid));
  if(ev2.event_id!==eid)return[false,"authority event id is not deterministic"];
  const me=(ev2.metadata&&typeof ev2.metadata==="object")?ev2.metadata:{};
  if("outcome_attestation_id"in me&&me.outcome_attestation_id!==at2.attestation_id)
    return[false,"authority event is not bound to outcome attestation"];
  if("attestation_type"in me&&me.attestation_type!==at2.attestor_type)
    return[false,"authority event attestation type is inconsistent"];
  try{
    const ea=Number(af.evaluated_at),hi=Number(af.history_start_at),w=Number(pol.window_seconds);
    const ps=parseInt(pol.probation_successes,10),
      ss=parseInt(pol.standard_successes,10),
      la=parseInt(pol.limited_adverse_events,10),
      sc=parseInt(pol.suspension_critical_events,10);
    const mu={PROBATION:Number(pol.probation_multiplier),
      LIMITED:Number(pol.limited_multiplier),
      STANDARD:Number(pol.standard_multiplier),
      ELEVATED:Number(pol.elevated_multiplier),SUSPENDED:0};
    if(!isNum(ea)||!isNum(hi)||!isNum(w)||
        [ps,ss,la,sc].some(v=>!Number.isInteger(v))||
        Object.values(mu).some(v=>!isNum(v)))
      return[false,"authority policy or post-learning snapshot is malformed"];
    if(hi!==ea-w)
      return[false,"post-learning authority history boundary is not policy-derived"];
    if(af.authority_policy_sha256!==await sha(pol))
      return[false,"post-learning authority policy binding mismatch"];
    if(af.agent_id!==ag||af.capability_id!==cp2)
      return[false,"post-learning authority snapshot identity mismatch"];
    const eh=await sha(ev2);
    const ms=ent.filter(x=>x&&x.event_id===ev2.event_id);
    if(ms.length!==1||ms[0].event_hash!==eh||!eq(ms[0].event,ev2))
      return[false,"authority ledger event is not exact canonical learning evidence"];
    if(af.ledger_head_hash!==eh)
      return[false,"post-learning authority is not bound to the learning event hash"];
    const eo=Number(ev2.occurred_at),bo=Number(bf.evaluated_at);
    if(!isNum(eo)||!isNum(bo))return[false,"authority learning timestamps are malformed"];
    if(eo>ea||eo<hi)
      return[false,"learning event is outside the post-learning authority evaluation window"];
    if(bo>ea)return[false,"post-learning authority is evaluated before the historical snapshot"];
    if(bf.ledger_head_hash!==hd)
      return[false,"historical authority snapshot is not bound to authorization head"];
    const pr=ent.find(x=>x.event_hash===hd),pi=pr?pr.sequence:0,sq=ms[0].sequence;
    if(hd!==ZERO&&pi===0)
      return[false,"authorization ledger head is not present in authority ledger"];
    if(!Number.isInteger(sq)||sq<=pi)
      return[false,"learning event does not extend authorization ledger head"];
    for(const x of ent){
      if(x&&Number.isInteger(x.sequence)&&x.sequence>sq){
        const fe=x.event;
        if(fe&&Number(fe.occurred_at??ea+1)<=ea)
          return[false,"post-learning snapshot is not bound to ledger head at evaluation time"]}}
    let su=0,ad2=0,cr2=0;
    for(const r of ent){
      const e=r?.event;
      if(!e||typeof e!=="object")
        return[false,"authority ledger contains malformed learning evidence"];
      const t=e.occurred_at;
      if(!isNum(t))return[false,"authority event has an invalid occurrence timestamp"];
      if(hi<=t&&t<=ea){
        if(e.event_type==="EXECUTION_CONFIRMED")su++;
        if(ADV.has(e.event_type))ad2++;
        if(CRIT.has(e.event_type))cr2++}}
    if(af.successes!==su||af.adverse_events!==ad2||af.critical_events!==cr2)
      return[false,"post-learning authority counters do not match ledger history"];
    const pv=bf.state;
    let st,rs;
    if(pv==="SUSPENDED"){st="SUSPENDED";rs="suspended until an explicit authority reset"}
    else if(cr2>=sc){st="SUSPENDED";rs="critical authority event observed"}
    else if(ad2>=la){st="LIMITED";rs="adverse outcome threshold reached"}
    else if(su>=ss&&ad2<=1){st="ELEVATED";rs="verified success threshold reached with bounded adverse history"}
    else if(su>=ps&&ad2<=1){st="STANDARD";rs="probation success threshold reached"}
    else{st="PROBATION";rs="insufficient verified history for broader authority"}
    if(af.state!==st)
      return[false,"post-learning authority state is not deterministically justified"];
    if(af.multiplier!==mu[st])
      return[false,"post-learning authority multiplier is inconsistent"];
    if(af.reason!==rs)
      return[false,"post-learning authority reason is inconsistent"];
    return[true,"valid deterministic learning transition"]}
  catch{return[false,"authority policy or post-learning snapshot is malformed"]}}