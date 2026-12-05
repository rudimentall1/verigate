"use strict";
// Canonical JSON compatible with Python json.dumps(sort_keys=True, separators=(",",":"), ensure_ascii=False).
// The parser retains numeric source tokens: JSON.parse() would erase distinctions such as 0 vs 0.0.
const canonicalJSON = new WeakMap();
function compareCodepoints(a,b){
  const aa=Array.from(a,c=>c.codePointAt(0)),bb=Array.from(b,c=>c.codePointAt(0));
  for(let i=0;i<Math.min(aa.length,bb.length);i++){if(aa[i]!==bb[i])return aa[i]-bb[i]}
  return aa.length-bb.length;
}
function canon(x){
  if(x!==null&&typeof x==="object"&&canonicalJSON.has(x))return canonicalJSON.get(x);
  if(x===null||typeof x==="number"||typeof x==="boolean"){
    if(typeof x==="number"){if(!isFinite(x))throw new Error("non-finite number in payload");return JSON.stringify(x)}
    return JSON.stringify(x)}
  if(typeof x==="string")return JSON.stringify(x);
  if(Array.isArray(x))return "["+x.map(canon).join(",")+"]";
  if(typeof x==="object")return "{"+Object.keys(x).sort(compareCodepoints).map(k=>canon(k)+":"+canon(x[k])).join(",")+"}";
  throw new Error("unsupported type in payload")
}
function parseCanonicalJSON(source){
  if(typeof source!=="string")throw new Error("JSON input must be text");
  let i=0;
  const ws=()=>{while(i<source.length&&/[\x20\t\r\n]/.test(source[i]))i++};
  function string(){
    const start=i++;
    while(i<source.length){
      const ch=source[i++];
      if(ch==='"')return JSON.parse(source.slice(start,i));
      if(ch==="\\"){if(i>=source.length)throw new Error("invalid JSON escape");i++}
      else if(ch<" ")throw new Error("invalid control character in JSON string");
    }
    throw new Error("unterminated JSON string");
  }
  function value(){
    ws();
    const ch=source[i];
    if(ch==='"'){const v=string();return{value:v,canonical:JSON.stringify(v)}}
    if(ch==="["){
      i++;ws();const a=[],parts=[];
      if(source[i]==="]"){i++;canonicalJSON.set(a,"[]");return{value:a,canonical:"[]"}}
      while(true){
        const x=value();a.push(x.value);parts.push(x.canonical);ws();
        if(source[i]==="]"){i++;break}
        if(source[i]!==",")throw new Error("invalid JSON array separator");
        i++;ws();
      }
      const c="["+parts.join(",")+"]";canonicalJSON.set(a,c);return{value:a,canonical:c};
    }
    if(ch==="{"){
      i++;ws();const o={},members=new Map();
      if(source[i]==="}"){i++;canonicalJSON.set(o,"{}");return{value:o,canonical:"{}"}}
      while(true){
        if(source[i]!=='"')throw new Error("JSON object key must be a string");
        const k=string();ws();
        if(source[i]!==":")throw new Error("missing colon after JSON object key");
        i++;const x=value();
        members.set(k,x);
        Object.defineProperty(o,k,{value:x.value,writable:true,enumerable:true,configurable:true});
        ws();
        if(source[i]==="}"){i++;break}
        if(source[i]!==",")throw new Error("invalid JSON object separator");
        i++;ws();
      }
      const keys=[...members.keys()].sort(compareCodepoints);
      const c="{"+keys.map(k=>JSON.stringify(k)+":"+members.get(k).canonical).join(",")+"}";
      canonicalJSON.set(o,c);return{value:o,canonical:c};
    }
    for(const [token,v] of [["true",true],["false",false],["null",null]]){
      if(source.startsWith(token,i)){i+=token.length;return{value:v,canonical:token}}
    }
    const match=source.slice(i).match(/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/);
    if(match){
      i+=match[0].length;
      const n=Number(match[0]);
      if(!Number.isFinite(n))throw new Error("non-finite number in payload");
      return{value:n,canonical:match[0]};
    }
    throw new Error("invalid JSON value");
  }
  const parsed=value();ws();
  if(i!==source.length)throw new Error("trailing data after JSON value");
  return parsed;
}
const bo=x=>new TextEncoder().encode(canon(x));
async function h(b){const d=await crypto.subtle.digest("SHA-256",b);return [...new Uint8Array(d)].map(x=>x.toString(16).padStart(2,"0")).join("")}
const sha=async x=>h(bo(x));
function b64(s){
  s=String(s).replace(/\s+/g,"");
  if(!/^[A-Za-z0-9+/]*={0,2}$/.test(s))throw new Error("invalid base64");
  const padding=(s.match(/=+$/)||[""])[0].length;
  const length=s.length-padding;
  const remainder=length%4;
  if(remainder===1)throw new Error("invalid base64 length");
  if(padding && (s.length%4!==0 || padding!==(4-remainder)%4))
    throw new Error("invalid base64 padding");
  const b=atob(s),u=new Uint8Array(b.length);
  for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
  return u;
}
const hex64=v=>typeof v==="string"&&/^[0-9a-fA-F]{64}$/.test(v);
const isNum=v=>typeof v==="number"&&isFinite(v)&&!Number.isNaN(v);
function ft(v){if(typeof v==="boolean"||typeof v==="object"||v===null)return null;const t=Number(v);return isNum(t)?t:null}
const eq=(a,b)=>canon(a)===canon(b);
const ref=n=>n.type+":"+n.id;
function node(p,k){const m=p.nodes.filter(n=>n.type===k);return m.length===1?m[0]:null}
function edge(p,a,r,b){return p.edges.some(e=>e.from===a&&e.relation===r&&e.to===b)}
async function merkle(p){const l=[];for(const n of p.nodes)l.push(await h(new TextEncoder().encode("node:"+await sha(n.data))));for(const e of p.edges)l.push(await h(new TextEncoder().encode("edge:"+await sha(e))));if(!l.length)return h(new TextEncoder().encode("VERIGATE-EVIDENCE-MERKLE:v1:empty"));let lv=[...l].sort();while(lv.length>1){if(lv.length%2)lv.push(lv[lv.length-1]);const nx=[];for(let i=0;i<lv.length;i+=2)nx.push(await h(new TextEncoder().encode("pair:"+lv[i]+":"+lv[i+1])));lv=nx}return lv[0]}
async function ikey(b){if(b.length!==32)throw new Error("Ed25519 public key must be 32 bytes");return crypto.subtle.importKey("raw",b,{name:"Ed25519"},false,["verify"])}
const vsig=async(k,s,p)=>crypto.subtle.verify({name:"Ed25519"},k,s,bo(p));