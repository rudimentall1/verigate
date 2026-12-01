#!/usr/bin/env node
/**
 * send_usdc_base_sepolia.mjs — broadcast the pilot's authorized USDC transfer
 * on Base Sepolia (chain 84532) using Circle-native USDC.
 *
 * Safety contract (mirrors _docs/LIVE-USDC-RUNBOOK.md):
 *   1. Secrets come only from a local .env file (never committed).
 *   2. chainId is verified against 84532 before and after connecting.
 *   3. The transaction must exactly match the signed authorization's bound
 *      facts in data/pilot_receipt.json: token contract (tx.to), payee and
 *      amount units (ERC-20 transfer calldata), chain id. Any mismatch aborts
 *      before signing (tamper-binding).
 *   4. On any failure the script exits non-zero and never masks a failure
 *      as success (AGENTS.md truthfulness rule).
 *
 * Usage:
 *   VERIGATE_PILOT_AUTH=data/pilot_receipt.json node scripts/send_usdc_base_sepolia.mjs
 */
import fs from "node:fs";
import { ethers } from "ethers";

const BASE_SEPOLIA_CHAIN_ID = 84532n;
const ERC20_TRANSFER_SELECTOR = "a9059cbb";
const MAX_AMOUNT_UNITS = 10000n; // 0.01 USDC at 6 decimals — pilot ceiling

function fail(message) {
  process.stderr.write(`ABORT: ${message}\n`);
  process.exit(1);
}

function loadEnv() {
  const env = {};
  for (const line of fs.readFileSync(".env", "utf8").split(/\r?\n/)) {
    const i = line.indexOf("=");
    if (i > 0) {
      const key = line.slice(0, i).trim();
      const value = line.slice(i + 1).trim();
      if (key && !key.startsWith("#")) env[key] = value;
    }
  }
  return env;
}

const env = loadEnv();
if (!env.BASE_SEPOLIA_RPC) fail("missing BASE_SEPOLIA_RPC in .env");
if (!env.VERIGATE_USDC_OPERATOR_KEY) fail("missing VERIGATE_USDC_OPERATOR_KEY in .env");

const authPath = process.env.VERIGATE_PILOT_AUTH || "data/pilot_receipt.json";
let receipt;
try {
  receipt = JSON.parse(fs.readFileSync(authPath, "utf8"));
} catch (err) {
  fail(`cannot read pilot receipt at ${authPath}: ${err.message}`);
}

// ---- Bind every on-chain fact against the signed authorization ----
const envelope = receipt?.tx_envelope ?? null;
const payment = receipt?.payment ?? null;
if (!envelope || !payment) {
  fail("pilot receipt is missing tx_envelope/payment (run scripts/run_pilot_usdc.py first)");
}
if (receipt.dry_run === true) {
  fail("this receipt was produced in --dry-run mode; run scripts/run_pilot_usdc.py without --dry-run first");
}
if (envelope.chain_id !== 84532) fail(`authorization chain_id ${envelope.chain_id} is not Base Sepolia`);

const calldata = String(envelope.data || "").toLowerCase();
const txTo = String(envelope.to || "").toLowerCase();
const tokenContract = String(payment.token_contract || "").toLowerCase();
const payee = String(payment.payee || "").toLowerCase();
const amountUnits = BigInt(payment.amount_units || "0");

if (!/^0x[0-9a-f]{8}/.test(calldata)) fail("authorization has no ERC-20 calldata");
if (calldata.slice(2, 10) !== ERC20_TRANSFER_SELECTOR) {
  fail(`unexpected selector ${calldata.slice(2, 10)} (expected ERC-20 transfer)`);
}
if (!/^0x[0-9a-f]{40}$/.test(tokenContract)) fail("invalid token_contract in authorization");
if (!/^0x[0-9a-f]{40}$/.test(payee)) fail("invalid payee in authorization");
if (amountUnits <= 0n) fail("amount_units must be positive");
if (amountUnits > MAX_AMOUNT_UNITS) fail(`amount ${amountUnits} exceeds pilot ceiling ${MAX_AMOUNT_UNITS}`);
if (txTo !== tokenContract) fail("tx.to does not match the authorized token contract");
if (!calldata.includes(payee.slice(2))) fail("calldata does not bind the authorized payee");
if (!calldata.includes(amountUnits.toString(16).padStart(64, "0"))) {
  fail("calldata does not bind the authorized amount (exact match failed)");
}

// ---- Connect, verify chain, broadcast ----
const provider = new ethers.JsonRpcProvider(env.BASE_SEPOLIA_RPC);
if ((await provider.getNetwork()).chainId !== BASE_SEPOLIA_CHAIN_ID) {
  fail("RPC is not Base Sepolia (chain 84532)");
}

const signer = new ethers.Wallet(env.VERIGATE_USDC_OPERATOR_KEY, provider);

const sent = await signer.sendTransaction({
  chainId: Number(BASE_SEPOLIA_CHAIN_ID),
  to: tokenContract,
  value: 0n,
  data: calldata,
});
const txReceipt = await sent.wait();
if (txReceipt?.status !== 1) fail(`transaction failed on-chain (status ${txReceipt?.status})`);

process.stdout.write(
  JSON.stringify(
    {
      transaction_hash: sent.hash,
      from: signer.address,
      to: tokenContract,
      payee,
      amount_units: amountUnits.toString(),
      status: "ok",
      block_number: txReceipt.blockNumber,
      gas_used: txReceipt.gasUsed.toString(),
    },
    null,
    2,
  ) + "\n",
);
