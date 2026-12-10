const { ethers } = require("ethers");
(async () => {
  const t = new ethers.Contract(process.env.BASE_TOKEN, ["function totalSupply() view returns (uint256)"], new ethers.JsonRpcProvider(process.env.BASE_RPC));
  console.log(ethers.formatUnits(await t.totalSupply(), 8), "THC");
})();
