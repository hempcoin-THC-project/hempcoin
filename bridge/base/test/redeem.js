const { ethers } = require("ethers");
const fs = require("fs");
const log = fs.readFileSync("/tmp/hh.log", "utf8");
const key = /Account #2:[\s\S]*?Private Key: (0x[0-9a-f]{64})/.exec(log)[1];
(async () => {
  const p = new ethers.JsonRpcProvider("http://127.0.0.1:8545");
  const w = new ethers.Wallet(key, p);
  const t = new ethers.Contract(process.env.BASE_TOKEN, ["function redeem(uint256,string)", "function balanceOf(address) view returns (uint256)"], w);
  const r = await (await t.redeem(ethers.parseUnits(process.argv[3] || "100", 8), process.argv[2])).wait();
  console.log("redeemed", process.argv[3] || "100", "THC on Base in", r.hash, "balance now", ethers.formatUnits(await t.balanceOf(w.address), 8));
  await p.send("hardhat_mine", ["0x20"]);
})();
