"use strict";
// Full ProofPackage v1 verification pipeline — mirrors tools/verigate_proof_verifier.py verify().
// Fail-closed: partial verification is never reported as valid.
const PROTOCOL="verigate-authority-proof-v1";
const PKG="verigate-proof-package-v1";
const MEDIA="application/vnd.verigate.proof-package+json";
const ZERO="0".repeat(64);
const REQ=["action_intent","execution_authorization","execution_receipt","outcome_claim",
  "observed_effect","outcome_attestation","authority_event","authority_state",
  "authority_state_after","authority_ledger","genesis_authority","capability"];
async function verifyProofPackage(data,tk,tp){
  const c={};
  const bad=r=>({valid:false,protocol:PROTOCOL,reason:r,checks:c});
  let d;
  try{d=parseCanonicalJSON(data).value}
  catch{return bad("package is not valid JSON")}
  if(!d||typeof d!=="object")return bad("package must be an object");
  const pkg=d.package,ph=d.package_sha256;
  c.package_integrity={valid:pkg&&typeof pkg==="object"&&await sha(pkg)===ph};
  if(!c.package_integrity.valid)return bad("package digest mismatch");
  const m=pkg.manifest,p=m?.payload;
  c.manifest_integrity={valid:m&&typeof m==="object"&&pkg.manifest_sha256===await sha(m)};
  if(!c.manifest_integrity.valid)return bad("manifest digest mismatch");
  if(pkg.protocol!==PKG||pkg.media_type!==MEDIA||!p||p.proof_profile!=="authority_lifecycle")
    return bad("unsupported proof package");
  if(pkg.proof_protocol!==PROTOCOL)return bad("package protocol metadata mismatch");
  if(pkg.self_contained!==true||pkg.node_count!==p.nodes.length||pkg.edge_count!==p.edges.length)
    return bad("package graph metadata mismatch");
  const inv=p.nodes.map(n=>({type:n.type,id:n.id,sha256:n.sha256}));
  if(!eq(pkg.node_inventory,inv)||pkg.graph_root_digest!==p.root_digest)
    return bad("package graph inventory mismatch");
  if(pkg.assertion_set_sha256!==await sha(pkg.assertions??[]))
    return bad("package assertion-set digest mismatch");
  if(pkg.required_artifact_types&&!eq(pkg.required_artifact_types,REQ))
    return bad("authority lifecycle required artifact metadata mismatch");
  if(pkg.assertions&&(!eq(pkg.assertions,p.authority_assertions)||
      pkg.assertion_set_sha256!==p.authority_assertions_sha256))
    return bad("package assertions are not bound to signed manifest");
  c.trust_anchor={valid:m.issuer_public_key_b64===tk};
  if(!c.trust_anchor.valid)return bad("issuer public key is not trusted");
  let key;
  try{key=await ikey(b64(tk))}
  catch(e){return bad("invalid pinned issuer public key: "+e.message)}
  let ms;
  try{ms=await vsig(key,b64(m.signature),p)}
  catch{ms=false}
  c.issuer_signature={valid:ms};
  if(!ms)return bad("invalid manifest signature");
  let g=true;
  const rf=new Set();
  for(const n of p.nodes){
    if(!n||typeof n!=="object"||!(n.type&&n.id&&n.sha256&&n.data!==undefined)||
        await sha(n.data)!==n.sha256||rf.has(ref(n))){g=false;break}
    rf.add(ref(n))}
  if(g)for(const e of p.edges){
    if(!e||typeof e!=="object"||!(e.from&&e.relation&&e.to)||
        !rf.has(e.from)||!rf.has(e.to)){g=false;break}}
  if(g&&await merkle(p)!==p.root_digest)g=false;
  c.graph_integrity={valid:g};
  if(!g)return bad("graph integrity mismatch");
  const[aok,aw]=await buildAssertions(p);
  c.authority_protocol={valid:aok};
  if(!aok)return bad(aw);
  const atn=node(p,"attestor_authority");
  if(!atn)return bad("attestor authority evidence is missing");
  const[gok,gr]=await verifyGovernance(p,atn.id);
  c.governance_quorum={valid:gok,reason:gr};
  if(!gok)return bad(gr);
  c.governance_policy_trust_anchor=governancePolicyTrustAnchor(p,atn.id,tp);
  if(!c.governance_policy_trust_anchor.valid)
    return bad(c.governance_policy_trust_anchor.reason);
  const on=node(p,"outcome_attestation");
  if(!on)return bad("outcome attestation evidence is missing");
  const ha=resolveAttestorAuthorityAt(p,atn.id,atn.data,on.data?.payload?.attested_at);
  if(ha[0])ha[0].key_id=await h(ha[0].key_bytes);
  c.historical_attestor_authority={valid:ha[0]!==null,reason:ha[1]};
  if(!ha[0])return bad(ha[1]);
  const a=node(p,"execution_authorization"),r=node(p,"execution_receipt");
  if(!a||!r)return bad("execution evidence is missing");
  const ap=a.data.payload,rp=r.data.payload,t=rp.executed_at;
  const ino=node(p,"identity"),cno=node(p,"capability"),
    ino2=node(p,"action_intent"),ano=node(p,"authority_state"),
    gno=node(p,"genesis_authority");
  if(!ino||!cno||!ino2||!ano||!gno)return bad("authority binding evidence incomplete");
  if(ap.agent_id!==p.agent_id||ap.agent_id!==ino.data.agent_id||
      ap.identity_id!==ino.id||ap.capability_id!==cno.id||ap.intent_id!==ino2.id)
    return bad("authorization identity/capability/intent binding failed");
  if(!eq(ap.action,ino2.data))
    return bad("execution authorization action payload differs from canonical intent");
  if(rp.authorization_sha256!==await sha(ap))
    return bad("execution receipt is not bound to the exact execution authorization payload");
  const xr=ap.external_state_required===true,xs=rp.execution_external_state_scope;
  if(!xr){
    if(xs!==undefined&&xs!==null&&xs!=="atomic")
      return bad("unsupported execution external-state scope")}
  else{
    if(xs!=="atomic")
      return bad("required external state execution is not atomically enforced");
    const xs2=ap.external_state,rq=ap.external_state_requirement;
    if(!xs2||typeof xs2!=="object")return bad("required external state binding is missing");
    if(!rq||typeof rq!=="object")
      return bad("required external state policy requirement is missing");
    const md=ino2.data.metadata,cs2=md?.external_state;
    if(!cs2||!eq(xs2,cs2))
      return bad("external state binding differs from canonical intent");
    if(ap.external_state_sha256!==await sha(xs2))
      return bad("external state fingerprint mismatch");
    if(ap.external_state_requirement_sha256!==await sha(rq))
      return bad("external state requirement fingerprint mismatch");
    if(xs2.kind!==rq.kind)
      return bad("external state kind does not satisfy policy requirement");
    if(typeof xs2.reference!=="string"||!xs2.reference.trim())
      return bad("external state binding is missing reference");
    const dv=xs2.digest;
    if(typeof dv!=="string"||dv.length!==64||!/^[0-9a-fA-F]+$/.test(dv))
      return bad("external state binding has invalid digest")}
  const ad3=ano.data,as3=await sha(ad3);
  if(ap.authority_state_sha256!==as3)
    return bad("historical authority snapshot digest mismatch");
  const cd2=cno.data;
  const ao={authority_id:ap.agent_id+":"+cno.id+":"+(ad3.ledger_head_hash??as3),
    agent_id:ap.agent_id,identity_id:ap.identity_id??"",capability_id:cno.id,
    capability_version:cd2.version??1,capability_sha256:ap.capability_sha256??"",
    state:ad3.state,multiplier:Number(ad3.multiplier),epoch:0,
    ledger_head_hash:ad3.ledger_head_hash??"",
    effective_from:Number(ad3.evaluated_at??0),
    expires_at:null,parent_authority_id:null,evidence_refs:[],
    metadata:{source:"core.authority_state.AuthoritySnapshot",
      successes:ad3.successes??0,adverse_events:ad3.adverse_events??0,
      critical_events:ad3.critical_events??0,reason:ad3.reason??""}};
  if(gno.data.authority_digest!==await sha(ao))
    return bad("Genesis authority does not bind historical authority");
  let asig;
  try{asig=await vsig(key,b64(a.data.signature),ap)}
  catch{asig=false}
  const ia=ap.issued_at,xa=ap.expires_at;
  c.authorization={valid:asig&&isNum(xa)&&isNum(ia)&&isNum(t)&&xa>=t&&t>=ia,
    historical_verification_time:t};
  if(!c.authorization.valid)return bad("execution authorization verification failed");
  let rsig;
  try{rsig=await vsig(key,b64(r.data.signature),rp)}
  catch{rsig=false}
  c.execution={valid:rsig&&rp.authorization_id===ap.authorization_id&&
    rp.intent_id===ap.intent_id};
  if(!c.execution.valid)return bad("execution receipt verification failed");
  const ln=node(p,"authority_ledger");
  if(!ln)return bad("authority ledger evidence is missing");
  const ent=ln.data.entries??[];
  let pv=ZERO,lk=true;
  for(let i=0;i<ent.length;i++){
    const x=ent[i];
    if(!x||x.sequence!==i+1||x.prev_event_hash!==pv||
        await sha(x.event)!==x.event_hash){lk=false;break}
    pv=x.event_hash}
  const hd=ap.authority_ledger_head_hash,hi2=ent.findIndex(x=>x.event_hash===hd);
  c.historical_authority={valid:lk&&(hd===ZERO||hi2!==-1),
    ledger_sequence:hd===ZERO?0:hi2+1,live_ledger_sequence:ent.length};
  if(!c.historical_authority.valid)return bad("historical authority binding failed");
  const[hok,hr]=await verifyHistorical(ad3,ent,ap.authority_policy??{},hd);
  c.historical_authority_semantics={valid:hok,reason:hr};
  if(!hok)return bad(hr);
  const cl=node(p,"outcome_claim"),oe=node(p,"observed_effect"),
    at3=node(p,"outcome_attestation"),ev2=node(p,"authority_event"),
    af=node(p,"authority_state_after");
  if(!cl||!oe||!at3||!ev2||!af)return bad("outcome or learning evidence incomplete");
  const cd3=cl.data,od=oe.data,atp=at3.data?.payload??{};
  const[aok2,ar2]=await verifyOutcomeAttestation(at3.data,ha[0]);
  c.outcome_attestation_signature={valid:aok2,reason:ar2};
  if(!aok2)return bad(ar2);
  const oc={verifier_type:od.verifier_type,evidence_kind:od.evidence_kind,
    effect_status:od.effect_status,authorization_id:od.authorization_id,
    action_sha256:od.action_sha256,observed_at:od.observed_at,
    evidence_ref:od.evidence_ref,result_sha256:od.result_sha256,
    observation:od.observation};
  const ok=edge(p,ref(r),"OBSERVED_BY",ref(cl))&&
    edge(p,ref(cl),"SUPPORTED_BY",ref(oe))&&
    cd3.execution_receipt_sha256===await sha(r.data)&&
    cd3.observed_effect_sha256===await sha(od)&&
    oe.id===cd3.observed_effect_sha256&&
    od.authorization_id===ap.authorization_id&&
    od.action_sha256===cd3.action_sha256&&
    od.evidence_ref===cd3.evidence_ref&&
    od.result_sha256===cd3.result_sha256&&
    od.observation_sha256===await sha(oc)&&
    edge(p,ref(at3),"ATTESTS",ref(cl))&&
    atp.claim_sha256===await sha(cd3)&&
    eq(atp.claim,cd3);
  c.outcome={valid:ok};
  const[lok,lr]=await verifyLearning(cd3,atp,ev2.data,ano.data,af.data,ent,
    ap.authority_policy??{},ap.authority_ledger_head_hash??"");
  c.learning={valid:lok,reason:lr};
  if(!ok||!lok)return bad("outcome or learning binding failed");
  const eh=ent.find(x=>x.event_id===ev2.data.event_id)?.event_hash??null;
  c.post_learning_authority={valid:eh!==null&&af.data.ledger_head_hash===eh};
  if(!c.post_learning_authority.valid)
    return bad("post-learning authority is not ledger-bound");
  return{valid:true,protocol:PROTOCOL,root_digest:p.root_digest,package_sha256:ph,
    assertion_set_sha256:pkg.assertion_set_sha256,checks:c}}