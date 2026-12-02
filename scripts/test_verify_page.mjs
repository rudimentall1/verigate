#!/usr/bin/env node
// Tests the browser canonicalization (ui/verify.html) against Python's
// json.dumps(sort_keys=True, separators=(",", ":")) contract used by
// attest/sign.py. Cross-checked against real receipts where available.
//
// Usage: node scripts/test_verify_page.mjs

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const html = readFileSync(join(here, "..", "ui", "verify.html"), "utf8");

// Extract the canonical() function from the page source and eval it in a
// sandbox-ish way: simplest reliable approach is to grab the script body.
const scriptMatch = html.match(/<script>([\s\S]*)<\/script>/);
assert.ok(scriptMatch, "verify.html must contain a script block");
const fnMatch = scriptMatch[1].match(/function canonical\(value\) \{[\s\S]*?\n\}/);
assert.ok(fnMatch, "verify.html must define canonical()");
const canonical = new Function(fnMatch[0] + "\nreturn canonical;")();

// Reference vectors: Python json.dumps(obj, sort_keys=True, separators=(",",":"))
const cases = [
  [{}, "{}"],
  [[], "[]"],
  [{"b": 1, "a": 2}, '{"a":2,"b":1}'],
  [{"z": {"y": [1, 2, {"x": null}]}, "a": true}, '{"a":true,"z":{"y":[1,2,{"x":null}]}}'],
  [{"s": "quote\"\\\n\t\u00e9"}, '{"s":"quote\\"\\\\\\n\\t\\u00e9"}'],
  [{"nested": {"c": 3, "a": [{"z": false, "a": 0}]}}, '{"nested":{"a":[{"a":0,"z":false}],"c":3}}'],
];

for (const [input, expected] of cases) {
  const actual = canonical(input);
  assert.equal(actual, expected, `canonical mismatch for ${JSON.stringify(input)}`);
}
console.log("canonical(): all reference vectors match Python json.dumps contract");
