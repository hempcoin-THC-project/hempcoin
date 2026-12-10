#!/usr/bin/env node
// THC on Base bridge service. Roles, meant to run on separate machines run by separate people:
//
//   relayer   Owns the bridge guarded vault on the HempCoin chain and the bridge key on Base.
//             Deposits tagged "THCB"+Base address: asks the token to mint (requestMint) once confirmed.
//             Redeem events on finalized Base blocks: asks for a release from the vault, recording
//             "THCR"+Base tx hash+log index on chain. A redeem that names anything but a post quantum vault
//             address is refunded on Base instead. Merges the vault's small coins when there are many.
//   return    Relayer, run by a person: sends a deposit that can not be minted back to the address that paid it.
//   cosigner  Holds the second key on both sides: the approver of the guarded vault and the attester on Base.
//             It checks everything itself and trusts nothing the relayer says. It also checks that the vault
//             really has it as the only approver and exactly the agreed guardians. Mints: the deposit must be
//             in the vault, paid from outside, deep enough, the same on a second HempCoin node, with that exact
//             amount and Base address. Refunds: the burn must be real and its address unpayable. Releases: a
//             final burn agreed by two Base providers, paid once, to that vault address, for the burned amount
//             less the fee, with a capped fee and the change back in the vault.
//   rebuild   Cosigner only, after losing its state file: rebuilds what was already paid from the chains
//             and from the cosigner wallet's own record of what it signed.
//   reserves  Prints THC locked versus THC on Base. Locked must always be at least the Base supply.
//   watch     For anyone: alarms (exit code 3) on a pause, a key or limit change, or a reserves gap.
//
// Settings (environment):
//   THC_RPC=http://user:pass@127.0.0.1:36778/wallet/bridge   wallet RPC (relayer: owner wallet, cosigner: approver wallet)
//   THC_NODE=http://user:pass@127.0.0.1:36778                node RPC; the cosigner's node must run with -txindex=1
//   THC_NODE2=http://...                                      cosigner: a second HempCoin node, run elsewhere, that must agree
//   BRIDGE_VAULT=thc1y...  BRIDGE_OWNER=thc1z...              the bridge guarded vault, and the relayer's messaging address
//   BRIDGE_GUARDIANS=thc1z...,thc1z...,thc1z...               cosigner: the exact guardians agreed for the vault
//   BASE_RPC=https://mainnet.base.org   BASE_TOKEN=0x...      Base side
//   BASE_RPC2=https://...               cosigner: a second, independent Base provider that must agree on every burn
//   RELAYER_KEY=0x...  (relayer)        ATTESTER_KEY=0x...  (cosigner)
//   LARGE_DEPOSIT=10000                 deposits that bring recent deposits to this many THC wait 500 confirmations
//   MERGE_BUFFER=0                      cosigner: THC donated untagged into the vault that fees may draw on
//   STATE=./<role>-state.json           each role keeps its own file; the cosigner's is its memory of what it paid
const fs = require("fs");
const { ethers } = require("ethers");

const CONF_THC = 120;
const CONF_THC_LARGE = 500; // the deepest reorganization the HempCoin chain allows
const CONF_BASE = 20; // only used where a provider has no "finalized" block
const MIN = 100_000_000n; // 1 THC
const REDEEM_FEE = 5_000_000n; // 0.05 THC paid by the user for the HempCoin network fee
const FEE_CAP = 50_000_000n; // 0.5 THC, the most one vault payment may cost; above REDEEM_FEE it draws on savings
const MERGE_AT = 6; // merge when the vault holds more free coins than this, so a release stays small
const REQUEST_STALE_MS = 6 * 3600_000; // a release nobody answered in 6 hours is cancelled and asked again
const UNKNOWN_DECLINE_MS = 2 * 3600_000; // a request whose burn no provider knows after 2 hours is declined
const MAX_TRIES = 5;
const REFUND = 0x80000000; // vout values with this bit are refunds of Base burns, never HempCoin outputs
const RETURN = 0xc0000000; // marker index for returning an unmintable deposit
const LOG_STEP = 2000; // Base blocks per log query
const TEST_CHAINS = [31337n, 84532n]; // overrides of the safety checks work only here (local, Base Sepolia)
const MARK_MINT = "54484342"; // "THCB" deposit tag
const MARK_REDEEM = "54484352"; // "THCR" release marker
const MERGE_MARK = MARK_REDEEM + "00".repeat(36);
const ABI = [
  "function requestMint(bytes32 thcTxid,uint32 vout,address to,uint256 amount)",
  "function approveMint(bytes32 thcTxid,uint32 vout,address to,uint256 amount)",
  "function depositId(bytes32 thcTxid,uint32 vout) pure returns (bytes32)",
  "function processed(bytes32) view returns (bool)",
  "function pendingMint(bytes32) view returns (bytes32)",
  "function availableToMint() view returns (uint256)",
  "function dailyMintLimit() view returns (uint256)",
  "function totalSupply() view returns (uint256)",
  "function paused() view returns (bool)",
  "event MintRequested(bytes32 indexed id,bytes32 thcTxid,uint32 vout,address to,uint256 amount)",
  "event Minted(bytes32 indexed id,address indexed to,uint256 amount)",
  "event Redeem(address indexed from,string thcAddress,uint256 amount)",
  "event Paused(address account)",
  "event Unpaused(address account)",
  "event KeysProposed(address indexed bridge,address indexed attester,uint256 executeAfter)",
  "event LimitProposed(uint256 limit,uint256 executeAfter)",
  "event KeysChanged(address indexed bridge,address indexed attester)",
  "event LimitChanged(uint256 limit)",
  "event ProposalCancelled()",
];

const env = (k, d) => {
  const v = process.env[k] ?? d;
  if (v === undefined) throw new Error(`set ${k}`);
  return v;
};
const role = process.argv[2];
const statePath = env("STATE", `./${role === "rebuild" ? "cosigner" : role}-state.json`);
const blank = () => ({ role, bad: {}, redeemed: {}, approved: {}, attested: {}, recent: {}, seen: {}, lastBlock: 0, mintBlock: 0, watchBlock: 0, feeSurplus: "0" });

// One process per state file, and a file belongs to one role, so nothing ever overwrites another role's memory.
let lockFd = null;
function lock() {
  const lp = statePath + ".lock";
  try { lockFd = fs.openSync(lp, "wx"); }
  catch (e) {
    const pid = Number(fs.readFileSync(lp, "utf8"));
    let alive = false;
    try { process.kill(pid, 0); alive = true; } catch (_) {}
    if (alive) throw new Error(`${statePath} is in use by process ${pid}`);
    fs.unlinkSync(lp); lockFd = fs.openSync(lp, "wx");
  }
  fs.writeSync(lockFd, String(process.pid));
}
function unlock() { if (lockFd !== null) { fs.closeSync(lockFd); try { fs.unlinkSync(statePath + ".lock"); } catch (_) {} lockFd = null; } }
const loadState = (mustExist) => {
  if (!fs.existsSync(statePath)) {
    if (mustExist && !process.env.INIT_STATE) throw new Error(`no state file at ${statePath}. If it was lost, run "rebuild" first. For a brand new bridge set INIT_STATE=1 once.`);
    return blank();
  }
  const s = { ...blank(), ...JSON.parse(fs.readFileSync(statePath)) };
  if (Array.isArray(s.recent)) s.recent = {};
  if (s.role !== role && !(role === "cosigner" && s.role === "rebuild")) throw new Error(`${statePath} belongs to the ${s.role} role, not ${role}`);
  s.role = role;
  return s;
};
const saveState = (s) => { fs.writeFileSync(statePath + ".tmp", JSON.stringify(s, null, 1)); fs.renameSync(statePath + ".tmp", statePath); };

// Amounts come back as JSON numbers with 8 decimals. Above about 90M THC a float can not hold every satoshi,
// so keep the exact text of every decimal number and convert it to satoshis by hand.
const exact = (k, v, c) => (typeof v === "number" && c && /[.eE]/.test(c.source) ? c.source : v);
async function rpc(url, method, params = []) {
  const u = new URL(url);
  const auth = Buffer.from(`${decodeURIComponent(u.username)}:${decodeURIComponent(u.password)}`).toString("base64");
  u.username = u.password = "";
  const r = await fetch(u, { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Basic " + auth },
    body: JSON.stringify({ jsonrpc: "1.0", id: "bridge", method, params }), signal: AbortSignal.timeout(900_000) });
  const j = JSON.parse(await r.text(), exact);
  if (j.error) { const e = new Error(`${method}: ${j.error.message}`); e.code = j.error.code; throw e; }
  return j.result;
}
const NOT_FOUND = -5; // the node's answer for "no such transaction or block": definite, unlike a timeout
function sats(v) {
  const m = /^(-?)(\d+)(?:\.(\d{1,8}))?$/.exec(String(v));
  if (!m) throw new Error(`not an amount: ${v}`);
  const s = BigInt(m[2]) * 100_000_000n + BigInt((m[3] || "").padEnd(8, "0"));
  return m[1] ? -s : s;
}
const thc = (s) => { const n = BigInt(s); return `${n / 100_000_000n}.${(n % 100_000_000n).toString().padStart(8, "0")}`; };
// bech32 addresses (thc1..., qcrt1...) may be typed in capitals; legacy T addresses are case sensitive.
const sameAddr = (a, b) => (/^(thc|tthc|qcrt)1/i.test(b) ? a.toLowerCase() === b.toLowerCase() : a === b);
const idOf = (txid, vout) => ethers.keccak256(ethers.AbiCoder.defaultAbiCoder().encode(["bytes32", "uint32"], [txid, vout]));
const wantOf = (to, amount) => ethers.keccak256(ethers.AbiCoder.defaultAbiCoder().encode(["address", "uint256"], [to, amount]));
// One canonical name for a Base burn, whatever spelling a note uses: lower case hash, plain index.
const burnKey = (hash, index) => `${String(hash).toLowerCase()}:${Number(index)}`;
const NOTE = /^redeem (0x[0-9a-f]{64}):(0|[1-9][0-9]{0,8})$/; // canonical notes only
const RETURN_NOTE = /^return ([0-9a-f]{64}):(0|[1-9][0-9]{0,5})$/;
const mark = (hash32, index) => MARK_REDEEM + String(hash32).replace(/^0x/, "").toLowerCase() + (Number(index) >>> 0).toString(16).padStart(8, "0");
const redeemMark = (txHash, index) => mark(txHash, index);
const returnMark = (txid, vout) => mark(txid, RETURN + Number(vout));
const sameHost = (a, b) => { const n = (u) => { const x = new URL(u); return `${x.hostname === "localhost" ? "127.0.0.1" : x.hostname}:${x.port}`; }; return n(a) === n(b); };

// Redeems pay only to post quantum vault addresses (witness versions 2 to 5), never to the bridge vault itself.
// Anything else is refunded on Base. An RPC failure is not an answer: it throws, and the caller tries again later.
async function payable(url, addr, vault) {
  if (sameAddr(addr, vault)) return false;
  const v = await rpc(url, "validateaddress", [addr]);
  return !!v.isvalid && v.witness_version >= 2 && v.witness_version <= 5;
}
async function finalHead(provider) {
  try { const b = await provider.getBlock("finalized"); if (b) return b.number; } catch (e) {}
  return (await provider.getBlockNumber()) - CONF_BASE;
}
async function logs(contract, filter, from, to) {
  const out = [];
  for (let a = from; a <= to; a += LOG_STEP) out.push(...(await contract.queryFilter(filter, a, Math.min(to, a + LOG_STEP - 1))));
  return out;
}
function baseTag(tx) {
  const tags = tx.vout.filter((o) => o.scriptPubKey.hex.startsWith("6a18" + MARK_MINT) && o.scriptPubKey.hex.length === 52);
  return tags.length === 1 ? ethers.getAddress("0x" + tags[0].scriptPubKey.hex.slice(12)) : null; // two tags: ambiguous, a person decides
}
const isRelease = (tx) => tx.vout.some((o) => o.scriptPubKey.hex.startsWith("6a28" + MARK_REDEEM));
const isCoinstake = (tx) => tx.vin.length > 0 && !tx.vin[0].coinbase && tx.vout.length > 1 && sats(tx.vout[0].value) === 0n && tx.vout[0].scriptPubKey.hex === "";
// A refund gives back the burn less the network fee; tiny burns come back whole so a refund can always be minted.
const refundOf = (burned) => (BigInt(burned) - REDEEM_FEE >= MIN ? BigInt(burned) - REDEEM_FEE : BigInt(burned));
const badTarget = (to, token) => !to || to === ethers.ZeroAddress || to.toLowerCase() === token.toLowerCase();

async function relayer() {
  const wallet = env("THC_RPC"), vault = env("BRIDGE_VAULT");
  const provider = new ethers.JsonRpcProvider(env("BASE_RPC"));
  const signer = new ethers.NonceManager(new ethers.Wallet(env("RELAYER_KEY"), provider)); // counts its own nonces, so fast sends never clash
  const token = new ethers.Contract(env("BASE_TOKEN"), ABI, signer);
  const st = loadState(false);
  const mine = await rpc(wallet, "listapprovals"); // collects co-signer approvals, broadcasts finished releases
  const paused = await token.paused();
  const limit = await token.dailyMintLimit();
  const ask = async (txid, vout, to, amount, what) => {
    const id = idOf(txid, vout);
    if ((await token.processed(id)) || (await token.pendingMint(id)) === wantOf(to, amount)) return;
    try {
      await (await token.requestMint(txid, vout, to, amount)).wait();
      console.log(`asked to mint ${thc(amount)} THC to ${to} (${what})`);
    } catch (e) { console.log(`mint request (${what}) refused: ${e.shortMessage || e.message}`); signer.reset(); }
  };

  // 1. Deposits on the HempCoin chain -> ask Base to mint. Walk the whole history, 1000 at a time.
  for (let skip = 0; !paused; skip += 1000) {
    const txs = await rpc(wallet, "listtransactions", ["*", 1000, skip, true]);
    for (const t of txs) {
      if (t.category !== "receive" || t.address !== vault) continue;
      const amount = sats(t.amount);
      if (t.confirmations < CONF_THC) continue; // the cosigner decides whether this one needs 500
      const txid = "0x" + t.txid, id = idOf(txid, t.vout);
      if (st.bad[id] || (await token.processed(id))) continue;
      const g = await rpc(wallet, "gettransaction", [t.txid, true, true]);
      if (isRelease(g.decoded) || g.fee !== undefined) continue; // paid from the vault itself: a release, a merge, never a deposit
      const to = baseTag(g.decoded);
      const why = isCoinstake(g.decoded) ? "a stake reward is never a deposit" : badTarget(to, env("BASE_TOKEN")) ? "no single usable Base address tag"
        : amount < MIN ? "under 1 THC" : amount > limit ? "over the daily mint limit: raise the limit or return it" : null;
      if (why) {
        st.bad[id] = { txid: t.txid, vout: t.vout, amount: t.amount, why };
        console.log(`deposit ${t.txid}:${t.vout} held for a person: ${why}. Send it back with: bridge.js return ${t.txid}:${t.vout}`);
        continue;
      }
      await ask(txid, t.vout, to, amount, `deposit ${t.txid}:${t.vout}`);
    }
    if (txs.length < 1000) break;
  }

  // 2. Redeem events on finalized Base blocks -> release from the vault, or refund an unpayable address.
  const to = await finalHead(provider);
  const from = Math.max(st.lastBlock + 1, Number(env("BASE_FROM_BLOCK", "0")));
  if (to >= from) {
    for (const l of await logs(token, token.filters.Redeem(), from, to))
      st.redeemed[burnKey(l.transactionHash, l.index)] ??= { todo: true, to: l.args.thcAddress, from: l.args.from, amount: l.args.amount.toString(), tx: l.transactionHash.toLowerCase(), index: l.index };
    st.lastBlock = to;
    saveState(st);
  }
  for (const [key, r] of Object.entries(st.redeemed)) {
    if (r.done) continue;
    if (r.refund) { if (!paused) await ask(r.tx, REFUND + r.index, r.from, refundOf(r.amount), `refund of ${key}`); continue; }
    if (r.request && !r.todo) {
      // Follow up on our own request: ask again if it was declined, expired, failed or sits unanswered too long.
      const q = Object.fromEntries((await rpc(wallet, "listapprovals")).filter((a) => a.dir === "out").map((a) => [a.id, a]))[r.request];
      const stale = q && q.status === "waiting" && Date.now() - q.created * 1000 > REQUEST_STALE_MS;
      if (q && (q.status === "sent" || q.txid)) { r.done = true; continue; }
      if (q && q.status === "approved") continue; // signed, being broadcast
      if (q && q.status === "waiting" && !stale) continue;
      if (stale) {
        // Read the answer again right before cancelling: if the cosigner signed meanwhile, keep that payment.
        const again = (await rpc(wallet, "listapprovals")).find((a) => a.id === r.request);
        if (!again || again.status !== "waiting") continue;
        try { await rpc(wallet, "cancelguardedrequest", [r.request]); } catch (e) { continue; }
      }
      if ((r.tries || 0) >= MAX_TRIES) { if (!r.stuck) console.log(`redeem ${key} needs a person after ${MAX_TRIES} tries`); r.stuck = true; continue; }
      r.todo = true;
    }
    if (!r.todo) continue;
    let ok;
    try { ok = await payable(wallet, r.to, vault); } catch (e) { console.log(`redeem ${key}: address check failed, will retry: ${e.message}`); continue; }
    if (!ok) { r.todo = false; r.refund = true; console.log(`redeem ${key} names ${r.to}, not a vault address: refunding on Base`); continue; }
    const amount = BigInt(r.amount) - REDEEM_FEE;
    try {
      const q = await rpc(wallet, "guardedsend", [vault, r.to, thc(amount), `redeem ${key}`, redeemMark(r.tx, r.index)]);
      Object.assign(r, { todo: false, request: q.id, paid: thc(amount), tries: (r.tries || 0) + 1 });
      console.log(`release of ${thc(amount)} THC to ${r.to} requested (${q.id})`);
    } catch (e) { console.log(`redeem ${key} will retry${/holds/.test(e.message) ? " after the vault merges its coins" : ""}: ${e.message}`); }
  }

  // 3. Merge small coins so big redeems never need more inputs than a release allows.
  const own = (await rpc(wallet, "listguardedvaults")).owned.find((v) => v.address === vault);
  const mergeWaiting = mine.some((a) => a.dir === "out" && a.note === "merge" && a.status === "waiting");
  if (own && own.coins > MERGE_AT && !mergeWaiting) {
    try {
      const q = await rpc(wallet, "guardedsend", [vault, vault, 0, "merge", MERGE_MARK]);
      console.log(`merge of small vault coins requested (${q.id}, fee ${q.fee})`);
    } catch (e) { console.log(`merge not possible yet: ${e.message}`); }
  }
  saveState(st);
}

// A person decides to send an unmintable deposit back to whoever paid it; the cosigner checks it independently.
async function returnDeposit() {
  const wallet = env("THC_RPC"), node = env("THC_NODE"), vault = env("BRIDGE_VAULT");
  const m = /^([0-9a-f]{64}):(\d+)$/.exec(process.argv[3] || "");
  if (!m) throw new Error("usage: bridge.js return <txid>:<vout>");
  const tx = await rpc(node, "getrawtransaction", [m[1], true]);
  const o = tx.vout.find((x) => x.n === Number(m[2]));
  if (!o || o.scriptPubKey.address !== vault) throw new Error("that output is not in the bridge vault");
  const prev = await rpc(node, "getrawtransaction", [tx.vin[0].txid, true]);
  const back = prev.vout[tx.vin[0].vout].scriptPubKey.address;
  const amount = sats(o.value) - REDEEM_FEE;
  const q = await rpc(wallet, "guardedsend", [vault, back, thc(amount), `return ${m[1]}:${Number(m[2])}`, returnMark(m[1], m[2])]);
  console.log(`return of ${thc(amount)} THC to ${back} requested (${q.id}); the cosigner checks it on its next run`);
}

function cosignerSources(chainId) {
  const node = env("THC_NODE"), node2 = process.env.THC_NODE2;
  const b1 = env("BASE_RPC"), b2 = process.env.BASE_RPC2;
  const testing = process.env.ALLOW_SINGLE_SOURCE && TEST_CHAINS.includes(chainId);
  if (!testing) {
    if (!node2 || !b2) throw new Error("set THC_NODE2 and BASE_RPC2: the cosigner never trusts a single source");
    if (sameHost(node2, node) || sameHost(b2, b1)) throw new Error("THC_NODE2 and BASE_RPC2 must be different machines from THC_NODE and BASE_RPC");
  }
  return { node, node2: node2 || node, b1, b2: b2 || b1 };
}

async function cosigner() {
  const wallet = env("THC_RPC"), vault = env("BRIDGE_VAULT"), owner = env("BRIDGE_OWNER");
  const provider = new ethers.JsonRpcProvider(env("BASE_RPC"));
  const chainId = (await provider.getNetwork()).chainId;
  const testing = TEST_CHAINS.includes(chainId);
  const { node, node2, b2 } = cosignerSources(chainId);
  const provider2 = new ethers.JsonRpcProvider(b2);
  if ((await provider2.getNetwork()).chainId !== chainId) throw new Error("the two Base providers are on different chains");
  const att = process.env.ATTESTER_KEY ? new ethers.NonceManager(new ethers.Wallet(process.env.ATTESTER_KEY, provider)) : null;
  const token = new ethers.Contract(env("BASE_TOKEN"), ABI, att || provider);
  const iface = token.interface;
  const st = loadState(true);
  const head = await provider.getBlockNumber();
  const final = Math.min(await finalHead(provider), await finalHead(provider2));
  const tip = (await rpc(node, "getblockchaininfo")).blocks;

  // The vault's own rules, rebuilt from its script by the wallet: its owner is the relayer, we are its only approver,
  // and its guardians are exactly the agreed people, none of them the relayer or us. Otherwise one key could empty it.
  const me = (await rpc(wallet, "getmessaginginfo")).address;
  const g = (await rpc(wallet, "listguardedvaults")).guarding.find((v) => v.address === vault);
  if (!g) throw new Error("this wallet does not guard the bridge vault");
  if (g.owner !== owner) throw new Error(`the bridge vault's owner is ${g.owner}, not BRIDGE_OWNER`);
  if (g.approvers.length !== 1 || g.approvers[0] !== me) throw new Error(`the bridge vault's approvers are ${g.approvers.join(", ")}; it must be this cosigner alone`);
  const agreed = env("BRIDGE_GUARDIANS").split(",").map((x) => x.trim()).filter(Boolean);
  const same = new Set(agreed).size === agreed.length && agreed.length === g.guardians.length && [...g.guardians].sort().join() === [...agreed].sort().join();
  if (!same) throw new Error("the bridge vault's guardians are not exactly BRIDGE_GUARDIANS");
  if (g.guardians.includes(owner) || g.guardians.includes(me)) throw new Error("the relayer or the cosigner can not be a guardian of the bridge vault");
  if (!(process.env.ALLOW_WEAK_VAULT && testing) && (g.required < 2 || g.guardians.length < 3 || g.delay_blocks < 14 * 2700))
    throw new Error("the bridge vault's recovery path is too weak: use 3 or more guardians, 2 or more required, a wait of 14 days or more");

  // A Base burn, checked on two providers and final on both. Missing data means wait, never a verdict.
  async function burn(txHash, index) {
    let rc, rc2;
    try { [rc, rc2] = [await provider.getTransactionReceipt(txHash), await provider2.getTransactionReceipt(txHash)]; } catch (e) { return { why: "wait" }; }
    if (!rc || !rc2) return { why: "wait", unknown: true };
    if (rc.status !== 1 || rc2.status !== 1) return { why: "that Base transaction failed" };
    if (rc.blockNumber > final) return { why: "wait" };
    const log = rc.logs.find((x) => x.index === index && x.address.toLowerCase() === env("BASE_TOKEN").toLowerCase());
    const log2 = rc2.logs.find((x) => x.index === index);
    if (!log || !log2 || rc2.blockHash !== rc.blockHash || log2.data !== log.data || log2.topics.join() !== log.topics.join()) return { why: "the two Base providers disagree or there is no event" };
    const ev = iface.parseLog(log);
    if (!ev || ev.name !== "Redeem") return { why: "no Redeem event there" };
    return { ev };
  }
  // A HempCoin transaction, identical on both nodes, with its inputs looked up. Node trouble means wait.
  async function thcTx(txid) {
    let tx;
    try { tx = await rpc(node, "getrawtransaction", [txid, true]); }
    catch (e) { return { why: e.code === NOT_FOUND ? "no such HempCoin transaction" : "wait" }; }
    if (!tx.blockhash) return { why: "wait" };
    try {
      const tx2 = await rpc(node2, "getrawtransaction", [txid, true, tx.blockhash]);
      if (tx2.hex !== tx.hex) return { why: "the two HempCoin nodes disagree about this transaction" };
    } catch (e) { return { why: "wait" }; } // the second node may be a little behind
    if (isCoinstake(tx)) return { why: "a stake reward is never a deposit" };
    for (const i of tx.vin) {
      if (i.coinbase) return { why: "a coinbase is never a deposit" };
      let prev;
      try { prev = await rpc(node, "getrawtransaction", [i.txid, true]); } catch (e) { return { why: "wait" }; }
      if (prev.vout[i.vout].scriptPubKey.address === vault) return { why: "paid from the vault itself, not a deposit" };
    }
    return { tx };
  }
  async function deepEnough(tx, conf) {
    if ((tx.confirmations || 0) < conf) return "wait";
    try {
      const h = await rpc(node2, "getblockheader", [tx.blockhash]);
      if ((h.confirmations || 0) < conf) return "wait";
    } catch (e) { return "wait"; }
    return null;
  }
  // Large means: this deposit plus every other deposit approved or waiting in the last 500 blocks reaches
  // LARGE_DEPOSIT. Splitting a big deposit into small ones, in one block or many, therefore buys nothing.
  const large = BigInt(env("LARGE_DEPOSIT", "10000")) * 100_000_000n;
  for (const [k, r] of Object.entries(st.recent)) if (r.height <= tip - CONF_THC_LARGE) delete st.recent[k];
  const confFor = (key, amount) => {
    let sum = BigInt(amount);
    for (const [k, r] of Object.entries(st.recent)) if (k !== key) sum += BigInt(r.amount);
    for (const [k, a] of Object.entries(st.attested)) if (k !== key && a.waiting && a.valid && Number(a.req.vout) < REFUND) sum += BigInt(a.req.amount);
    return sum >= large ? CONF_THC_LARGE : CONF_THC;
  };

  // 1. Mint requests on Base: record every new one first, then check each independently before approving.
  if (att && !(await token.paused())) {
    const from = Math.max(st.mintBlock + 1, Number(env("BASE_FROM_BLOCK", "0")));
    if (head >= from) {
      for (const a of await logs(token, token.filters.MintRequested(), from, head)) {
        const req = { id: a.args.id, thcTxid: String(a.args.thcTxid).toLowerCase(), vout: Number(a.args.vout), to: a.args.to, amount: a.args.amount.toString() };
        const key = `${req.thcTxid}:${req.vout}`;
        if (!st.attested[key]?.done && !st.attested[key]?.returned) st.attested[key] = { ...(st.attested[key] || {}), waiting: true, req };
      }
      st.mintBlock = head;
      saveState(st); // nothing seen is ever lost, even if this run stops part way
    }
    for (const [key, entry] of Object.entries(st.attested)) {
      if (!entry.waiting) continue;
      const req = entry.req;
      if (await token.processed(req.id)) { st.attested[key] = { done: true }; continue; } // the chain is the authority
      const want = wantOf(req.to, req.amount);
      if ((await token.pendingMint(req.id)) !== want) { entry.waiting = false; entry.replaced = true; continue; } // a newer request is checked on its own
      let why = null, height = 0;
      if (req.vout >= REFUND) {
        const index = req.vout - REFUND, rkey = burnKey(req.thcTxid, index);
        const b = await burn(req.thcTxid, index);
        if (b.why) why = b.unknown ? "wait" : b.why;
        else if (st.approved[rkey] && st.approved[rkey] !== "refund-pending") why = "that burn was already paid or refunded";
        else if (ethers.getAddress(b.ev.args.from) !== ethers.getAddress(req.to)) why = "a refund goes back to the burner only";
        else if (refundOf(b.ev.args.amount) !== BigInt(req.amount)) why = "wrong amount";
        else {
          try { if (await payable(node, b.ev.args.thcAddress, vault)) why = "that address can be paid, so no refund"; }
          catch (e) { why = "wait"; }
        }
        if (!why) { st.approved[rkey] = "refund-pending"; saveState(st); } // from here no release can be approved for this burn
      } else {
        const r = await thcTx(req.thcTxid.slice(2));
        why = r.why || null;
        if (r.tx) {
          const o = r.tx.vout.find((x) => x.n === req.vout);
          if (!o || o.scriptPubKey.address !== vault) why = "that output is not paid to the bridge vault";
          else if (sats(o.value) !== BigInt(req.amount)) why = "wrong amount";
          else if (BigInt(req.amount) < MIN) why = "under 1 THC";
          else if (isRelease(r.tx)) why = "that is change from a release";
          else if (baseTag(r.tx) !== ethers.getAddress(req.to)) why = "wrong Base address";
          else {
            entry.valid = true; // a real deposit waiting for its depth counts toward "large" for the others
            height = tip - (r.tx.confirmations || 0) + 1;
            why = await deepEnough(r.tx, confFor(key, req.amount)); // wrong requests are refused at once; right ones wait their depth
          }
        }
      }
      if (why === "wait") continue;
      if (why) { st.attested[key] = { refused: why, want }; console.log(`REFUSED mint ${key}: ${why}`); saveState(st); continue; }
      if (BigInt(req.amount) > (await token.availableToMint())) { console.log(`mint ${key} waits for the daily limit`); continue; }
      // The contract mints each deposit once, so a failed or repeated send is safe: keep it waiting until it lands.
      if (req.vout < REFUND) st.recent[key] = { height, amount: req.amount };
      try {
        await (await token.approveMint(req.thcTxid, req.vout, req.to, req.amount)).wait();
        st.attested[key] = { done: true };
        if (req.vout >= REFUND) st.approved[burnKey(req.thcTxid, req.vout - REFUND)] = "refund";
        console.log(`approved ${req.vout >= REFUND ? "refund" : "mint"} of ${thc(req.amount)} THC to ${req.to} for ${key}`);
      } catch (e) {
        console.log(`approval of ${key} not sent, will retry: ${e.shortMessage || e.message}`);
        att.reset();
      }
      saveState(st);
    }
  }

  // 2. Requests to move coins out of the vault: a release for a real burn, a return of an unmintable deposit,
  // or a merge back into the vault. The wallet lists only requests whose inputs it checked, so the fee is real.
  for (const a of await rpc(wallet, "listapprovals")) {
    if (a.dir !== "in" || a.kind !== "send" || a.vault !== vault) continue;
    // A recorded approval that may not have reached the owner is sent again, for that same request only.
    if (a.status === "approving") {
      if (Object.values(st.approved).includes(a.id) || st.merges?.[a.id]) {
        try { await rpc(wallet, "answerapproval", [a.id, true]); console.log(`approval of ${a.id} sent again`); } catch (e) { console.log(`approval of ${a.id} will be sent again later: ${e.message}`); }
      }
      continue;
    }
    if (a.status !== "pending") continue;
    if (a.from !== owner) { await rpc(wallet, "answerapproval", [a.id, false]); console.log(`DECLINED ${a.id}: not from the bridge owner`); continue; }
    const marks = a.outputs.filter((o) => o.address.startsWith("6a"));
    const outs = a.outputs.filter((o) => !o.back_to_vault && !o.address.startsWith("6a"));
    const fee = a.fee === undefined ? null : sats(a.fee);
    const savings = BigInt(st.feeSurplus) + sats(process.env.MERGE_BUFFER || "0");
    // The user pays REDEEM_FEE; a bigger network fee may come only from savings, and never above FEE_CAP.
    const feeOk = (paidBy) => fee !== null && fee <= FEE_CAP && fee - paidBy <= savings;
    let ok = false, why = "not a redeem, a return or a merge", key = null, surplus = 0n;
    const m = NOTE.exec(a.note || ""), ret = RETURN_NOTE.exec(a.note || "");
    if (marks.some((o) => sats(o.amount) !== 0n)) why = "coins sent to a data output";
    else if (a.note === "merge") {
      if (outs.length !== 0) why = "a merge may only pay back into the vault";
      else if (marks.length !== 1 || marks[0].address !== "6a28" + MERGE_MARK) why = "a merge carries exactly the merge marker and nothing else";
      else if (!feeOk(0n)) why = "not enough saved from redeem fees to pay for a merge yet, or the fee is too high";
      else { ok = true; surplus = -fee; }
    } else if (m) {
      key = burnKey(m[1], m[2]);
      const b = st.approved[key] ? { why: "already paid or refunded" } : await burn(m[1], Number(m[2]));
      if (b.why === "wait") {
        st.seen[a.id] ??= Date.now();
        why = b.unknown && Date.now() - st.seen[a.id] > UNKNOWN_DECLINE_MS ? "no Base provider knows that burn" : "wait";
      } else if (b.why) why = b.why;
      else {
        const want = b.ev.args.amount - REDEEM_FEE;
        if (marks.length !== 1 || marks[0].address !== "6a28" + redeemMark(m[1], m[2])) why = "missing or wrong on chain redeem marker";
        else if (outs.length !== 1) why = "pays more than one place";
        else if (!sameAddr(outs[0].address, b.ev.args.thcAddress)) why = "wrong THC address";
        else if (sats(outs[0].amount) !== want) why = "wrong amount";
        else if (!feeOk(REDEEM_FEE)) why = "network fee too high for the redeem fee and the savings";
        else {
          let pay;
          try { pay = await payable(node, outs[0].address, vault); } catch (e) { pay = null; }
          if (pay === null) why = "wait";
          else if (!pay) why = "not a vault address";
          else { ok = true; surplus = REDEEM_FEE - fee; }
        }
      }
    } else if (ret) {
      // Return an unmintable deposit to the address that paid it, and make sure it is never minted afterwards.
      const dkey = `0x${ret[1]}:${Number(ret[2])}`, id = idOf("0x" + ret[1], Number(ret[2]));
      const r = await thcTx(ret[1]);
      if (r.why) why = r.why;
      else {
        const o = r.tx.vout.find((x) => x.n === Number(ret[2]));
        let back = null;
        try { const prev = await rpc(node, "getrawtransaction", [r.tx.vin[0].txid, true]); back = prev.vout[r.tx.vin[0].vout].scriptPubKey.address; } catch (e) { why = "wait"; }
        if (why !== "wait") {
          if (!o || o.scriptPubKey.address !== vault) why = "that output is not in the bridge vault";
          else if (st.attested[dkey]?.done || (await token.processed(id))) why = "that deposit was already minted";
          else if ((await token.pendingMint(id)) !== ethers.ZeroHash) why = "a mint is pending for that deposit";
          else if (marks.length !== 1 || marks[0].address !== "6a28" + returnMark(ret[1], ret[2])) why = "missing or wrong return marker";
          else if (outs.length !== 1 || !sameAddr(outs[0].address, back)) why = "a return goes back to the address that paid the deposit only";
          else if (sats(outs[0].amount) !== sats(o.value) - REDEEM_FEE) why = "wrong amount";
          else if (!feeOk(REDEEM_FEE)) why = "network fee too high";
          else { ok = true; key = "return " + dkey; surplus = REDEEM_FEE - fee; st.attested[dkey] = { returned: true }; }
        }
      }
    }
    if (ok) {
      // Remember before signing and never forget, so no burn or deposit can be paid twice, whatever error follows.
      if (key) st.approved[key] = a.id;
      else { st.merges ??= {}; st.merges[a.id] = true; }
      st.feeSurplus = (BigInt(st.feeSurplus) + surplus).toString();
      saveState(st);
      try {
        await rpc(wallet, "answerapproval", [a.id, true]);
        console.log(`approved ${a.note === "merge" ? "merge" : ret ? "return" : "release"} ${a.id}`);
      } catch (e) {
        console.log(`approval of ${a.id} may not have reached the owner; it will be sent again: ${e.message}`);
      }
    } else if (!/^wait/.test(why)) {
      try { await rpc(wallet, "answerapproval", [a.id, false]); console.log(`DECLINED ${a.id}: ${why}`); }
      catch (e) { console.log(`decline of ${a.id} could not be sent, will retry: ${e.message}`); }
    }
  }
  saveState(st);
}

// After losing the state file: every release on the HempCoin chain carries its burn on chain (THCR marker), the
// cosigner wallet keeps its own record of every request it signed, and every refund and mint is on Base.
async function rebuild() {
  const node = env("THC_NODE"), wallet = env("THC_RPC"), vault = env("BRIDGE_VAULT");
  const provider = new ethers.JsonRpcProvider(env("BASE_RPC"));
  const token = new ethers.Contract(env("BASE_TOKEN"), ABI, provider);
  if (fs.existsSync(statePath)) throw new Error(`${statePath} exists; move it away first if you really mean to rebuild`);
  const st = blank();
  st.role = "rebuild";
  // a. Whatever this cosigner ever signed, confirmed or not.
  for (const a of await rpc(wallet, "listapprovals")) {
    if (a.dir !== "in" || a.vault !== vault || !["approving", "approved"].includes(a.status)) continue;
    const m = NOTE.exec(a.note || ""), ret = RETURN_NOTE.exec(a.note || "");
    if (m) st.approved[burnKey(m[1], m[2])] = a.id;
    else if (ret) { st.approved[`return 0x${ret[1]}:${Number(ret[2])}`] = a.id; st.attested[`0x${ret[1]}:${Number(ret[2])}`] = { returned: true }; }
    else if (a.note === "merge") { st.merges ??= {}; st.merges[a.id] = true; }
  }
  // b. Releases on chain, counted only when the transaction really spends the vault's coins.
  const start = Number(env("THC_FROM_HEIGHT")), tip = (await rpc(node, "getblockchaininfo")).blocks;
  for (let h = start; h <= tip; h++) {
    const b = await rpc(node, "getblock", [await rpc(node, "getblockhash", [h]), 2]);
    for (const tx of b.tx) {
      const marks = tx.vout.filter((o) => o.scriptPubKey.hex.startsWith("6a28" + MARK_REDEEM) && o.scriptPubKey.hex !== "6a28" + MERGE_MARK);
      if (!marks.length) continue;
      let fromVault = false;
      for (const i of tx.vin) {
        if (i.coinbase) break;
        const prev = await rpc(node, "getrawtransaction", [i.txid, true]);
        if (prev.vout[i.vout].scriptPubKey.address === vault) { fromVault = true; break; }
      }
      if (!fromVault) continue;
      const hex = marks[0].scriptPubKey.hex, idx = parseInt(hex.slice(76, 84), 16);
      if (idx >= RETURN) st.attested[`0x${hex.slice(12, 76)}:${idx - RETURN}`] = { returned: true };
      else st.approved[burnKey("0x" + hex.slice(12, 76), idx)] ??= "onchain " + tx.txid;
    }
  }
  // c. Refunds and mints on Base.
  for (const l of await logs(token, token.filters.MintRequested(), Number(env("BASE_FROM_BLOCK", "0")), await provider.getBlockNumber())) {
    if (!(await token.processed(l.args.id))) continue;
    const v = Number(l.args.vout);
    if (v >= REFUND) st.approved[burnKey(l.args.thcTxid, v - REFUND)] = "refund";
    else st.attested[`${String(l.args.thcTxid).toLowerCase()}:${v}`] = { done: true };
  }
  st.mintBlock = Number(env("BASE_FROM_BLOCK", "0")) - 1;
  saveState(st);
  console.log(`rebuilt: ${Object.keys(st.approved).length} burns and returns already paid or refunded. Fee savings start from 0.`);
}

async function reserves() {
  const provider = new ethers.JsonRpcProvider(env("BASE_RPC"));
  const token = new ethers.Contract(env("BASE_TOKEN"), ABI, provider);
  const scan = await rpc(env("THC_NODE"), "scantxoutset", ["start", [`addr(${env("BRIDGE_VAULT")})`]]);
  const locked = sats(scan.total_amount);
  const supply = await token.totalSupply();
  const ok = locked >= supply;
  console.log(JSON.stringify({ locked: thc(locked), on_base: thc(supply), backed: ok }));
  if (!ok) process.exitCode = 2;
  return ok;
}

async function watch() {
  const provider = new ethers.JsonRpcProvider(env("BASE_RPC"));
  const token = new ethers.Contract(env("BASE_TOKEN"), ABI, provider);
  const st = loadState(false);
  const head = await provider.getBlockNumber();
  const from = Math.max(st.watchBlock + 1, Number(env("BASE_FROM_BLOCK", "0")));
  const alarms = [];
  if (head >= from) {
    for (const name of ["Paused", "Unpaused", "KeysProposed", "LimitProposed", "KeysChanged", "LimitChanged", "ProposalCancelled"])
      for (const l of await logs(token, token.filters[name](), from, head)) alarms.push(`${name} in Base block ${l.blockNumber}: ${l.args.map(String).join(" ")}`);
    st.watchBlock = head;
  }
  if (await token.paused()) alarms.push("the token is paused");
  if (process.env.THC_NODE && !(await reserves())) alarms.push("THC locked is below THC on Base");
  saveState(st);
  for (const a of alarms) console.log("ALARM " + a);
  if (alarms.length) process.exitCode = 3;
  else console.log("all quiet");
}

const roles = { relayer, return: returnDeposit, cosigner, rebuild, reserves, watch };
if (!roles[role]) {
  console.log("usage: bridge.js relayer|return <txid:vout>|cosigner|rebuild|reserves|watch [--loop seconds]");
  process.exit(1);
}
const loop = process.argv.indexOf("--loop") > 0 ? Number(process.argv[process.argv.indexOf("--loop") + 1]) : 0;
(async function run() {
  try { if (role !== "reserves") lock(); await roles[role](); } catch (e) { console.error(e.message); process.exitCode = 1; }
  finally { unlock(); }
  if (loop) setTimeout(run, loop * 1000);
})();
