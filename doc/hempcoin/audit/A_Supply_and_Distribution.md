# Appendix A. Supply and distribution at launch

Part of the HempCoin (THC) chain audit, December 2026. Revised December 18, 2026 for the snapshot at THC block
3,031,022, the last block Komodo notarized in the copy used (Appendix M).

Sources: the genesis snapshot statistics (website/web/numbers/stats.json and explorer/snapshot_summary.json, built
from the snapshot file with SHA256 b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a) and the
consensus rules in src/kernel/chainparams.cpp. Every figure here can be checked against the chain once mainnet runs:
the snapshot blocks' transaction ids are fixed in the node and in tools/verify-genesis.

## A.1 Supply

| Item | Amount |
|---|---|
| Carried over from the old chain (blocks 1 to 229) | 273,345,514.07657541 THC |
| Addresses carried over one to one | 690,127 |
| Premine, presale, team, treasury or foundation allocation | none |
| New coins | only block rewards to stakers, from block 730 |
| Hard cap, enforced by code and proved for every block | 300,000,000 THC |
| Room left under the cap at launch | 26,654,485.92342459 THC |

No vote, key or person can ever raise the 300M cap.

Block rewards: 0.9 THC per block (32 second blocks), halving every 7,884,000 blocks (about 8 years). By chance some
blocks pay more: lucky blocks (1 in 200) pay 3 times the base, wild blocks (1 in 2,700) add 1,000 THC, mega blocks
(1 in 27,000) add 9,000 THC, with hard caps per period (at most 30 lucky and 3 wild per 2,700 blocks, 3 mega per
27,000 blocks). Final supply: 287.53M THC with no jackpots, about 298.77M with jackpots at their odds, and never
above 300M. Details and proofs: sections 1, 2 and 10 of the audit report.

## A.2 How old balances became new balances

1. Every balance in the old chain's coin database at block 3,031,022, a block Komodo itself notarized (KMD transaction c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b), was carried over to the same key (Appendix M).
2. Some old addresses did not belong to ordinary users: an old exchange wallet, project rewards and reserve wallets, and
   old contracts, including the founders reward, which was never spent. Their balances form the returned pool and are
   shared across every other address in proportion to what it held. Nobody, including the project, keeps them.
3. Seven locked deposits in old rewards contracts (3,700,010 THC) went back to the addresses that made them.

| Returned pool source | THC | Share of launch supply |
|---|---|---|
| Old exchange wallet (untouched since the exchange wound down) | 55,816,211.39 | 20.42% |
| Rewards pool | 9,448,315.91 | 3.46% |
| Reserve wallet | 3,747,740.50 | 1.37% |
| Old contract balances, mostly the unspent founders reward (6 addresses) | 2,541,275.90 | 0.93% |
| **Total returned pool** | **71,553,543.69** | **26.18%** |

Ordinary balances before sharing: 201,791,970.38 THC. After sharing, each address holds about 1.3546 times its old
balance. The website's Numbers page has a checker for any old address.

## A.3 Distribution by balance

| Balance at launch | Addresses | Share of addresses | THC | Share of supply |
|---|---|---|---|---|
| Over 1M | 41 | under 0.01% | 120,623,662 | 44.13% |
| 100K to 1M | 367 | 0.05% | 104,033,672 | 38.06% |
| 10K to 100K | 912 | 0.13% | 42,961,522 | 15.72% |
| 1K to 10K | 1,036 | 0.15% | 3,568,408 | 1.31% |
| 100 to 1K | 949 | 0.14% | 336,971 | 0.12% |
| 1 to 100 | 685,296 | 99.30% | 1,820,860 | 0.67% |
| Under 1 | 1,526 | 0.22% | 420 | under 0.01% |
| **All** | **690,127** | **100%** | **273,345,514** | **100%** |

Concentration: the largest 10 addresses hold 25.40% of supply, the largest 100 hold 58.06%, the largest 1,000 hold
96.03% and the largest 10,000 hold 99.36%. The median address holds 2.44 THC. 2,356 addresses hold 1,000 THC or more.

Read this with care: an address is not a person. One person or exchange can use many addresses, and most carried over
addresses hold small amounts. The figures describe addresses only.

## A.4 Dormant coins

8,896 addresses holding 63,985,699 THC (23.41% of supply) had not moved since 2019 on the old chain. They are carried
over like every other address. 27 of the largest 100 addresses are dormant (23,731,224 THC).

Old style coins must move into a post quantum vault before the backstop: block 2,960,000 (about three years after
launch, and never before January 1, 2030), or earlier if the public quantum canary coin is ever spent. Unmoved old style coins then stay frozen unless their owner rescues them into a vault by commit and reveal. The schedule is in the code and in doc/hempcoin/QUANTUM_UPGRADE.md.

## A.5 How to check this yourself

* Snapshot transaction ids: tools/verify-genesis/expected_coinbases.txt, enforced by the node
  (src/kernel/thc_snapshot.h).
* After launch: a node started with `-coinstatsindex=1` answers `gettxoutsetinfo muhash 229` with the snapshot total;
  the explorer's open API lists every snapshot output.
* tools/verify-genesis/verify_genesis.py rebuilds every payout from the old chain's coin database at block 3,031,022
  (published on the claude/genesis-proof branch) and compares all 229 payouts with the chain. Result: Appendix M.4.
