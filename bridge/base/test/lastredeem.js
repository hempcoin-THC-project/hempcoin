const { ethers } = require("ethers");
(async () => {
  const p = new ethers.JsonRpcProvider(process.env.BASE_RPC);
  const t = new ethers.Contract(process.env.BASE_TOKEN, ["event Redeem(address indexed from,string thcAddress,uint256 amount)"], p);
  const l = (await t.queryFilter(t.filters.Redeem(), 0, "latest")).pop();
  console.log(`${l.transactionHash}:${l.index}`);
})();
