// A stolen relayer key asks the token to mint whatever it likes.
//   node rogue.js request <txid> <vout> <amountTHC>      a fake or inflated deposit
//   node rogue.js refund <redeemTxHash:logIndex>          a refund of a burn, sent to the thief
const { ethers } = require("ethers");
const fs = require("fs");
const key = /Account #1:[\s\S]*?Private Key: (0x[0-9a-f]{64})/.exec(fs.readFileSync("/tmp/hh.log", "utf8"))[1];
const THIEF = "0x90F79bf6EB2c4f870365E785982E1f101E93b906";
(async () => {
  const p = new ethers.JsonRpcProvider(process.env.BASE_RPC);
  const t = new ethers.Contract(process.env.BASE_TOKEN, ["function requestMint(bytes32,uint32,address,uint256)"], new ethers.Wallet(key, p));
  if (process.argv[2] === "refund") { // node rogue.js refund <hash:index> thief|burner
    const [h, i] = process.argv[3].split(":");
    const to = process.argv[4] === "burner" ? "0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC" : THIEF;
    await (await t.requestMint(h, 0x80000000 + Number(i), to, ethers.parseUnits("100", 8))).wait();
    console.log(`rogue refund request: 100 THC to the ${process.argv[4]} for an already paid redeem`);
    return;
  }
  const [, , , txid, vout, amt] = process.argv;
  await (await t.requestMint(txid, Number(vout), THIEF, ethers.parseUnits(amt, 8))).wait();
  console.log(`rogue mint request: ${amt} THC for ${txid.slice(0, 12)}...:${vout}`);
})();
