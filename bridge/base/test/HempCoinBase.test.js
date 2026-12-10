const { expect } = require("chai");
const { ethers } = require("hardhat");
const { time } = require("@nomicfoundation/hardhat-network-helpers");

const THC = (n) => ethers.parseUnits(String(n), 8);
const tx = (s) => ethers.id(s); // a made up HempCoin txid
const ADDR = "thc1zq9p8m6d3k5g2x7c4v0n8w2l6r3t5y7u9i0o2p4a6s8d0f2g4h6j8k";

describe("HempCoin (THC) on Base", function () {
  let token, guardian, bridge, attester, alice, mallory;

  async function mint(to, amount, txid, vout = 0, t = token) {
    await t.connect(bridge).requestMint(txid, vout, to, amount);
    return t.connect(attester).approveMint(txid, vout, to, amount);
  }

  beforeEach(async () => {
    [guardian, bridge, attester, alice, mallory] = await ethers.getSigners();
    const F = await ethers.getContractFactory("HempCoinBase");
    token = await F.deploy(guardian.address, bridge.address, attester.address, THC(1_000_000), "thc1");
  });

  it("has the right name, symbol and decimals", async () => {
    expect(await token.name()).to.equal("HempCoin");
    expect(await token.symbol()).to.equal("THC");
    expect(await token.decimals()).to.equal(8);
    expect(await token.totalSupply()).to.equal(0);
  });

  it("refuses shared or empty keys at deploy", async () => {
    const F = await ethers.getContractFactory("HempCoinBase");
    await expect(F.deploy(guardian.address, bridge.address, bridge.address, 1, "thc1")).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(F.deploy(guardian.address, guardian.address, attester.address, 1, "thc1")).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(F.deploy(guardian.address, bridge.address, ethers.ZeroAddress, 1, "thc1")).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(F.deploy(ethers.ZeroAddress, bridge.address, attester.address, 1, "thc1")).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(F.deploy(guardian.address, ethers.ZeroAddress, attester.address, 1, "thc1")).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(F.deploy(guardian.address, bridge.address, guardian.address, 1, "thc1")).to.be.revertedWithCustomError(token, "BadAddress");
  });

  it("minting needs both the bridge and the attester, once per deposit", async () => {
    await expect(token.connect(alice).requestMint(tx("a"), 0, alice.address, THC(5))).to.be.revertedWithCustomError(token, "NotBridge");
    await expect(token.connect(attester).requestMint(tx("a"), 0, alice.address, THC(5))).to.be.revertedWithCustomError(token, "NotBridge");
    await token.connect(bridge).requestMint(tx("a"), 0, alice.address, THC(5));
    expect(await token.totalSupply()).to.equal(0); // the bridge alone creates nothing
    await expect(token.connect(bridge).approveMint(tx("a"), 0, alice.address, THC(5))).to.be.revertedWithCustomError(token, "NotAttester");
    const id = await token.depositId(tx("a"), 0);
    await expect(token.connect(attester).approveMint(tx("a"), 0, alice.address, THC(5))).to.emit(token, "Minted").withArgs(id, alice.address, THC(5));
    expect(await token.balanceOf(alice.address)).to.equal(THC(5));
    expect(await token.pendingMint(id)).to.equal(ethers.ZeroHash); // the request is cleared once used
    await expect(token.connect(bridge).requestMint(tx("a"), 0, alice.address, THC(5))).to.be.revertedWithCustomError(token, "AlreadyProcessed");
    await expect(token.connect(attester).approveMint(tx("a"), 0, alice.address, THC(5))).to.be.revertedWithCustomError(token, "AlreadyProcessed");
    await mint(alice.address, THC(5), tx("a"), 1); // another output of the same transaction is its own deposit
  });

  it("the attester alone can not mint, or change what was asked", async () => {
    await expect(token.connect(attester).approveMint(tx("b"), 0, mallory.address, THC(5))).to.be.revertedWithCustomError(token, "NoSuchRequest");
    await token.connect(bridge).requestMint(tx("b"), 0, alice.address, THC(5));
    await expect(token.connect(attester).approveMint(tx("b"), 0, mallory.address, THC(5))).to.be.revertedWithCustomError(token, "NoSuchRequest");
    await expect(token.connect(attester).approveMint(tx("b"), 0, alice.address, THC(6))).to.be.revertedWithCustomError(token, "NoSuchRequest");
    await expect(token.connect(attester).approveMint(tx("b"), 1, alice.address, THC(5))).to.be.revertedWithCustomError(token, "NoSuchRequest");
  });

  it("refuses dust and bad destinations", async () => {
    await expect(token.connect(bridge).requestMint(tx("d"), 0, alice.address, THC(0.5))).to.be.revertedWithCustomError(token, "TooSmall");
    await expect(token.connect(bridge).requestMint(tx("d"), 0, ethers.ZeroAddress, THC(5))).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(token.connect(bridge).requestMint(tx("d"), 0, await token.getAddress(), THC(5))).to.be.revertedWithCustomError(token, "BadAddress");
  });

  it("the daily limit refills smoothly, so a day boundary can not double it", async () => {
    await mint(alice.address, THC(900_000), tx("1"));
    await token.connect(bridge).requestMint(tx("2"), 0, alice.address, THC(200_000));
    await expect(token.connect(attester).approveMint(tx("2"), 0, alice.address, THC(200_000))).to.be.revertedWithCustomError(token, "OverDailyLimit");
    await time.increase(86400 / 10); // a tenth of a day refills a tenth of the limit
    await token.connect(attester).approveMint(tx("2"), 0, alice.address, THC(200_000));
    expect(await token.availableToMint()).to.be.lessThan(THC(1000));
    await time.increase(86400 * 5);
    expect(await token.availableToMint()).to.equal(THC(1_000_000)); // never above the limit
  });

  it("can never pass the 300M cap", async () => {
    const F = await ethers.getContractFactory("HempCoinBase");
    const big = await F.deploy(guardian.address, bridge.address, attester.address, THC(400_000_000), "thc1");
    await mint(alice.address, THC(300_000_000), tx("all"), 0, big);
    await big.connect(bridge).requestMint(tx("more"), 0, alice.address, THC(1));
    await expect(big.connect(attester).approveMint(tx("more"), 0, alice.address, THC(1))).to.be.revertedWithCustomError(big, "OverCap");
  });

  it("the cap holds to the last satoshi", async () => {
    const F = await ethers.getContractFactory("HempCoinBase");
    const big = await F.deploy(guardian.address, bridge.address, attester.address, THC(400_000_000), "thc1");
    await mint(alice.address, THC(300_000_000), tx("all"), 0, big);
    await big.connect(alice).redeem(THC(1) + 1n, ADDR); // supply now 1 THC and 1 satoshi under the cap
    await big.connect(bridge).requestMint(tx("over"), 0, alice.address, THC(1) + 2n); // would land 1 satoshi over
    await expect(big.connect(attester).approveMint(tx("over"), 0, alice.address, THC(1) + 2n)).to.be.revertedWithCustomError(big, "OverCap");
    await mint(alice.address, THC(1) + 1n, tx("exact"), 0, big); // exactly to the cap is fine
    expect(await big.totalSupply()).to.equal(await big.MAX_SUPPLY());
  });

  it("only the guardian can use guardian powers", async () => {
    for (const who of [alice, bridge, attester]) {
      for (const call of [
        () => token.connect(who).pause(), () => token.connect(who).unpause(),
        () => token.connect(who).setDailyMintLimit(1), () => token.connect(who).executeLimit(),
        () => token.connect(who).proposeKeys(mallory.address, attester.address), () => token.connect(who).executeKeys(),
        () => token.connect(who).cancelProposals(),
      ]) await expect(call()).to.be.revertedWithCustomError(token, "NotGuardian");
    }
    await token.connect(guardian).proposeKeys(mallory.address, attester.address);
    await time.increase(3 * 86400);
    await expect(token.connect(alice).executeKeys()).to.be.revertedWithCustomError(token, "NotGuardian");
    await expect(token.connect(mallory).executeKeys()).to.be.revertedWithCustomError(token, "NotGuardian");
    expect(await token.bridge()).to.equal(bridge.address);
  });

  it("anyone can redeem to a HempCoin address", async () => {
    await mint(alice.address, THC(10), tx("x"));
    await expect(token.connect(alice).redeem(THC(4), ADDR)).to.emit(token, "Redeem").withArgs(alice.address, ADDR, THC(4));
    expect(await token.totalSupply()).to.equal(THC(6));
    await expect(token.connect(alice).redeem(THC(0.5), ADDR)).to.be.revertedWithCustomError(token, "TooSmall");
    await expect(token.connect(alice).redeem(THC(1), "short")).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(token.connect(alice).redeem(THC(1), "t".repeat(101))).to.be.revertedWithCustomError(token, "BadAddress");
    await token.connect(alice).redeem(THC(1), "thc1" + "t".repeat(96)); // the longest allowed
    await expect(token.connect(mallory).redeem(THC(1), ADDR)).to.be.revertedWithCustomError(token, "ERC20InsufficientBalance");
  });

  it("guardian pauses the bridge but can not mint or move coins", async () => {
    await mint(alice.address, THC(10), tx("p"));
    await expect(token.connect(alice).pause()).to.be.revertedWithCustomError(token, "NotGuardian");
    await token.connect(bridge).requestMint(tx("q"), 0, alice.address, THC(1));
    await token.connect(guardian).pause();
    await expect(token.connect(bridge).requestMint(tx("r"), 0, alice.address, THC(1))).to.be.revertedWithCustomError(token, "EnforcedPause");
    await expect(token.connect(attester).approveMint(tx("q"), 0, alice.address, THC(1))).to.be.revertedWithCustomError(token, "EnforcedPause");
    await expect(token.connect(alice).redeem(THC(1), ADDR)).to.be.revertedWithCustomError(token, "EnforcedPause");
    await token.connect(alice).transfer(mallory.address, THC(1)); // pause never freezes anyone's coins
    await token.connect(guardian).unpause();
    await expect(token.connect(guardian).requestMint(tx("s"), 0, guardian.address, THC(1))).to.be.revertedWithCustomError(token, "NotBridge");
    await expect(token.connect(guardian).approveMint(tx("q"), 0, alice.address, THC(1))).to.be.revertedWithCustomError(token, "NotAttester");
    expect(await token.balanceOf(alice.address)).to.equal(THC(9));
  });

  it("changing keys waits two days and can be cancelled", async () => {
    await expect(token.connect(guardian).proposeKeys(mallory.address, mallory.address)).to.be.revertedWithCustomError(token, "BadAddress");
    await token.connect(guardian).proposeKeys(mallory.address, attester.address);
    await expect(token.connect(guardian).executeKeys()).to.be.revertedWithCustomError(token, "NotReady");
    await token.connect(guardian).cancelProposals();
    await time.increase(3 * 86400);
    await expect(token.connect(guardian).executeKeys()).to.be.revertedWithCustomError(token, "NotReady");
    await token.connect(guardian).proposeKeys(mallory.address, attester.address);
    await time.increase(2 * 86400);
    await token.connect(guardian).executeKeys();
    expect(await token.bridge()).to.equal(mallory.address);
    expect(await token.attester()).to.equal(attester.address);
    await expect(token.connect(bridge).requestMint(tx("old"), 0, alice.address, THC(1))).to.be.revertedWithCustomError(token, "NotBridge");
  });

  it("lowering the limit is instant and cancels a pending raise", async () => {
    await token.connect(guardian).setDailyMintLimit(THC(10));
    expect(await token.dailyMintLimit()).to.equal(THC(10));
    expect(await token.availableToMint()).to.equal(THC(10));
    await token.connect(guardian).setDailyMintLimit(THC(50));
    expect(await token.dailyMintLimit()).to.equal(THC(10));
    await token.connect(guardian).setDailyMintLimit(THC(5)); // emergency cut also kills the raise
    await time.increase(3 * 86400);
    await expect(token.connect(guardian).executeLimit()).to.be.revertedWithCustomError(token, "NotReady");
    await token.connect(guardian).setDailyMintLimit(THC(50));
    await expect(token.connect(guardian).executeLimit()).to.be.revertedWithCustomError(token, "NotReady");
    await time.increase(2 * 86400);
    await token.connect(guardian).executeLimit();
    expect(await token.dailyMintLimit()).to.equal(THC(50));
    expect(await token.availableToMint()).to.equal(THC(5)); // a raise does not hand out a fresh burst at once
  });

  it("lowering the limit below what is left clamps, above it keeps what is left", async () => {
    await mint(alice.address, THC(990_000), tx("big"));
    const left = await token.availableToMint();
    await token.connect(guardian).setDailyMintLimit(THC(500_000)); // more than is left: nothing changes for now
    expect(await token.availableToMint()).to.be.lessThan(left + THC(100));
    await token.connect(guardian).setDailyMintLimit(THC(1)); // less than is left: clamped
    expect(await token.availableToMint()).to.equal(THC(1));
  });

  it("refuses tokens sent to the contract itself", async () => {
    await mint(alice.address, THC(3), tx("z"));
    await expect(token.connect(alice).transfer(await token.getAddress(), THC(1))).to.be.revertedWithCustomError(token, "NoTokensToContract");
  });

  it("permit works and can not be replayed", async () => {
    await mint(alice.address, THC(3), tx("t"));
    const net = await ethers.provider.getNetwork();
    const deadline = (await time.latest()) + 3600;
    const domain = { name: "HempCoin", version: "1", chainId: net.chainId, verifyingContract: await token.getAddress() };
    const types = { Permit: [{ name: "owner", type: "address" }, { name: "spender", type: "address" }, { name: "value", type: "uint256" }, { name: "nonce", type: "uint256" }, { name: "deadline", type: "uint256" }] };
    const sig = ethers.Signature.from(await alice.signTypedData(domain, types, { owner: alice.address, spender: mallory.address, value: THC(1), nonce: 0, deadline }));
    await token.permit(alice.address, mallory.address, THC(1), deadline, sig.v, sig.r, sig.s);
    await expect(token.permit(alice.address, mallory.address, THC(1), deadline, sig.v, sig.r, sig.s)).to.be.reverted;
    await token.connect(mallory).transferFrom(alice.address, mallory.address, THC(1));
    expect(await token.balanceOf(mallory.address)).to.equal(THC(1));
  });

  it("redeems only to the configured vault address prefix, at sizes a refund can cover", async () => {
    await mint(alice.address, THC(10), tx("pre"));
    await expect(token.connect(alice).redeem(THC(1), "T" + "x".repeat(33))).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(token.connect(alice).redeem(THC(1), "thc2" + ADDR.slice(4))).to.be.revertedWithCustomError(token, "BadAddress");
    await expect(token.connect(alice).redeem(THC(1), "thc1" + "q".repeat(21))).to.be.revertedWithCustomError(token, "BadAddress"); // 25 long
    await token.connect(alice).redeem(THC(1), "thc1" + "q".repeat(22)); // 26 long, the shortest allowed
    await token.connect(alice).redeem(THC(1), "thc1" + "q".repeat(96)); // 100 long, the longest allowed
    await expect(token.connect(alice).redeem(THC(1), "thc1" + "q".repeat(97))).to.be.revertedWithCustomError(token, "BadAddress");
    const F = await ethers.getContractFactory("HempCoinBase");
    const small = await F.deploy(guardian.address, bridge.address, attester.address, THC(5), "thc1");
    await mint(alice.address, THC(5), tx("s1"), 0, small);
    await time.increase(86400);
    await mint(alice.address, THC(5), tx("s2"), 0, small);
    await small.connect(alice).redeem(THC(5), ADDR); // exactly the limit is fine
    await expect(small.connect(alice).redeem(THC(5) + 1n, ADDR)).to.be.revertedWithCustomError(small, "OverDailyLimit");
    await expect(F.deploy(guardian.address, bridge.address, attester.address, 1, "t")).to.be.revertedWithCustomError(token, "BadAddress");
    await F.deploy(guardian.address, bridge.address, attester.address, 1, "t1"); // 2 characters, the shortest prefix
    await F.deploy(guardian.address, bridge.address, attester.address, 1, "abcdefg1"); // 8 characters, the longest
    await expect(F.deploy(guardian.address, bridge.address, attester.address, 1, "abcdefgh1")).to.be.revertedWithCustomError(token, "BadAddress");
  });

  it("edges: minting exactly what is available works, one more does not", async () => {
    const F = await ethers.getContractFactory("HempCoinBase");
    const t = await F.deploy(guardian.address, bridge.address, attester.address, THC(10), "thc1");
    await t.connect(bridge).requestMint(tx("e1"), 0, alice.address, THC(10) + 1n);
    await expect(t.connect(attester).approveMint(tx("e1"), 0, alice.address, THC(10) + 1n)).to.be.revertedWithCustomError(t, "OverDailyLimit");
    await mint(alice.address, THC(10), tx("e2"), 0, t);
    expect(await t.availableToMint()).to.equal(0);
  });

  it("edges: a change executes exactly when its wait ends, not one second before", async () => {
    await token.connect(guardian).proposeKeys(mallory.address, attester.address);
    const at = await token.pendingKeysAt();
    await time.setNextBlockTimestamp(at - 1n);
    await expect(token.connect(guardian).executeKeys()).to.be.revertedWithCustomError(token, "NotReady");
    await time.setNextBlockTimestamp(at);
    await token.connect(guardian).executeKeys();
    await token.connect(guardian).setDailyMintLimit(THC(2_000_000));
    const la = await token.pendingLimitAt();
    await time.setNextBlockTimestamp(la - 1n);
    await expect(token.connect(guardian).executeLimit()).to.be.revertedWithCustomError(token, "NotReady");
    await time.setNextBlockTimestamp(la);
    await token.connect(guardian).executeLimit();
    expect(await token.dailyMintLimit()).to.equal(THC(2_000_000));
  });

  it("edges: setting the same limit again is instant and cancels a pending raise", async () => {
    await token.connect(guardian).setDailyMintLimit(THC(3_000_000));
    await token.connect(guardian).setDailyMintLimit(THC(1_000_000)); // equal to the current limit
    expect(await token.pendingLimitAt()).to.equal(0);
    expect(await token.dailyMintLimit()).to.equal(THC(1_000_000));
  });

  it("rate: right after minting everything available, nothing more is available", async () => {
    const F = await ethers.getContractFactory("HempCoinBase");
    const t = await F.deploy(guardian.address, bridge.address, attester.address, THC(100), "thc1");
    await mint(alice.address, THC(100), tx("r1"), 0, t);
    await time.increase(86400 / 2);
    const half = await t.availableToMint();
    expect(half).to.be.closeTo(THC(50), THC(1));
    await mint(alice.address, half, tx("r2"), 0, t);
    expect(await t.availableToMint()).to.be.lessThan(THC(0.01)); // the refill clock restarts at every mint
  });

  it("rate: lowering the limit keeps what had refilled, never more", async () => {
    const F = await ethers.getContractFactory("HempCoinBase");
    const t = await F.deploy(guardian.address, bridge.address, attester.address, THC(100), "thc1");
    await mint(alice.address, THC(100), tx("l1"), 0, t);
    await time.increase(86400 / 2);
    await t.connect(guardian).setDailyMintLimit(THC(80));
    expect(await t.availableToMint()).to.be.closeTo(THC(50), THC(1)); // not recomputed at the new rate from the old time
  });

  it("a limit raise runs once; a later cut can not be undone by running it again, and a cancelled raise never runs", async () => {
    await token.connect(guardian).setDailyMintLimit(THC(2_000_000));
    await time.increase(2 * 86400);
    await token.connect(guardian).executeLimit();
    await expect(token.connect(guardian).executeLimit()).to.be.revertedWithCustomError(token, "NotReady"); // used up
    await token.connect(guardian).setDailyMintLimit(THC(10));
    await expect(token.connect(guardian).executeLimit()).to.be.revertedWithCustomError(token, "NotReady");
    expect(await token.dailyMintLimit()).to.equal(THC(10));
    await token.connect(guardian).setDailyMintLimit(THC(20));
    await token.connect(guardian).cancelProposals();
    await time.increase(3 * 86400);
    await expect(token.connect(guardian).executeLimit()).to.be.revertedWithCustomError(token, "NotReady");
  });

  const SEEDS = (process.env.FUZZ_SEEDS || '12345,777,9001').split(',').map(Number), STEPS = Number(process.env.FUZZ_STEPS || 500);
  for (const SEED of SEEDS) it(`fuzz seed ${SEED}: ${STEPS} random actions never break the rules`, async function () {
    this.timeout(0);
    const F = await ethers.getContractFactory("HempCoinBase");
    const t = await F.deploy(guardian.address, bridge.address, attester.address, THC(1000), "thc1");
    const actors = [guardian, bridge, attester, alice, mallory];
    let seed = SEED;
    const rnd = (n) => { seed = (seed + 0x6d2b79f5) | 0; let x = Math.imul(seed ^ (seed >>> 15), 1 | seed); x ^= x + Math.imul(x ^ (x >>> 7), 61 | x); return ((x ^ (x >>> 14)) >>> 0) % n; };
    const minted = new Set();
    let mintedTotal = 0n, burnedTotal = 0n, last = null;
    let expBridge = bridge, expAtt = attester, pend = null, pendAt = 0;
    for (let i = 0; i < STEPS; i++) {
      const k = rnd(12); let who = actors[rnd(5)]; if (k < 2 && rnd(3)) who = k === 0 ? expBridge : expAtt;
      const txid = tx("f" + rnd(40)), vout = rnd(2);
      let to = actors[3 + rnd(2)].address, amount = BigInt(rnd(300) + 1) * 10_000_000n;
      let txid2 = txid, vout2 = vout;
      if (k === 1 && last && rnd(4)) ({ txid: txid2, vout: vout2, to, amount } = last); // usually approve what was asked
      try {
        if (k === 0) { await t.connect(who).requestMint(txid, vout, to, amount); last = { txid, vout, to, amount }; }
        else if (k === 1) {
          const before = await t.totalSupply();
          await t.connect(who).approveMint(txid2, vout2, to, amount);
          const id = await t.depositId(txid2, vout2);
          expect(minted.has(id)).to.equal(false, "a deposit minted twice");
          expect(who.address).to.equal(expAtt.address);
          minted.add(id); mintedTotal += amount;
          expect(await t.totalSupply()).to.equal(before + amount);
        } else if (k === 2) { await t.connect(who).redeem(amount, ADDR); burnedTotal += amount; }
        else if (k === 3) await t.connect(who).transfer(actors[rnd(5)].address, amount);
        else if (k === 4) await (rnd(2) ? t.connect(who).pause() : t.connect(who).unpause());
        else if (k === 5) await t.connect(who).setDailyMintLimit(THC(rnd(2000)));
        else if (k === 6) await t.connect(who).executeLimit();
        else if (k === 7) { await t.connect(who).cancelProposals(); pend = null; }
        else if (k === 9) { const b = actors[rnd(5)], a = actors[rnd(5)]; await t.connect(who).proposeKeys(b.address, a.address); pend = [b, a]; }
        else if (k === 10) { await t.connect(who).executeKeys(); expect(pend).to.not.equal(null, "keys changed without a proposal"); [expBridge, expAtt] = pend; pend = null; }
        else await time.increase(rnd(k === 11 ? 200000 : 40000));
      } catch (e) {
        if (!/reverted|revert/.test(e.message)) throw e;
        if (k < 2 && process.env.DBG) console.log(k, who.address.slice(0,6), e.message.slice(0,140));
      }
      expect(await t.totalSupply()).to.equal(mintedTotal - burnedTotal);
      expect(await t.availableToMint()).to.be.lte(await t.dailyMintLimit());
      expect(await t.totalSupply()).to.be.lte(await t.MAX_SUPPLY());
      expect(await t.bridge()).to.equal(expBridge.address); // keys change only through propose, wait, execute
      expect(await t.attester()).to.equal(expAtt.address);
      expect(await t.bridge()).to.not.equal(await t.attester());
    }
    expect(minted.size).to.be.greaterThan(1); // the run really minted, not only failed
  });
});
