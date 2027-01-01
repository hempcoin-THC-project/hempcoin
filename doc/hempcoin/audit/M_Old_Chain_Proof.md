# Appendix M. Proof of the old chain at the snapshot

Part of the HempCoin (THC) chain audit. First published December 18, 2026, and rewritten the same evening, when the
snapshot was moved to a block Komodo itself notarized. This appendix sets out what anyone can check without trusting
the project: records written by Komodo's notaries into the KMD chain, which no one can change, and published copies of
the old chain's data.

> **Why this snapshot.** The launch balances come from the THC chain that Komodo's notaries recorded. Komodo's notaries regularly wrote the fingerprint of a recent THC block into the KMD chain, a public record that nobody, this project included, can change. That record is what lets anyone check the snapshot.
>
> In March 2025 the THC network split in two. Most of the mining moved to a branch that Komodo never recorded. The recorded chain kept going but slowed sharply: about 1,440 blocks a day before the split, about 200 a day after it, and under 100 a day in its last two months, until Komodo's final record on January 7, 2026. The project's old node had followed the unrecorded branch without anyone noticing, so its snapshot was replaced.
>
> The copy used is the public dexstats THC bootstrap, published by the team that ran THC's explorer and Komodo Wallet servers next to Komodo's notaries. Anyone can download the same file and rebuild every balance with the Verify Genesis kit. The snapshot block, 3,031,022, is the last block in that copy that Komodo recorded. The project's own old node and the bootstrap agree to the satoshi at the last block they share, and no balance was set by hand.

## M.1 What is claimed

The 229 opening blocks of the new chain pay out exactly the coins that existed on the old Komodo era THC chain at
block 3,031,022 (hash 01be54d10337c4516a081e999bf7be3b2e60ee61349b12951d9b325ce8b6de54, December 20, 2025), a block
that Komodo's notaries wrote into the KMD chain. Every address is carried over one to one. Nothing was added, dropped
or changed, except that the coins in the old pool wallets were spread across every carried over address in proportion
to its balance and the 7 rewards contract locks went back to the addresses that made them (Appendix A).

## M.2 Why the snapshot moved (finding P-8, closed)

The first snapshot, at block 3,296,715, came from the project's own old node. On December 18 the node's block files
were compared with Komodo's records. Every one of the 9,384 notary records up to THC block 2,974,010 (March 13, 2025)
matches the node's blocks; every one of the 333 records after it names a different block. KMD transaction
46efc80ec3582582a2f16dee999b0d259304c78ef85381e2a6fca7d92dc08173 (KMD block 4,349,550) records block 2,974,010 as
0327b2e2...d527, the node's block. Thirty minutes later, KMD transaction
fb928daaaed5f41c638c4cd1b4141c3a1072f8d83149fefd5e8da11abcbfe2c6 (KMD block 4,349,577) records block 2,974,014 as
060648a9...fc9a; the node has 07793b6b...68f8 there.

So the node had followed a side branch for ten months. Komodo never recorded anything on it after March 13, 2025:
322,705 blocks, about 290,000 THC of block rewards paid to fresh addresses by whoever ran it, and the transfers made
on it. A snapshot built on that branch could not be backed by any outside record. The snapshot was therefore moved to
the chain Komodo notarized. Nobody chose the side branch on purpose; the node followed the longer branch when it synced.

## M.3 The new source and the snapshot block

* **Source.** The public dexstats THC bootstrap (https://eu.bootstrap.dexstats.info/THC-bootstrap.tar.gz; the copy
  downloaded on December 18, 2026 has SHA256 A068309A5E3C9ADEF19A68EAE4F9F6B434BE3D834C4894B1F708B09EC757BE4F;
  the listing on dexstats.info describes an older build of the file). dexstats ran THC's explorer and Komodo Wallet
  servers next to Komodo's notaries.
* **It is the notarized chain.** Its main chain runs to block 3,031,030 (December 21, 2025). Of the 7,773 notary
  records in its block files, 7,772 name exactly its blocks. The one exception is block 2,974,010, which Komodo first
  recorded on the side branch and left thirty minutes later. Eleven notarizations fetched live from the KMD chain, from
  February to December 2025, also match.
* **The snapshot block.** The last block in it that Komodo notarized is 3,031,022: KMD transaction
  c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b, KMD block 4,749,596, December 21, 2025, 15:54 UTC.
  Its OP_RETURN holds that block's hash, the height and "THC".
* **The last 8 blocks.** Blocks 3,031,023 to 3,031,030 were undone with the bootstrap's own undo file: 129 outputs
  removed, 90 restored, net 7.2 THC, which is 8 block rewards of 0.9. They held only block rewards, notary bookkeeping
  and staking.
* **After the snapshot.** Komodo's notaries recorded THC for the last time on January 7, 2026, at block 3,031,350
  (KMD transaction 4d2374a7c7e7750f2dd2986622a14f604d7e91cf452a55e6cc1e5ba1f9dcda54). The 328 blocks between the
  snapshot and that date are in no copy the project could find; any transfers made in them are not carried over.

## M.4 Checks, all passed

| Check | Result |
|---|---|
| Two independent sources: the project's old node and the dexstats bootstrap, at the last block both branches share (2,974,009) | Total supply 273,174,502.3771454 THC from both, a difference of 0 satoshis |
| Address by address, the two sources | 93.36% of all coins sit in identical balances; every large difference is a holder moving coins after the split, and the amounts add up exactly |
| The chain rules | After that block both copies grow by exactly 0.9 THC per block plus the founders contract payment every 150th block, to the satoshi |
| Komodo, fetched live | 11 of 11 notarizations name exactly the bootstrap's blocks |
| Founders reward | 6,145 payments (blocks 2,109,300 to 3,030,900), all 6,145 unspent at the snapshot, 2,482,724.99 THC, all in the returned pool |
| Transfers made only on the side branch (would a holder lose a payment?) | Of 332,877 ordinary transactions on the side branch after the split, 10,155 are also on the notarized chain and 313,003 only move coins between the sender's own addresses. The other 9,719 pay someone else: 19,803 THC in all, the largest 141 THC, 9 over 100 THC, none over 500 THC. No holder sent or received a large payment that exists only on the side branch |
| Addresses that drop out | 360,728 addresses exist only on the side branch, almost all holding a single 0.9 THC block reward from a side branch block (566,180.64 THC in all) |
| Rebuild with the Verify Genesis kit from the published coin database | Snapshot fingerprint b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a, total 273,345,514.07657541 THC and 229 of 229 payouts: MATCH |

Launch test, December 18: build 20 (seedling-build-20) on a private mainnet node minted blocks 1 to 229 from the snapshot file; verify_genesis.py --rpc gave 229 of 229 MATCH, the coin total was 273,345,514.07657541 THC in 690,127 outputs, blocks 230 to 729 added no coins, and a proof of work block at 730 was refused, as designed (launch_test_build20_dec18.txt in the proof files). Not covered: a full replay of every block since the chain began.

## M.5 What the snapshot holds

| Item | Result |
|---|---|
| Total at launch | 273,345,514.07657541 THC (27,334,551,407,657,541 satoshis) |
| Carried over addresses | 690,127, in 229 snapshot blocks |
| Rewards contract locks | 7, all returned to the addresses that made them (3,700,010 THC) |
| Pool spread | 71,553,543.69 THC spread across 201,791,970.38 THC of ordinary balances, a factor of 1.3545906389 |
| Founders reward | in the pool, shared with every address; nobody keeps it |

**The largest transfer before the snapshot.** On August 6, 2025, at block 3,016,047, address
RUGkaVv5ifAxBQwidy7AYEY5KpmGm96qqH sent its whole balance, 800,000.50 THC in five coins it had held since late 2024,
to RAEUWNEC5JrrHUJVf2E7asZn1hskKHEaKw: transactions 68a5675cb6fdec7eb3c844650cf84f9f56fb6ce33c5cf723bfd9d82653dd5b1f,
0e7c6919052d616985ec777cfdf2aae60d063b56272fec97b7b66742151aceff and
d29ad81b74e11de136e4891a707c079853f08d73b3728ec4f818c4ff515548b0 (799,979.50 THC plus 11 THC). Every spend is signed
with the holder's own key, on the notarized chain. The new address then staked the coins, which last moved at block
3,031,011. The same signed transactions also appear on the side branch, at block 3,136,747. The project does not know
who holds these addresses, as with any other holder. At launch the address receives 1,083,659.64 THC, the same 1.3546
times every address gets.

## M.6 Proof files (second host)

Published on GitHub, separate from hempcoin.org, in the claude/genesis-proof branch: github.com/hempcoin-THC-project/hempcoin/tree/claude/genesis-proof.
Check downloads with sha256sum -c SHA256SUMS.txt.

| File | What it is | SHA256 |
|---|---|---|
| THC_chainstate_3031030_dexstats.tar.gz | The coin database of the dexstats bootstrap, as downloaded | 663da47124fc5f882dc84f8fa559680c96224abfccce946ede2b0bb684455f68 |
| rollback_3031030_to_3031022.json | Undo of its last 8 blocks, from the bootstrap's undo file | 2909621a2753504fa4131fae593b2cf0130647ad65a1816edba6b348cc8c7eb7 |
| thc_snapshot.txt | Every opening balance on the new chain (block, satoshis, script) | b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a |
| snapshot_summary.json | Totals, pool, multiplier and the 7 lock refunds | 690ebb71bf36d39d0932ae848d6a64870f018cbdf1ef1c677635c1a915f1bce9 |
| kmd_records_notarized_snapshot.json | The KMD transactions above, the split evidence and the live checks | d96032250dffe2eac0183c4d60fe9fba1336a10ca874471b52181249c655dd86 |
| kmd_thc_notarizations.json | THC notarizations found in the KMD chain in January 2026 and in monthly samples | 923b3a896338461c35ef0dd8b50eb0dacf7948376e12b78108d6b64111e0cfe2 |
| stress_test_dec18.txt | The checks in M.4, with figures | acaca2c0e9fa757a0ce7970da27823ba3430fc6c23a9f79cbdb6f5aa2028c2db |
| side_branch_superseded/ | The earlier snapshot's files, kept for the record and not used | listed in its own SHA256SUMS.txt |

The tools are in the repository under tools/verify-genesis/ and tools/verify-genesis/kmd_check/: the genesis checker
(which refuses any coin database that is not at block 3,031,022 or the bootstrap tip), a LevelDB reader with its own
Snappy decoder, and the analysis scripts.

## M.7 How to check it yourself

1. Download the coin database and the undo file and confirm their SHA256.
2. Run python3 tools/verify-genesis/verify_genesis.py --chainstate /path/to/chainstate and confirm the three MATCH
   lines. The kit undoes the last 8 blocks for you.
3. Open KMD transaction c7e2ef4a...051b on any KMD explorer and read the THC height and hash in its OP_RETURN output.
4. Anyone with their own old THC node on the notarized chain can roll it back to block 3,031,022 (invalidateblock on
   block 3,031,023) and run step 2 on their own coin database: a match proves the same balances independently.

## M.8 The largest wallet and why it is spread

The largest single balance in the old coin database, 55,816,211.39 THC, sat in the wallet of Bittrex, the exchange
where THC traded from March 2014. Bittrex has since wound down, and according to the project's records the wallet has
not moved since. Rather than carry over one address holding about 20% of all THC with no owner anyone can identify or
reach, the project spreads those coins across every carried over address in proportion to its balance, together with
the old rewards pool, reserve wallet and contract balances. Bittrex's estates were notified in writing on December
17, 2026, with replies requested by January 8, 2027, before mainnet starts (Appendix J.10).

## M.9 Why trackers show a different total

CoinMarketCap shows about 267.6M THC for the old chain, the same figure as the dexstats richlist; that figure stopped
updating when THC left its last exchange, so it predates the snapshot. The launch total above comes from the chain
data itself. Finding P-7 is closed with this note, and the migration notice to the trackers (Appendix L.3) gives the
final total.
