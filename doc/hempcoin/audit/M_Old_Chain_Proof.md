# Appendix M. Proof of the old chain at the snapshot

Part of the HempCoin (THC) chain audit. First published December 18, 2026, and updated the same day with evidence
from the KMD chain. This appendix sets out what anyone can check without trusting the project: records on the KMD
chain, which the project does not control, and proof files and tools on a second host.

## M.1 What is claimed

The 229 opening blocks of the new chain pay out exactly the coins in the old Komodo THC chain's coin database at the
block where it ends, 3,296,715. Every address is carried over one to one. Nothing was added, dropped or changed, except
that the coins in the old pool wallets were spread across every other carried over address in proportion to its balance
(Appendix A).

## M.2 What the project's own checks prove

| Check | Result |
|---|---|
| Total of all coins in the old coin database | 274,142,817.77391741 THC (27,414,281,777,391,741 satoshis) |
| Total of all opening balances on the new chain | 274,142,817.77391741 THC, the same to the satoshi |
| Carried over addresses | 1,027,968, in 229 snapshot blocks |
| Snapshot file fingerprint (SHA256) | 02019b93fd398915de507404999785fbfb442498ff3e232cc83af978f72ff201, the same value the chain's code is built from |
| Opening block payouts | 229 of 229 transaction ids match the ones every node enforces |
| Outputs that could not be carried over | 0 |
| Rewards contract locks | 7, all refunded to their owners (3,700,010 THC) |
| Pool spread | 72,111,723.69 THC spread across 202,031,094.08 THC of ordinary balances, a factor of 1.3569337879 |

| Date | Check | Result |
|---|---|---|
| December 12, 2026 | Rebuild from the old chain's coin database | PASS: fingerprint, total and 229 of 229 payouts match |
| December 12, 2026 | Read blocks 1 to 229 from a running new chain node and compare | PASS: 229 of 229 |
| December 18, 2026 | Rebuild again from a pinned copy of the old coin database | PASS: fingerprint, total and 229 of 229 payouts match |
| December 18, 2026 | Read the same copy with the project's parser through a second reader built from the LevelDB source | Best block 06f9370f7341ba109ae5503385d776c1c52036ba5f0585b009a980df852aea2f, highest coin height 3,296,715, total 274,142,817.77391741 THC, no parse errors |

These prove the new chain matches that coin database. On their own they do not prove the database is the chain the
THC community used. That is what M.3 is for.

## M.3 What the KMD chain proves

The old THC chain was protected by Komodo's notary nodes. From time to time they wrote a recent THC block height and
block hash into a transaction on the KMD chain, which Komodo in turn notarizes into Bitcoin. Neither the project nor
anyone else can change those records. Each one can be opened on any KMD block explorer. The data is in the
transaction's OP_RETURN output: the THC block hash (32 bytes, reversed), the THC block height (4 bytes, little
endian), then the name THC.

**Sample of THC notarizations found on the KMD chain** (the full list with transaction ids is in the proof files, M.5):

| When (UTC) | KMD block | THC block recorded | THC block hash recorded |
|---|---|---|---|
| January 2025 | 4,239,172 | 2,862,532 | in the proof files |
| June 2025 | 4,456,610 | 3,005,352 | in the proof files |
| November 2025 | 4,697,102 | 3,025,508 | in the proof files |
| January 5, 2026 | 4,769,164 | 3,031,172 | 07149d19414178d02e7d06f60a92407ec115f3bc1e3ed65b5b8b22dd15c75e14 |
| January 5, 2026 | 4,770,223 | 3,031,232 | 0787962f163ebc74275d68cbb5523ae54258ea6edd48c6303dd143939b3f2542 |
| January 6, 2026 | 4,771,546 | 3,031,308 | 024d2ffa581d64867a8ae9548488bb281d5ac46c90aa86d80fb0063c28611d72 |
| **January 7, 2026, 16:06 (last found)** | **4,772,345** | **3,031,350** | **078c2c3ebe8117af063bebacd1c912989a274ea16e5b22e9c0b9e35754c8ab6b** |

Searched: every KMD block from January 2 to January 8, 2026 (a few blocks the explorer would not serve are listed in the
proof files), plus samples in every month of 2025 and of 2026 through December. No THC notarization was found after
January 7, 2026.

**What this shows.**

* Komodo's notaries followed THC through 2025, and the THC chain was at about block 3,031,350 when the notarizations
  end in early January 2026.
* The old coin database follows the same chain. It holds 271,924 coins paid to Komodo's notary address, packed densely
  up to block 3,031,473, including coins at heights KMD recorded in January (3,031,220 for example). Coins paid to that
  address appear where notaries were at work, so the database and the notarized chain are one chain up to about block
  3,031,350.

## M.4 The blocks after the last notarization (finding P-8)

The old coin database does not end where the notarizations end. It continues for about 265,000 more blocks, from about
3,031,350 to 3,296,715, which the KMD chain never recorded. The earlier documents dated the final block January 2,
2026. The KMD record shows the chain was still near block 3,031,350 on January 7, 2026, so that date cannot be right for block
3,296,715, and the snapshot date is under review with the rest of this finding.

What those blocks contain, from the coin database (coins still unspent at its end):

| Item | Amount |
|---|---|
| Unspent coins created after block 3,031,500 | 1,811,808.08 THC in 281,234 transactions |
| of which block rewards | 795,613.95 THC in 265,215 blocks, nearly all 0.9 THC each, almost every one to a new address |
| Largest single receipt in that stretch | 799,990.50 THC to one address |
| Lock contract payouts in that stretch | 556,920.00 THC |
| Unspent coins created at or before block 3,031,500 | 272,331,009.69 THC |

A new address for every mined block is how a single Komodo node mines by default, and the same pattern runs through
earlier years of the chain. Blocks at a steady pace over months, after the notaries stopped and with no notarization,
fit one node or a small group continuing the chain alone after the THC network wound down. The coin database cannot
show who made these blocks or when, because it holds no block times.

**Why it matters.** Coins and transfers in that stretch were never protected by Komodo's notarization, and wallets
that stopped with the network in January 2026 never saw them. Until the stretch is explained, the most a third party
can confirm through KMD is the chain up to about block 3,031,350.

**What will settle it.**

1. The old node's full block files, so every block from 3,031,350 to 3,296,715 can be dated and its maker identified.
2. A second snapshot rebuilt at the last notarized block, so the difference from the current snapshot is published
   address by address.
3. The project's decision on which point to carry over, recorded here before mainnet. Until then this decision is open.

## M.5 Proof files and tools (second host)

Published on GitHub, separate from hempcoin.org, in the claude/genesis-proof branch of the repository:
github.com/hempcoin-THC-project/hempcoin/tree/claude/genesis-proof. Check downloads with sha256sum -c SHA256SUMS.txt.

| File | What it is | SHA256 |
|---|---|---|
| KMD_THC_chainstate_3296715.zip | The old chain's coin database (LevelDB chainstate) used for the snapshot | 4bb389d57f64e5fc72f641a6f773bc76125872850638d818d3078e278d46bb6f |
| thc_snapshot.txt | Every opening balance on the new chain (block, satoshis, script) | 02019b93fd398915de507404999785fbfb442498ff3e232cc83af978f72ff201 |
| kmd_thc_notarizations.json | Every THC notarization found on the KMD chain in the ranges searched, with KMD block, transaction id, THC height and hash | 923b3a896338461c35ef0dd8b50eb0dacf7948376e12b78108d6b64111e0cfe2 |
| out_*.txt | Results of the analysis scripts on this coin database | listed in SHA256SUMS.txt |
| SHA256SUMS.txt | Fingerprints of all of the above | |

The tools are in the repository under tools/verify-genesis/ and tools/verify-genesis/kmd_check/: the genesis checker,
a LevelDB reader with its own Snappy decoder (no outside libraries needed), and the three analysis scripts behind M.3
and M.4, with their output.

## M.6 How to check it yourself

1. Download the coin database and confirm its SHA256.
2. Run python3 tools/verify-genesis/verify_genesis.py --chainstate /path/to/chainstate and confirm the three MATCH
   lines, or build tools/verify-genesis/kmd_check/dump_leveldb.cc and run the analysis scripts on its output.
3. Open any KMD transaction in kmd_thc_notarizations.json on a KMD explorer and read the THC height and hash in its
   OP_RETURN output.
4. Anyone with their own old THC node can run step 2 on their own coin database: a match proves the same balances
   independently of the project's copy.

## M.7 The largest wallet and why it is spread

The largest single balance in the old coin database, 55,816,211.39 THC, sat in the wallet of Bittrex, the exchange
where THC traded from March 2014. Bittrex has since wound down, and according to the project's records the wallet has
not moved since. Rather than carry over one address holding about 20% of all THC with no owner anyone can identify or
reach, the project spreads those coins across every carried over address in proportion to its balance, together with
the old rewards pool, reserve wallet and contract balances. Bittrex's estates were notified in writing on December
17, 2026, with replies requested by January 8, 2027, before mainnet starts (Appendix J.10).

## M.8 Why trackers show a different total

CoinMarketCap lists a total supply of about 267.6M THC for the old chain, about 6.5M below the coin database's total.
The stretch after the last notarization (M.4) accounts for about 1.8M of that at most, so most of the gap is older,
likely a tracker figure that was not kept current. Tracked as finding P-7. The migration notice to the trackers
(Appendix L.3) will give the final total once M.4 is settled.
