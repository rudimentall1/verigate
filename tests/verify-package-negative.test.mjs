import { readFile } from "node:fs/promises";
import vm from "node:vm";
import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";

const crypto = webcrypto;

async function loadModule(relPath, context) {
  const source = await readFile(new URL(relPath, import.meta.url), "utf8");
  vm.runInContext(source, context);
}

async function loadVerifierStack(context) {
  await loadModule("../ui/verify-package-crypto.js", context);
  await loadModule("../ui/verify-package-assertions.js", context);
  await loadModule("../ui/verify-package-authority.js", context);
  await loadModule("../ui/verify-package-governance.js", context);
  await loadModule("../ui/verify-package-verify.js", context);
}

function makeContext() {
  return vm.createContext({
    TextEncoder,
    atob: (s) => Buffer.from(s, "base64").toString("binary"),
    crypto,
    console,
  });
}

async function loadReferencePackage() {
  const raw = await readFile(
    new URL("./fixtures/authority-lifecycle-proof-package.json", import.meta.url),
    "utf8",
  );
  return JSON.parse(raw);
}

function deepClone(value) {
  return JSON.parse(JSON.stringify(value));
}

test("positive control: committed reference package verifies VALID with pinned issuer key", async () => {
  const pkg = await loadReferencePackage();
  const context = makeContext();
  await loadVerifierStack(context);

  const issuerKey = pkg.__test_issuer_public_key_b64;
  assert.ok(issuerKey, "fixture must expose the issuer public key for pinning");

  const result = await context.verifyProofPackage(JSON.stringify(pkg), issuerKey, null);
  assert.equal(result.valid, true, JSON.stringify(result, null, 2));
  for (const [name, check] of Object.entries(result.checks)) {
    assert.equal(check.valid, true, `check ${name} must pass on the reference package`);
  }
});

test("tampered package payload fails closed with digest mismatch", async () => {
  const pkg = deepClone(await loadReferencePackage());
  const context = makeContext();
  await loadVerifierStack(context);
  const issuerKey = pkg.__test_issuer_public_key_b64;

  const intent = pkg.package.manifest.payload.nodes.find((n) => n.type === "action_intent");
  intent.data.metadata = intent.data.metadata ?? {};
  intent.data.metadata.arguments = { ...(intent.data.metadata.arguments ?? {}), quantity: 9999 };

  const result = await context.verifyProofPackage(JSON.stringify(pkg), issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /mismatch|invalid|failed/i);
});

test("wrong pinned issuer key fails closed at trust anchor", async () => {
  const pkg = deepClone(await loadReferencePackage());
  const context = makeContext();
  await loadVerifierStack(context);

  const keyPair = await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]);
  const raw = await crypto.subtle.exportKey("raw", keyPair.publicKey);
  const forgedB64 = Buffer.from(raw).toString("base64");
  assert.notEqual(forgedB64, pkg.__test_issuer_public_key_b64);

  const result = await context.verifyProofPackage(JSON.stringify(pkg), forgedB64, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /not trusted|trust anchor|pinned issuer/i);
});

test("altered manifest signature fails closed", async () => {
  const pkg = deepClone(await loadReferencePackage());
  const context = makeContext();
  await loadVerifierStack(context);
  const issuerKey = pkg.__test_issuer_public_key_b64;

  const manifest = pkg.package.manifest;
  assert.ok(manifest.signature, "fixture manifest must carry a signature");
  const bytes = Buffer.from(manifest.signature, "base64");
  bytes[bytes.length - 1] = bytes[bytes.length - 1] ^ 0x01;
  manifest.signature = bytes.toString("base64");

  pkg.package.manifest_sha256 = await context.sha(manifest);
  pkg.package_sha256 = await context.sha(pkg.package);

  const result = await context.verifyProofPackage(JSON.stringify(pkg), issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /signature/i);
});

test("wrong governance policy pin fails closed", async () => {
  const pkg = deepClone(await loadReferencePackage());
  const context = makeContext();
  await loadVerifierStack(context);
  const issuerKey = pkg.__test_issuer_public_key_b64;

  const wrongPin = "f".repeat(64);
  const result = await context.verifyProofPackage(JSON.stringify(pkg), issuerKey, wrongPin);
  assert.equal(result.valid, false);
  assert.match(result.reason, /governance policy|allowlist|not present/i);
});

test("correct governance policy digest pin verifies VALID and marks PINNED", async () => {
  const pkg = deepClone(await loadReferencePackage());
  const context = makeContext();
  await loadVerifierStack(context);
  const issuerKey = pkg.__test_issuer_public_key_b64;

  const attestorNode = pkg.package.manifest.payload.nodes.find(
    (n) => n.type === "attestor_authority",
  );
  assert.ok(attestorNode, "authority-lifecycle package must contain attestor_authority");

  const govAction = pkg.package.manifest.payload.nodes.find(
    (n) => n.type === "governance_action" && n.data?.attestor_id === attestorNode.id,
  );
  assert.ok(govAction, "attestor lineage governance_action must exist in the fixture");

  const correctPin = govAction.data.governance_policy_sha256;
  assert.ok(correctPin && correctPin.length === 64);

  const result = await context.verifyProofPackage(JSON.stringify(pkg), issuerKey, correctPin);
  assert.equal(result.valid, true, JSON.stringify(result, null, 2));
  const gov = result.checks.governance_policy_trust_anchor;
  assert.equal(gov.valid, true);
  assert.equal(gov.pinned, true, "supplying a correct pin must mark the result as PINNED");
});

test("malformed JSON package input fails closed", async () => {
  const context = makeContext();
  await loadVerifierStack(context);
  const issuerKey = (await loadReferencePackage()).__test_issuer_public_key_b64;

  const result = await context.verifyProofPackage("{not-json", issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /JSON/i);
});

test("removing a graph edge fails closed on graph integrity", async () => {
  const pkg = deepClone(await loadReferencePackage());
  const context = makeContext();
  await loadVerifierStack(context);
  const issuerKey = pkg.__test_issuer_public_key_b64;

  const payload = pkg.package.manifest.payload;
  assert.ok(payload.edges.length > 0, "fixture must have edges");
  payload.edges.splice(0, 1);

  const result = await context.verifyProofPackage(JSON.stringify(pkg), issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /mismatch|graph|integrity|assertion/i);
});
