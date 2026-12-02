import { readFile } from "node:fs/promises";
import vm from "node:vm";
import test from "node:test";
import assert from "node:assert/strict";

const source = await readFile(new URL("../ui/verify-package-crypto.js", import.meta.url), "utf8");
const context = vm.createContext({ TextEncoder });
vm.runInContext(source + "\nglobalThis.parseCanonicalJSON = parseCanonicalJSON; globalThis.canon = canon;", context);

test("preserves Python float tokens including zero and integral floats", () => {
  const parsed = context.parseCanonicalJSON('{"zero":0.0,"one":1.0,"integer":1}');
  assert.equal(parsed.canonical, '{"integer":1,"one":1.0,"zero":0.0}');
  assert.equal(context.canon(parsed.value), parsed.canonical);
});

test("preserves Python exponent spelling and nested numeric values", () => {
  const parsed = context.parseCanonicalJSON('{"outer":[1e-07,1e+20,{"n":-2.50e+03}]}');
  assert.equal(parsed.canonical, '{"outer":[1e-07,1e+20,{"n":-2.50e+03}]}');
});

test("sorts object keys by Unicode code point like Python", () => {
  const parsed = context.parseCanonicalJSON('{"𐀀":2,"":1}');
  assert.ok(parsed.canonical.indexOf("") < parsed.canonical.indexOf("𐀀"));
});

test("uses the last duplicate object key, matching Python json.loads", () => {
  const parsed = context.parseCanonicalJSON('{"x":0.0,"x":2.0}');
  assert.equal(parsed.canonical, '{"x":2.0}');
  assert.equal(parsed.value.x, 2);
});

test("rejects malformed or trailing JSON rather than hashing a prefix", () => {
  assert.throws(() => context.parseCanonicalJSON('{"x":1} trailing'));
  assert.throws(() => context.parseCanonicalJSON('{"x":1e999}'));
});
