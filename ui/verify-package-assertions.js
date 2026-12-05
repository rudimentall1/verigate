"use strict";
// Authority protocol assertions A1-A9 (core/proof_protocol.py + standalone verifier).
// Uses canon/sha/h/edge/node/ref from verify-package-crypto.js.
async function buildAssertions(p){
  const kinds=["identity","capability","action_intent","authority_state","genesis_authority",
    "decision","execution_authorization","execution_receipt","outcome_claim","observed_effect",
    "outcome_attestation","authority_event","authority_state_after","authority_ledger"];
  const n={};
  for(const k of kinds)n[k]=node(p,k);
  if(Object.values(n).some(v=>v===null))return[false,"authority protocol evidence incomplete"];
  const R={};for(const k of kinds)R[k]=ref(n[k]);
  const ap=n.execution_authorization.data.payload;
  const rp=n.execution_receipt.data.payload;
  const cp=n.outcome_claim.data;
  const oe=n.observed_effect.data;
  const ep=n.authority_event.data;
  const sp=n.authority_state_after.data;
  const ent=n.authority_ledger.data.entries||[];
  const astate=n.authority_state.data;
  const cd=n.capability.data;
  const gd=n.genesis_authority.data;
  async function A(id,kind,s,pr,o,e){
    const x={id,kind,subject:s,predicate:pr,object:o,evidence:e};
    x.sha256=await sha(x);
    return x}
  const exp=[
    await A("A1","identity",R.identity,"possessed_capability",R.capability,[R.identity,R.capability]),
    await A("A2","intent",R.action_intent,"proposed_by",
      n.identity.data.agent_id??p.agent_id,[R.action_intent,R.identity]),
    await A("A3","authority",R.authority_state,"permitted",R.action_intent,
      [R.authority_state,R.action_intent,R.capability]),
    await A("A4","authorization",R.execution_authorization,"derived_from",R.authority_state,
      [R.decision,R.execution_authorization,R.authority_state,R.genesis_authority]),
    await A("A5","execution",R.execution_receipt,"consumed_authorization",R.execution_authorization,
      [R.execution_authorization,R.execution_receipt]),
    await A("A6","observation",R.outcome_claim,"observes",R.execution_receipt,
      [R.execution_receipt,R.outcome_claim,R.observed_effect,R.outcome_attestation]),
    await A("A7","learning",R.authority_event,"justified_by",R.outcome_claim,
      [R.outcome_claim,R.authority_event]),
    await A("A8","learning",R.authority_state_after,"produced_by",R.authority_event,
      [R.authority_event,R.authority_state_after]),
    await A("A9","integrity",R.authority_state_after,"ledger_bound",R.authority_ledger,
      [R.authority_state_after,R.authority_ledger])];
  const authId=ap.agent_id+":"+n.capability.id+":"+(astate.ledger_head_hash??await sha(astate));
  const ad=await sha({authority_id:authId,agent_id:ap.agent_id,
    identity_id:ap.identity_id??"",capability_id:n.capability.id,
    capability_version:cd.version??1,capability_sha256:ap.capability_sha256??"",
    state:astate.state,multiplier:Number(astate.multiplier),epoch:astate.epoch??0,
    ledger_head_hash:astate.ledger_head_hash??"",
    effective_from:Number(astate.evaluated_at??0),
    expires_at:null,parent_authority_id:null,evidence_refs:[],
    metadata:{source:"core.authority_state.AuthoritySnapshot",
      successes:astate.successes??0,adverse_events:astate.adverse_events??0,
      critical_events:astate.critical_events??0,reason:astate.reason??""}});
  const mt=ent.filter(x=>x.event_id===ep.event_id);
  const oc={verifier_type:oe.verifier_type,evidence_kind:oe.evidence_kind,
    effect_status:oe.effect_status,authorization_id:oe.authorization_id,
    action_sha256:oe.action_sha256,observed_at:oe.observed_at,
    evidence_ref:oe.evidence_ref,result_sha256:oe.result_sha256,
    observation:oe.observation};
  const ch=[
    edge(p,R.identity,"AUTHENTICATES",R.action_intent),
    edge(p,R.capability,"AUTHORIZES",R.action_intent),
    ap.authority_state_sha256===await sha(n.authority_state.data),
    gd.authority_digest===ad,
    edge(p,R.decision,"MINTS",R.execution_authorization),
    edge(p,R.execution_authorization,"PRODUCES",R.execution_receipt),
    rp.authorization_id===ap.authorization_id,
    edge(p,R.execution_receipt,"OBSERVED_BY",R.outcome_claim),
    edge(p,R.outcome_claim,"SUPPORTED_BY",R.observed_effect),
    oe.authorization_id===ap.authorization_id,
    oe.action_sha256===cp.action_sha256,
    oe.evidence_ref===cp.evidence_ref,
    oe.result_sha256===cp.result_sha256,
    cp.observed_effect_sha256===await sha(oe),
    oe.observation_sha256===await sha(oc),
    edge(p,R.outcome_attestation,"ATTESTS",R.outcome_claim),
    edge(p,R.outcome_claim,"INFORMS",R.authority_event),
    edge(p,R.authority_event,"TRANSITIONS_TO",R.authority_state_after),
    ep.evidence_ref===cp.claim_id,
    sp.source_event_id===ep.event_id,
    mt.length===1&&sp.ledger_head_hash===(mt[0]?mt[0].event_hash:null)];
  if(eq(exp,p.authority_assertions)&&ch.every(Boolean)&&
      await sha(exp)===p.authority_assertions_sha256)return[true,exp];
  return[false,"signed authority assertions do not match evidence"]}