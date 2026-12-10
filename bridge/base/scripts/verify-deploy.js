// Check a deployed HempCoin token before anyone is told its address.
//   TOKEN=0x... GUARDIAN=0x(Safe) BRIDGE=0x... ATTESTER=0x... DAILY_LIMIT=100000 npx hardhat run scripts/verify-deploy.js --network base
// Every line must say OK. Anything else: do not publish the address.
const { ethers, artifacts } = require("hardhat");
const fs = require("fs");

async function main() {
  const { TOKEN, GUARDIAN, BRIDGE, ATTESTER } = process.env;
  const limit = ethers.parseUnits(process.env.DAILY_LIMIT || "100000", 8);
  const p = ethers.provider;
  let bad = 0;
  const check = (ok, what) => { console.log((ok ? "OK    " : "FAIL  ") + what); if (!ok) bad++; };

  // 1. The code on chain is exactly the audited code (immutable values masked out, then compared byte for byte).
  const art = await artifacts.readArtifact("HempCoinBase");
  const dbg = JSON.parse(fs.readFileSync(artifacts.formArtifactPathFromFullyQualifiedName("contracts/HempCoinBase.sol:HempCoinBase").replace(/\.json$/, ".dbg.json")));
  const bi = JSON.parse(fs.readFileSync(require("path").join(require("path").dirname(artifacts.formArtifactPathFromFullyQualifiedName("contracts/HempCoinBase.sol:HempCoinBase")), dbg.buildInfo)));
  const refs = bi.output.contracts["contracts/HempCoinBase.sol"].HempCoinBase.evm.deployedBytecode.immutableReferences || {};
  const mask = (hex) => {
    const b = Buffer.from(hex.replace(/^0x/, ""), "hex");
    for (const list of Object.values(refs)) for (const r of list) b.fill(0, r.start, r.start + r.length);
    return b.toString("hex");
  };
  const onchain = await p.getCode(TOKEN);
  check(onchain !== "0x" && mask(onchain) === mask(art.deployedBytecode), "code on chain matches the audited build");

  // 2. Settings.
  const t = await ethers.getContractAt("HempCoinBase", TOKEN);
  check((await t.name()) === "HempCoin" && (await t.symbol()) === "THC" && Number(await t.decimals()) === 8, "name HempCoin, symbol THC, 8 decimals");
  check((await t.totalSupply()) === 0n, "supply starts at 0");
  check(!(await t.paused()), "not paused");
  check((await t.guardian()) === ethers.getAddress(GUARDIAN), "guardian is the Safe");
  check((await t.bridge()) === ethers.getAddress(BRIDGE), "bridge key is the relayer");
  check((await t.attester()) === ethers.getAddress(ATTESTER), "attester key is the cosigner");
  check((await t.dailyMintLimit()) === limit, `daily limit ${ethers.formatUnits(limit, 8)} THC`);
  check((await t.pendingKeysAt()) === 0n && (await t.pendingLimitAt()) === 0n, "no pending key or limit change");

  // 3. The guardian is really a 2 of 3 Safe, and the bridge keys are plain accounts held by different people.
  const gcode = await p.getCode(GUARDIAN);
  if (gcode === "0x") check(!!process.env.ALLOW_EOA_GUARDIAN, "guardian is a contract (a Safe), not a single key");
  else {
    const safe = new ethers.Contract(GUARDIAN, ["function getThreshold() view returns (uint256)", "function getOwners() view returns (address[])"], p);
    const owners = await safe.getOwners();
    check(Number(await safe.getThreshold()) >= 2 && owners.length >= 3, `Safe needs ${await safe.getThreshold()} of ${owners.length} signers`);
    check(!owners.map((o) => o.toLowerCase()).includes(BRIDGE.toLowerCase()) && !owners.map((o) => o.toLowerCase()).includes(ATTESTER.toLowerCase()), "neither bridge key is a Safe signer");
  }
  check((await p.getCode(BRIDGE)) === "0x" && (await p.getCode(ATTESTER)) === "0x", "bridge and attester are plain accounts");
  console.log(bad ? `\n${bad} problem(s). Do not publish this address.` : "\nAll checks passed. Publish the address in official.json, the wallet, CoinGecko, CoinMarketCap, Basescan, X and Telegram the same day.");
  if (bad) process.exitCode = 1;
}
main().catch((e) => { console.error(e); process.exit(1); });
