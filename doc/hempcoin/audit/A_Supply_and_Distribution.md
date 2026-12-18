# Appendix A. Supply and distribution at launch

Part of the HempCoin (THC) chain audit, December 2026.

Sources: the genesis snapshot statistics (website/web/numbers/stats.json and explorer/snapshot_summary.json, built
from the snapshot file with SHA256 02019b93fd398915de507404999785fbfb442498ff3e232cc83af978f72ff201) and the
consensus rules in src/kernel/chainparams.cpp. Every figure here can be checked against the chain once mainnet runs:
the snapshot blocks' transaction ids are fixed in the node and in tools/verify-genesis.

## A.1 Supply

| Item | Amount |
|---|---|
| Carried over from the old chain (blocks 1 to 229) | 274,142,817.77391741 THC |
| Addresses carried over one to one | 1,027,968 |
| Premine, presale, team, treasury or foundation allocation | none |
| New coins | only block rewards to stakers, from block 730 |
| Hard cap, enforced by code and proved for every block | 300,000,000 THC |
| Room left under the cap at launch | 25,857,182.22608259 THC |

No vote, key or person can ever raise the 300M cap.

Block rewards: 0.9 THC per block (32 second blocks), halving every 7,884,000 blocks (about 8 years). By chance some
blocks pay more: lucky blocks (1 in 200) pay 3 times the base, wild blocks (1 in 2,700) add 1,000 THC, mega blocks
(1 in 27,000) add 9,000 THC, with hard caps per period (at most 30 lucky and 3 wild per 2,700 blocks, 3 mega per
27,000 blocks). Final supply: 288.33M THC with no jackpots, about 299.57M with jackpots at their odds, and never
above 300M. Details and proofs: sections 1, 2 and 10 of the audit report.

## A.2 How old balances became new balances

1. Every balance in the old chain's coin database at its final block, 3,296,715, was carried over to the same key (the block's date and the stretch after the last KMD notarization are under review, finding P-8).
2. Some old addresses did not belong to ordinary users: an old exchange wallet, project rewards and reserve wallets, and
   old contracts. Their balances form the returned pool and are shared across every other address in proportion to
   what it held. Nobody, including the project, keeps them.
3. Seven locked deposits in old rewards contracts (3,700,010 THC) went back to the addresses that made them.

| Returned pool source | THC | Share of launch supply |
|---|---|---|
| Old exchange wallet (untouched since the exchange wound down) | 55,816,211.39 | 20.36% |
| Rewards pool | 9,448,315.91 | 3.45% |
| Reserve wallet | 3,747,740.50 | 1.37% |
| Old contract balances (7 addresses) | 3,099,455.90 | 1.13% |
| **Total returned pool** | **72,111,723.69** | **26.30%** |

Ordinary balances before sharing: 202,031,094.08 THC. After sharing, each address holds about 1.3569 times its old
balance. The website's Numbers page has a checker for any old address.

## A.3 Distribution by balance

| Balance at launch | Addresses | Share of addresses | THC | Share of supply |
|---|---|---|---|---|
| Over 1M | 41 | under 0.01% | 120,908,273 | 44.10% |
| 100K to 1M | 365 | 0.04% | 103,926,421 | 37.91% |
| 10K to 100K | 914 | 0.09% | 43,170,159 | 15.75% |
| 1K to 10K | 1,034 | 0.10% | 3,563,853 | 1.30% |
| 100 to 1K | 946 | 0.09% | 337,124 | 0.12% |
| 1 to 100 | 1,023,156 | 99.53% | 2,236,566 | 0.82% |
| Under 1 | 1,512 | 0.15% | 422 | under 0.01% |
| **All** | **1,027,968** | **100%** | **274,142,818** | **100%** |

Concentration: the largest 10 addresses hold 25.37% of supply, the largest 100 hold 58.02%, the largest 1,000 hold
95.89% and the largest 10,000 hold 99.21%. The median address holds 1.22 THC. 2,354 addresses hold 1,000 THC or more.

Read this with care: an address is not a person. One person or exchange can use many addresses, and most carried over
addresses hold small amounts. The figures describe addresses only.

## A.4 Dormant coins

8,897 addresses holding 64,096,382 THC (23.38% of supply) had not moved since 2019 on the old chain. They are carried
over like every other address. 27 of the largest 100 addresses are dormant (23,772,274 THC).

Old style coins must move into a post quantum vault before the backstop: block 9,860,000 (about ten years after
launch, and never before January 1, 2037), or earlier if the public quantum canary coin is ever spent. Unmoved old
style coins are then frozen for good. The schedule is in the code and in doc/hempcoin/QUANTUM_UPGRADE.md.

## A.5 How to check this yourself

* Snapshot transaction ids: tools/verify-genesis/expected_coinbases.txt, enforced by the node
  (src/kernel/thc_snapshot.h).
* After launch: a node started with `-coinstatsindex=1` answers `gettxoutsetinfo muhash 229` with the snapshot total;
  the explorer's open API lists every snapshot output.
* tools/verify-genesis/verify_genesis.py rebuilds every payout from the old chain's final state (result to be added
  to section 3 of the audit report).
