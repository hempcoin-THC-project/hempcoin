const { ethers } = require("ethers");
const fs = require("fs");
const key = /Account #0:[\s\S]*?Private Key: (0x[0-9a-f]{64})/.exec(fs.readFileSync("/tmp/hh.log", "utf8"))[1];
(async () => {
  const p = new ethers.JsonRpcProvider("http://127.0.0.1:8545");
  const t = new ethers.Contract(process.env.BASE_TOKEN, ["function proposeKeys(address,address)", "function cancelProposals()"], new ethers.Wallet(key, p));
  await (await t.proposeKeys("0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc", "0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC")).wait();
  console.log("guardian proposed new bridge keys");
})();
