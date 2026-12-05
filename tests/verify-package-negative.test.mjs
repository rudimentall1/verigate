import { readFile } from "node:fs/promises";
import vm from "node:vm";
import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";

// Browser ProofPackage verifier — negative (fail-closed) tests.
//
// The fixture is parsed ONLY through the verifier's own parseCanonicalJSON,
// which preserves Python numeric tokens (1.0 stays 1.0). Plain JSON.parse
// would erase that distinction and break canonical digest comparisons.
// Mutations are applied to the parseCanonicalJSON value tree and the package
// is re-serialized with the verifier's own canon() and sha().

const crypto = webcrypto;

const FIXTURE_URL = new URL("./fixtures/authority-lifecycle-proof-package.json", import.meta.url);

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

async function loadFixtureText() {
  return readFile(FIXTURE_URL, "utf8");
}

// Extract only string metadata with plain JSON (safe: strings survive any
// round-trip; digest-relevant numbers are never touched here).
async function readFixtureStrings() {
  const raw = await loadFixtureText();
  const meta = JSON.parse(raw);
  return {
    raw,
    issuerKey: meta.__test_issuer_public_key_b64,
    governancePolicyDigest: meta.__test_governance_policy_sha256,
  };
}

// Open the fixture as a mutable parseCanonicalJSON tree plus canonical
// re-serialization helpers bound to the verifier's own implementation.
async function openMutablePackage() {
  const raw = await loadFixtureText();
  const context = makeContext();
  await loadVerifierStack(context);
  const root = context.parseCanonicalJSON(raw).value;
  const sha = vm.runInContext("sha", context);
  return {
    context,
    root,
    canon: (x) => context.canon(x),
    serializeEnvelope: async (pkg) => {
      pkg.manifest_sha256 = await sha(pkg.manifest);
      const digest = await sha(pkg);
      return '{"package":' + context.canon(pkg) + ',"package_sha256":"' + digest + '"}';
    },
  };
}

test("positive control: committed fixture verifies VALID with pinned issuer key", async () => {
  const { raw, issuerKey } = await readFixtureStrings();
  assert.ok(issuerKey, "fixture must expose the issuer public key");

  const context = makeContext();
  await loadVerifierStack(context);
  const result = await context.verifyProofPackage(raw, issuerKey, null);
  assert.equal(result.valid, true, JSON.stringify(result, null, 2));
  for (const [name, check] of Object.entries(result.checks)) {
    assert.equal(check.valid, true, `check ${name} must pass on the reference package`);
  }
});

test("tampered intent payload fails closed", async () => {
  const { issuerKey } = await readFixtureStrings();
  const mut = await openMutablePackage();

  const intent = mut.root.package.manifest.payload.nodes.find(
    (n) => n.type === "action_intent",
  );
  assert.ok(intent, "fixture must contain an action_intent node");
  intent.data.metadata = intent.data.metadata ?? {};
  intent.data.metadata.arguments = { ...(intent.data.metadata.arguments ?? {}), quantity: 9999 };

  const text = await mut.serializeEnvelope(mut.root.package);
  const result = await mut.context.verifyProofPackage(text, issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /mismatch|invalid|failed|differs/i);
});

test("wrong pinned issuer key fails closed at trust anchor", async () => {
  const { raw } = await readFixtureStrings();
  const mut = await openMutablePackage();

  const keyPair = await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]);
  const rawKey = await crypto.subtle.exportKey("raw", keyPair.publicKey);
  const forgedB64 = Buffer.from(rawKey).toString("base64");

  const result = await mut.context.verifyProofPackage(raw, forgedB64, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /not trusted|trust anchor|pinned/i);
});

test("altered manifest signature fails closed with consistent digests", async () => {
  const { issuerKey } = await readFixtureStrings();
  const mut = await openMutablePackage();

  const manifest = mut.root.package.manifest;
  assert.ok(manifest.signature, "fixture manifest must carry a signature");
  const bytes = Buffer.from(manifest.signature, "base64");
  bytes[bytes.length - 1] = bytes[bytes.length - 1] ^ 0x01;
  manifest.signature = bytes.toString("base64");

  // Envelope digests recomputed through the verifier's own canonical
  // pipeline, so the failure lands specifically on the signature check.
  const text = await mut.serializeEnvelope(mut.root.package);
  const result = await mut.context.verifyProofPackage(text, issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /signature/i);
});

test("wrong governance policy pin fails closed", async () => {
  const { raw, issuerKey } = await readFixtureStrings();
  const mut = await openMutablePackage();

  const wrongPin = "f".repeat(64);
  const result = await mut.context.verifyProofPackage(raw, issuerKey, wrongPin);
  assert.equal(result.valid, false);
  assert.match(result.reason, /governance policy|allowlist|not present/i);
});

test("correct governance policy digest pin verifies VALID and marks PINNED", async () => {
  const { raw, issuerKey, governancePolicyDigest } = await readFixtureStrings();
  const mut = await openMutablePackage();

  let pin = governancePolicyDigest;
  if (!pin) {
    const attestor = mut.root.package.manifest.payload.nodes.find(
      (n) => n.type === "attestor_authority",
    );
    const govAction = mut.root.package.manifest.payload.nodes.find(
      (n) => n.type === "governance_action" && n.data?.attestor_id === attestor?.id,
    );
    pin = govAction?.data?.governance_policy_sha256;
  }
  assert.ok(pin && pin.length === 64, "fixture must expose a governance policy digest");

  const trustedPolicyDigests = mut.context.normalizeTrustedPolicyDigests(pin);
  const result = await mut.context.verifyProofPackage(raw, issuerKey, trustedPolicyDigests);
  assert.equal(result.valid, true, JSON.stringify(result, null, 2));
  const gov = result.checks.governance_policy_trust_anchor;
  assert.equal(gov.valid, true);
  assert.equal(gov.pinned, true, "a correct pin must mark the result as PINNED");
});

test("malformed JSON package input fails closed", async () => {
  const { issuerKey } = await readFixtureStrings();
  const mut = await openMutablePackage();

  const result = await mut.context.verifyProofPackage("{not-json", issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /JSON/i);
});

test("removing a graph edge fails closed", async () => {
  const { issuerKey } = await readFixtureStrings();
  const mut = await openMutablePackage();

  const payload = mut.root.package.manifest.payload;
  assert.ok(payload.edges.length > 0, "fixture must have edges");
  payload.edges.splice(0, 1);

  const text = await mut.serializeEnvelope(mut.root.package);
  const result = await mut.context.verifyProofPackage(text, issuerKey, null);
  assert.equal(result.valid, false);
  assert.match(result.reason, /mismatch|graph|integrity|assertion/i);
});
