# Mainnet launch: how the bootstrap blocks are made fairly

Blocks 1 to 229 carry the snapshot of the old chain. Blocks 230 to 729 are bootstrap blocks: proof of work at the
easiest target, with no reward, so that claims of old coins can confirm before staking starts at block 730. A coin
can stake 500 blocks after it confirms, so the claims in the earliest bootstrap blocks are the first that can stake.

The independent review (finding L-5) pointed out that whoever makes the bootstrap blocks could choose whose claims go
in first, and could re-mine the last bootstrap block to pick the first stake modifier. HempCoin removes that
advantage with this procedure.

## Before launch
1. Publish the launch date and time at least 14 days ahead on hempcoin.org and in the release notes. The same time is
   written into the release as the start of block 230 (contrib/launch/check_launch_params.py refuses a release without it).
2. Publish the wallet build that will be used, with its SHA256 checksums.
3. Publish which machines will make the bootstrap blocks (the public seed nodes) and that they run the published build
   with no changes.
4. Open claiming 24 hours before block 230 so claims wait in every node's memory pool, not with one block maker.

## During the bootstrap
1. Bootstrap blocks are made by the public seed nodes at a fixed pace of one block every 32 seconds, never faster.
   The rules enforce this for everyone (see below), so a bootstrap chain made early or faster is refused by every node.
2. Every block includes every valid claim in the memory pool, in fee rate order, up to the block size. No claim is
   held back or reordered by hand.
3. The block maker's own claims, if any, wait for the same treatment as everyone else's.
4. Anyone can watch the memory pool and the blocks on the explorer and check that rule 2 was kept.

## After the bootstrap
1. Publish, for blocks 230 to 729, each block's claims, the claims that were in the memory pool when it was made,
   and the time it was made. Any claim seen but left out is explained.
2. The first stake modifier comes from block 729. The jackpot draw cannot use a seed from a proof of work block, or
   from the 10 blocks after one, so the bootstrap can not set up a jackpot (audit fix for L-1).

## Launch schedule (set in the release code)
| When (UTC) | US Central | What |
|---|---|---|
| By Tuesday January 6, 2027 | | Mainnet release published with this schedule (14 days notice); launch gate script passes |
| Tuesday January 19, 2027, 16:00 | 10:00 am | Snapshot blocks 1 to 229 made; claiming opens, claims wait in every memory pool |
| Wednesday January 20, 2027, 16:00 | 10:00 am | Block 230, the first bootstrap block (the earliest time the rules allow) |
| Wednesday January 20, 2027, about 20:26 | about 2:26 pm | Block 729 (one block every 32 seconds), canary in block 729 |
| Right after | | Block 730 onward: staking; zero reward rescue blocks every 5 minutes if nobody stakes yet |

## What the code already guarantees
* Fair bootstrap (audit B24-3): block 230 + n may not be timestamped before the published start plus n times 32 seconds,
  and no bootstrap block may be timestamped ahead of the clock. Nobody, the project included, can make the bootstrap
  before the published time or faster than the published pace. The private mainnet rehearsal had shown that without
  this rule all 500 bootstrap blocks could be made in 11 seconds.
* Bootstrap blocks pay no reward (the 300M cap proof covers them).
* Jackpots can not be seeded from the bootstrap or from rescue blocks.
* The snapshot itself is fixed in the code and can be checked with tools/verify-genesis.

## Server runbook (mainnet)
1. On each seed server, beside the testnet node: `sudo TAG=mainnet-build-25 bash contrib/launch/install_mainnet.sh seed`
   (own folder /home/thc/.hempcoin-main, service hempcoind-main, program hempcoind-main, ports 36777 and 36778,
   command `thcm`; the testnet node is not touched).
2. Copy the launch snapshot file (sha256 b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a) to seed1 and seed2.
3. Before Jan 19: seed1 `sudo contrib/launch/launch_mainnet.sh primary <file>`, seed2 the same with `backup`.
   Both wait for their times on their own: snapshot blocks Jan 19 16:00 UTC, block 230 Jan 20 16:00 UTC.
4. Stakers: claimed coins stake 500 blocks after their claim confirms, so claims in the first bootstrap blocks stake
   from block 730. Until enough coins are mature the rescue miner (on by default) keeps the chain moving every 5 minutes.
5. Mainnet explorer: `sudo TAG=... DOMAIN=<name> bash contrib/launch/install_mainnet.sh explorer` (port 8090, its
   own nginx site; explorer.hempcoin.org keeps serving the testnet until the owner moves it).
