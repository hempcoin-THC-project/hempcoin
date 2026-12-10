const { ethers } = require("ethers");
(async () => {
  const t = new ethers.Contract(process.env.BASE_TOKEN, ["function balanceOf(address) view returns (uint256)"], new ethers.JsonRpcProvider(process.env.BASE_RPC));
  console.log(ethers.formatUnits(await t.balanceOf(process.argv[2]), 8), "THC");
})();
