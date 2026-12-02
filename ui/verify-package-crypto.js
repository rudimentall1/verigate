"use strict";
// Canonical JSON — byte-identical to Python json.dumps(x, sort_keys=True, separators=(",",":"), ensure_ascii=False).
function canon(x){
  if(x===null||typeof x==="number"||typeof x==="boolean"){
    if(typeof x==="number"){if(!isFinite(x))throw new Error("non-finite number in payload");return JSON.stringify(x)}
    return JSON.stringify(x)}
  if(typeof x==="string")return JSON.stringify(x);
  if(Array.isArray(x))return "["+x.map(canon).join(",")+"]";
  if(typeof x==="object")return "{"+Object.keys(x).sort().map(k=>canon(k)+":"+canon(x[k])).join(",")+"}";
  throw new Error("unsupported type in payload")}
const bo=x=>new TextEncoder().encode(canon(x));
async function h(b){const d=await crypto.subtle.digest("SHA-256",b);return [...new Uint8Array(d)].map(x=>x.toString(16).padStart(2,"0")).join("")}
const sha=async x=>h(bo(x));
function b64(s){s=String(s).replace(/\s+/g,"");if(!/^[A-Za-z0-9+/]*={0,2}$/.test(s))throw new Error("invalid base64");if((s.replace(/=+$/,"").length*6)%8!==0)throw new Error("invalid base64 length");const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return u}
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