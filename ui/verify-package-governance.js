"use strict";
// Governance quorum + attestor lineage (tools/verigate_proof_verifier.py semantics).
// Historical quorum time: first instant all signatures existed; expiry/revocation
// of the attestor are evaluated at attested_at, not against today's clock.
async function verifyGovernance(p,aid){
  const by={};for(const n of p.nodes)by[ref(n)]=n;
  const acts=p.nodes.filter(n=>n.type==="governance_action"&&n.data&&
    n.data.attestor_id===aid&&edge(p,"attestor_authority:"+aid,"DERIVED_FROM",ref(n)));
  if(!acts.length)return[false,"attestor governance lineage is missing"];
  let prev=null;
  for(const an of acts){
    const a=an.data,sa={};
    for(const[k,v]of Object.entries(a))if(k!=="effective_at")sa[k]=v;
    const ar="governance_action:"+an.id;
    if(a.action_id!==an.id)return[false,"governance action ID does not match its evidence node"];
    const pe=p.edges.filter(e=>e.relation==="GOVERNS"&&e.to===ar);
    if(pe.length!==1)return[false,"governance action must have exactly one policy"];
    const pn=by[pe[0].from];
    if(!pn||pn.type!=="governance_policy")return[false,"governance policy evidence is missing"];
    const raw=pn.data;
    if(!raw||raw.governance_version!==1)return[false,"governance policy evidence is malformed"];
    const mem=raw.members,rr=raw.required_roles??{},aa=raw.allowed_actions??["AUTHORITY_RESET"];
    if(!Array.isArray(mem)||typeof rr!=="object")
      return[false,"governance policy members or role requirements are malformed"];
    if(!Array.isArray(aa))return[false,"governance policy allowed actions are malformed"];
    const mm={},ks=new Set();
    let ok=true;
    try{
      for(const m of mem){
        if(!m||typeof m!=="object"){ok=false;break}
        const g=m.governor_id,r=m.role,rk=b64(m.public_key_b64);
        if(rk.length!==32){ok=false;break}
        if(await h(rk)!==g){ok=false;break}
        if(typeof r!=="string"||!r||g in mm||ks.has(m.public_key_b64)){ok=false;break}
        mm[g]={role:r,key:await ikey(rk)};
        ks.add(m.public_key_b64)}}
    catch{ok=false}
    if(!ok)return[false,"governance policy member evidence is malformed"];
    const th=raw.threshold,lf=raw.max_approval_lifetime_seconds??300,ver=raw.version??1;
    const po={governance_version:1,policy_id:raw.policy_id,version:ver,threshold:th,
      members:mem.map(m=>({governor_id:m.governor_id,role:m.role,public_key_b64:m.public_key_b64})),
      required_roles:Object.fromEntries(Object.entries(rr).map(([r,c])=>[r,Number(c)])),
      max_approval_lifetime_seconds:lf,allowed_actions:aa};
    if(!Number.isInteger(th)||th<1||th>Object.keys(mm).length||lf<=0||
        !Number.isInteger(ver)||ver<1||!raw.policy_id||
        aa.some(x=>typeof x!=="string"||!x))
      return[false,"governance policy thresholds or metadata are invalid"];
    if(Object.entries(po.required_roles).some(([r,c])=>!r||c<1))
      return[false,"governance policy required roles are invalid"];
    const roleCount=r=>Object.values(mm).filter(m=>m.role===r).length;
    if(Object.entries(po.required_roles).some(([r,c])=>c>roleCount(r)))
      return[false,"governance policy requires unavailable roles"];
    if(await sha(po)!==a.governance_policy_sha256)
      return[false,"governance action policy fingerprint mismatch"];
    if(a.attestor_id!==aid||!aa.includes(a.action))
      return[false,"governance action is not allowed for this attestor"];
    if(a.governance_version!==1)return[false,"unsupported governance action version"];
    for(const f of["action_id","reason","nonce"])
      if(typeof a[f]!=="string"||!a[f])return[false,"governance action fields are invalid"];
    const is=a.issued_at,xs=a.expires_at;
    if(!isNum(is)||!isNum(xs)||ft(is)===null||ft(xs)===null||xs<=is||xs-is>lf)
      return[false,"governance action timestamps are invalid"];
    const ae=p.edges.filter(e=>e.relation==="APPROVES"&&e.to===ar);
    if(!ae.length)return[false,"governance action has no approvals"];
    const aps=[],it=[is],sg=new Set(),sn=new Set(),rc={};
    for(const e of ae){
      const an2=by[e.from];
      if(!an2||an2.type!=="governance_approval")
        return[false,"governance approval evidence is missing"];
      const s=an2.data,ap2=s?.payload;
      if(!ap2||typeof ap2!=="object"||ap2.approval_id!==an2.id)
        return[false,"governance approval identity is inconsistent"];
      if(s.algorithm!=="Ed25519"||ap2.governance_version!==1)
        return[false,"unsupported governance approval format"];
      if(ap2.action_digest!==await sha(sa))
        return[false,"governance approval targets a different action"];
      const g=ap2.governor_id,m=mm[g];
      if(!m||m.role!==ap2.role)return[false,"governance signer is not authorized for this role"];
      if(sg.has(g))return[false,"duplicate governance signer"];
      const nc=ap2.nonce;
      if(typeof nc!=="string"||!nc||sn.has(nc))
        return[false,"duplicate or invalid governance approval nonce"];
      const ai=ap2.issued_at,ax=ap2.expires_at;
      if(!isNum(ai)||!isNum(ax)||ft(ai)===null||ft(ax)===null||ax<=ai||ax-ai>lf)
        return[false,"governance approval timestamps are invalid"];
      let ok2;
      try{ok2=await vsig(m.key,b64(s.signature),ap2)}
      catch{ok2=false}
      if(!ok2)return[false,"governance approval signature is invalid"];
      it.push(ai);sg.add(g);sn.add(nc);
      rc[ap2.role]=(rc[ap2.role]??0)+1;
      aps.push(s)}
    const vt=Math.max(...it);
    if(xs<=vt)return[false,"governance action expired before the complete quorum existed"];
    const ra=a.effective_at,ea=ra==null?vt:ft(ra);
    if(ea===null||ea<vt||ea>=xs)
      return[false,"governance action application timestamp is invalid"];
    if(prev!==null&&ea<prev)
      return[false,"governance action application times are not chronological"];
    prev=ea;
    if(aps.length<th)return[false,"governance approval threshold was not reached"];
    for(const[r,c]of Object.entries(po.required_roles))
      if((rc[r]??0)<c)return[false,"governance required role missing: "+r];
    if(aps.some(s=>s.payload.expires_at<=vt||s.payload.issued_at>vt+60))
      return[false,"governance approval was not valid when the complete quorum existed"];
    if(is>vt+60)return[false,"governance action issue time is invalid"]}
  return[true,"governance policy, signatures and quorum verified"]}
function resolveAttestorAuthorityAt(p,aid,ad,at2){
  const ts=ft(at2),cr=ft(ad?.created_at);
  if(ts===null||cr===null||ts<cr)
    return[null,"outcome attestation time is invalid for registered attestor authority"];
  const by={};for(const n of p.nodes)by[ref(n)]=n;
  const acts=p.nodes.filter(n=>n.type==="governance_action"&&n.data&&
    n.data.attestor_id===aid&&edge(p,"attestor_authority:"+aid,"DERIVED_FROM",ref(n)));
  const ea=[];
  for(const an of acts){
    const a=an.data,ar=ref(an);
    const pe=p.edges.filter(e=>e.relation==="APPROVES"&&e.to===ar);
    const it=[ft(a.issued_at)];
    for(const e of pe)it.push(ft(by[e.from]?.data?.payload?.issued_at));
    if(it.some(v=>v===null))
      return[null,"governance action or approval timestamps are invalid"];
    const vt=Math.max(...it),xe=ft(a.expires_at),ra=a.effective_at,ev2=ra==null?vt:ft(ra);
    if(xe===null||ev2===null||ev2<vt||ev2>=xe)
      return[null,"governance action application timestamp is invalid"];
    ea.push([ev2,a])}
  let st=null,prev=null;
  for(const[ev2,a]of ea){
    if(prev!==null&&ev2<prev)
      return[null,"attestor governance history is not chronologically ordered"];
    prev=ev2;
    if(ev2>ts)continue;
    const op=a.action;
    if(op==="ATTESTOR_REGISTER"){
      if(st!==null)return[null,"attestor governance lineage contains duplicate registration"];
      st={status:"ACTIVE"}}
    else if(st===null)return[null,"attestor governance lineage changes an unregistered authority"];
    if(op==="ATTESTOR_REGISTER"||op==="ATTESTOR_ROTATE"){
      let rk;
      try{rk=b64(a.public_key_b64)}
      catch{return[null,"governance action contains an invalid attestor public key"]}
      if(rk.length!==32)return[null,"governance action contains an invalid attestor public key"];
      if(!["EXECUTOR","EXTERNAL_VERIFIER","CHAIN_VERIFIER"].includes(a.attestor_type))
        return[null,"governance action contains an invalid attestor type"];
      st.public_key_b64=a.public_key_b64;
      st.key_bytes=rk;
      st.attestor_type=a.attestor_type;
      st.expires_at=a.attestor_expires_at;
      if(op==="ATTESTOR_REGISTER"){st.status="ACTIVE";st.revoked_at=null}}
    else if(op==="ATTESTOR_ACTIVATE"){st.status="ACTIVE";st.revoked_at=null}
    else if(op==="ATTESTOR_REVOKE"){st.status="REVOKED";st.revoked_at=ev2}
    else if(op==="ATTESTOR_EXPIRE")st.status="EXPIRED";
    else return[null,"unsupported attestor governance action"]}
  if(st===null||st.status!=="ACTIVE")
    return[null,"attestor authority was not active at outcome attestation time"];
  const xp=st.expires_at;
  if(xp!=null&&(ft(xp)===null||ts>=xp))
    return[null,"attestor authority had expired before outcome attestation"];
  return[{...ad,...st,status:"ACTIVE",revoked_at:null},""]}
async function verifyOutcomeAttestation(att,atr){
  if(!att||att.algorithm!=="Ed25519")
    return[false,"unsupported outcome attestation signature algorithm"];
  const pl=att.payload;
  if(!pl||typeof pl!=="object")return[false,"outcome attestation payload is malformed"];
  if(pl.attestor_id!==atr.attestor_id)
    return[false,"outcome attestation signer identity mismatch"];
  const rt=atr.attestor_type,et=rt==="EXECUTOR"?"EXECUTOR_SELF_REPORT":rt;
  if(!["EXECUTOR_SELF_REPORT","EXTERNAL_VERIFIER","CHAIN_VERIFIER"].includes(et))
    return[false,"registered outcome attestor type is invalid"];
  if(pl.attestor_type!==et)
    return[false,"outcome attestation type does not match registered attestor"];
  const aa=pl.attested_at,cr=atr.created_at;
  if(!isNum(aa)||ft(aa)===null||!isNum(cr)||ft(cr)===null||aa<cr)
    return[false,"outcome attestation time is invalid for registered attestor authority"];
  for(const[f,l]of[["expires_at","expiry"],["revoked_at","revocation"]]){
    const b=atr[f];
    if(b!=null){
      if(!isNum(b)||ft(b)===null)return[false,"registered attestor "+l+" time is invalid"];
      if(aa>=b)return[false,"outcome attestor authority had "+l+" before attestation"]}}
  try{
    const rk=b64(atr.public_key_b64);
    if(rk.length!==32)return[false,"registered attestor Ed25519 public key must be 32 bytes"];
    if(await h(rk)!==atr.key_id)
      return[false,"registered attestor public-key fingerprint mismatch"];
    const k=await ikey(rk);
    if(!(await vsig(k,b64(att.signature),pl)))
      return[false,"outcome attestation signature verification failed"]}
  catch{return[false,"outcome attestation signature verification failed"]}
  return[true,"outcome attestation signature and historical authority verified"]}
function normalizeTrustedPolicyDigests(text){
  if(!text.trim())return null;
  const s=new Set();
  for(const x of text.split(/\s+/).filter(Boolean)){
    if(!hex64(x))
      throw new Error("trusted governance policy digest must be exactly 64 hexadecimal characters");
    s.add(x.toLowerCase())}
  return s}
function governancePolicyTrustAnchor(p,aid,tr){
  const acts=p.nodes.filter(n=>n.type==="governance_action"&&n.data&&
    n.data.attestor_id===aid&&edge(p,"attestor_authority:"+aid,"DERIVED_FROM",ref(n)));
  const pd=[...new Set(acts.map(a=>a.data.governance_policy_sha256))].sort();
  if(!acts.length||!pd.length||pd.some(d=>typeof d!=="string"))
    return{valid:false,pinned:tr!==null,policy_sha256:pd,
      trusted_policy_sha256:[...(tr??[])],untrusted_policy_sha256:pd,
      reason:"governance policy digests are missing from attestor lineage"};
  if(tr===null)
    return{valid:true,pinned:false,policy_sha256:pd,
      trusted_policy_sha256:[],untrusted_policy_sha256:[],
      reason:"no trusted governance policy digest supplied; policy integrity and quorum are verified, but the governance roster is not externally pinned"};
  const un=pd.filter(d=>!tr.has(d.toLowerCase())).sort();
  if(un.length)
    return{valid:false,pinned:true,policy_sha256:pd,
      trusted_policy_sha256:[...tr].sort(),untrusted_policy_sha256:un,
      reason:"governance policy digest is not present in the trusted allowlist: "+un.join(", ")};
  return{valid:true,pinned:true,policy_sha256:pd,
    trusted_policy_sha256:[...tr].sort(),untrusted_policy_sha256:[],
    reason:"every governance policy in the attestor lineage matches the trusted allowlist"}}