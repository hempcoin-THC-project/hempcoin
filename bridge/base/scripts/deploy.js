// Deploy HempCoin (THC) on Base.
//   GUARDIAN = the 2 of 3 Safe, BRIDGE = relayer key address, ATTESTER = cosigner key address (a different person),
//   DAILY_LIMIT in THC (start small; raising it later waits 2 days).
//   npx hardhat run scripts/deploy.js --network base
const { ethers } = require("hardhat");
async function main() {
  const { GUARDIAN: guardian, BRIDGE: bridge, ATTESTER: attester } = process.env;
  const limit = ethers.parseUnits(process.env.DAILY_LIMIT || "100000", 8);
  const F = await ethers.getContractFactory("HempCoinBase");
  const prefix = process.env.ADDR_PREFIX || "thc1"; // "qcrt1" on a private test chain
  const t = await F.deploy(guardian, bridge, attester, limit, prefix);
  await t.waitForDeployment();
  console.log(JSON.stringify({ token: await t.getAddress(), guardian, bridge, attester, daily_limit: ethers.formatUnits(limit, 8) }));
}
main().catch((e) => { console.error(e); process.exit(1); });
