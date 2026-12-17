# HempCoin (THC) chain audit, December 2026

Status: published December 17, 2026, updated as work continues. One time checks are final. Checks tied to a specific build (test suites, fuzzing, cross platform, release files) will be rerun on the final mainnet build and this report updated with those numbers. The genesis rebuild from the old chain is PENDING.
Scope: the HempCoin node (fork of Qtum 30.3, which is based on Bitcoin Core 30), Seedling testnet build 17, plus the fixes made during this audit. Those fixes shipped in build 18 (December 16, 2026); build 19 (the same day) changed only the wallet.
What this is: an in house technical audit with machine checks, math proofs, attack tests, fuzzing and an independent code review by a reviewer that had never seen the code. An outside audit firm's review still comes before mainnet.
Every check has its script and raw output in the audit folder, so anyone can run it again.

## Exchange listing checklist

| # | Item an exchange checks | Result |
|---|---|---|
| 1 | Maximum supply is enforced by code | PASS. Proved for every block (Z3, 64 bit arithmetic). No vote, key or person can ever raise the 300M cap. |
| 2 | Emission schedule is public and matches the code | PASS. 0.9 THC per block, halving every 7,884,000 blocks (8 years), jackpots with hard caps. Final supply 299.57M at the jackpot odds, never above 300M. |
| 3 | Genesis and premine are disclosed and verifiable | PASS for the node side: 229 snapshot blocks, total 274,142,817.77391741 THC, txids committed in code and in the public Verify Genesis Kit. Full rebuild from the old chain: PENDING (needs old chain data). |
| 4 | No admin keys or governance that can change the rules | PASS. Inherited Qtum governance contracts sit in the genesis state and anyone could claim them, but HempCoin mainnet and testnet never read them. Block size and gas rules are fixed in code (proof below). |
| 5 | Replay protection against the old chain and other forks | PASS. Every coin lives in new snapshot outputs with new txids, so no old chain or Qtum transaction can be valid here, and the reverse. Own network magic, ports and address prefixes. The old chain is stopped at block 3,296,715. |
| 6 | Deposit safety and confirmations | PASS. Recommended 60 confirmations (about 32 minutes). No chain switch deeper than 2,000 blocks (17.8 hours) is ever accepted. |
| 7 | Transaction id malleability | PASS. Vault spends carry their signatures in the witness, so the txid can not be changed by re-encoding a signature. |
| 8 | Standard wallet RPC for deposits and withdrawals | PASS, 11 of 11: address checks, deposits to vault and ordinary addresses, listsinceblock, gettransaction, sendmany, fee from amount, block decoding, reorg handling, walletnotify and blocknotify. |
| 9 | Consensus attacks (51%, long range, timestamps, grinding) | PASS. Long range rewrite refused. Clock attacks tested. Jackpot gaming bounded (at most about 1.4% extra income at 50% of all weight). |
| 10 | Denial of service limits | PASS after fixes. Worst signature block about 0.5 s to check. Two network message floods found and fixed (see findings). |
| 11 | Post quantum cryptography | PASS. ML-DSA-44 and SLH-DSA-SHA2-128s match 43 official NIST test vectors. Random signatures never verify, and a single changed byte breaks a real signature (fuzzed). |
| 12 | Independent code review | DONE. 2 high, 4 medium, 5 low. Both highs fixed and retested. No coin creation, no way past the cap, no forgery, no chain split found. |
| 13 | Fuzzing | DONE (first pass): 7 targets including 3 new HempCoin targets. Found one real bug, a heap overflow inherited from Qtum that any peer could trigger (X-1), now fixed and covered by a network test. Harness checks that did not know HempCoin or Qtum rules were corrected. Full run on the final build. |
| 14 | Static analysis | PASS. cppcheck over the 53 changed C++ files: no defect in HempCoin code. |
| 15 | Same result on Windows, macOS and Linux | PASS. The published build 17 synced the live testnet to block 10,000 on all three: same block hash, same 20,285 coins, same coin set fingerprint (muhash b059e1a5...c73c). Coins in existence, 60,218,640 THC, equal the 60,200,000 test snapshot plus the 18,640 THC minted. |
| 16 | Release integrity | PASS. All three downloads match SHA256SUMS.txt, and the release tag points at the published source commit. Windows builds are not code signed yet and macOS builds are not notarized yet (testnet). Reproducible builds are planned for mainnet. |
| 17 | Third party libraries | PASS after fix: OpenSSL 3.5.10 (long term support) in every build, replacing end of life 1.1.1k. Linux now ships its own libraries; the node needs only the standard C and math libraries. |
| 18 | Full test suite | PASS: 357 checks on the build with every audit fix (section 9). |
| 19 | Open source and licenses | PASS. github.com/hempcoin-THC-project/hempcoin. The programs are GPLv3 as distributed (Qtum and the Ethereum engine); the README should say so. |
| 20 | Key generation | PASS. Strong system randomness, tagged SHA256 derivation, standard ML-DSA key generation. |
| 21 | Inflation schedule | PASS. 0.57% a year at start, halving every 8 years. |
| 22 | Node clock requirement | NOTE. Staked blocks may be only 3 seconds ahead of a node clock: run exchange nodes with NTP. |
| 23 | Post quantum strength | PASS. NIST FIPS 204 ML-DSA-44 (category 2) and FIPS 205 SLH-DSA-SHA2-128s (category 1). |
| 24 | Live network behaves as designed | PASS. A fresh outside node read all 15,598 staked testnet blocks: 31.9 second average against 32, supply exact to the coin, lucky blocks exactly at their odds (appendix E). |
| 25 | Decentralization of block making | OPEN. On the testnet the project's 3 servers make 99.6% of blocks (Nakamoto coefficient 2). Mainnet must start with independent stakers (appendix E). |
| 26 | Inherited security advisories | PASS after fixes: every Bitcoin Core advisory to December 17, 2026 checked; 2 that applied are fixed, 1 low one is open (appendix F). |
| 27 | Custody without the node wallet | PASS. Byte level vault signing spec, a worked example rebuilt from the rules alone (11 of 11), an independent verifier and 38 address test vectors (appendix D). |
| 28 | Unconfirmed deposits | NOTE. Replace by fee is on, as in Bitcoin Core: never credit before confirmation (appendix I, 4 of 4). |
| 29 | Release pipeline | PASS with open items: built only on GitHub from public source, actions pinned; release branch protection, reproducible builds and code signing still to come (appendix G). |
| 30 | Project servers and websites | PASS with open items: only expected ports open, RPC closed, modern TLS only; browser security headers missing (appendix H). |

## Findings and fixes

| # | Severity | Finding | Status |
|---|---|---|---|
| H-1 | High | A peer could ask for the same message 5,000 times in one request and get 25 to 60 MB back, enough to exhaust a node's memory with many connections | FIXED and retested: one reply per message, 1 MB per request, stops while the peer is not reading |
| H-2 | High | Stake splitting (build 17) stopped cold staking vault coins of 20,000 THC or more from staking, and the staker counted the refused block as a win | FIXED and retested: cold coins are never split; a block counts only once it is the tip |
| A-1 | Medium | Starting a node with -coinstatsindex=1 (used by many exchanges) crashed it on HempCoin chains, because the index did not know about the snapshot and jackpot amounts | FIXED in code, being retested |
| A-2 | Low | The Linux download needs Ubuntu 24.04 system libraries (libevent, Boost 1.83 and others) | FIXED: Linux is built from bundled libraries like Windows and macOS, and the build fails if the node needs anything but standard system libraries |
| A-3 | Low | The node reports Qtum's version string (v30.3.0 qtumd) and user agent | FIXED: user agent /HempCoin:.../ and the version names the HempCoin build |
| A-4 | Low | OpenSSL 1.1.1k bundled in Windows and macOS builds | FIXED: OpenSSL 3.5.10 (long term support) |
| M-1 | Medium | Rescue headers are cheap and skip the proof of stake check, so header spam is cheap | FIXED and retested: rescue headers only on a parent within 6 blocks of the tip, at most 3 per parent; the spam test now adds no chain tips and the peer is dropped |
| M-2 | Medium | After the quantum freeze, OP_SENDER still accepts elliptic curve signatures | FIXED: no transaction may carry OP_SENDER once old style signatures are frozen |
| M-3 | Medium | After Phase A and the backstop, standard transactions can not call contracts | FIXED and tested (4 of 4): vault coins pay for contract calls, each vault has its own msg.sender, unused gas returns to the vault |
| M-4 | Medium | The header proof of stake check is skipped whenever the tip is over 2 hours old | FIXED: the check runs whenever the staked coin is known; only headers whose coin is not yet known are deferred, so sync after time away still works |
| L-1 | Low | Jackpot draw can be steered a little during rescue stalls and by choosing between coins | FIXED for rescue stalls: no jackpot seeded within 10 blocks after a rescue block, and rescue blocks do not use jackpot slots. Choosing between coins remains, bounded (section 2) |
| L-2 | Low | A full message pool refused everything for a week | FIXED and tested: lowest scoring messages are evicted |
| L-3 | Low | Peers with slow clocks were disconnected for relaying valid messages | FIXED: time failures no longer punish the peer |
| L-4 | Low | Vault seed commands stayed in the console history | FIXED: kept out of history |
| L-5 | Low | Whoever mines the launch bootstrap blocks picks whose claims stake first | ADDRESSED by the published launch procedure (doc/hempcoin/LAUNCH_BOOTSTRAP.md) |
| I-4 | Info | A vault program wrapped in P2SH could be spent by anyone | FIXED: refused from the v2 switch |
| I-7 | Info | The scam shield is advice only | FIXED: the wallet says so |
| I-1 | Info | With the non default -checklevel=4, a restart in a narrow window around the backstop date could fail block checks | NOTED: default settings are not affected |
| I-5, I-6 | Info | Fixed IV for the encrypted vault seed; deterministic ML-DSA signing | KEPT on purpose: changing wallet encryption risks funds and leaks nothing practical; deterministic signing is allowed by FIPS 204 |
| X-1 | High | A peer could make a node write past the end of a buffer with one crafted block message (inherited from Qtum, found by fuzzing) | FIXED and tested. Details withheld until the Qtum developers have been told |
| X-2 | Info | The README called the Qtum code MIT; the programs as distributed are GPLv3 | FIXED |
| S-1 | Medium | Inherited from Bitcoin Core (CVE-2026-117348): one inv message repeating an orphan's id 50,000 times stalls the node | FIXED on the work branch and tested (appendix F) |
| S-2 | Medium | Inherited from Bitcoin Core (CVE-2026-117350): TCP urgent data grows a Windows or macOS node's memory without limit | FIXED on the work branch (appendix F) |
| S-3 | Low | Inherited from Bitcoin Core (CVE-2026-117346): 32 bit undo file positions | OPEN: with the Bitcoin Core 30.4 and 30.5 patches before mainnet |
| N-1 | High (before mainnet) | Testnet block making is concentrated on the project's own 3 servers | OPEN: independent launch stakers (appendix E) |
| G-1 | Medium | The release branch has no protection rule | OPEN: owner approval required for every change (appendix G) |
| G-4 | Low | Old expat and FreeType in the Linux wallet window | OPEN: upgrade before mainnet |
| H-1 | Low | Websites send no browser security headers | OPEN (appendix H) |
| A-5 | Low | The Linux downloads of builds 18 and 19 ship the node with full debug information (524 MB instead of about 29 MB), and the checksum list inside the Linux and macOS packages leaves the node out, because the file pattern hempcoin-* does not match hempcoind. The download's own checksum in SHA256SUMS.txt is correct | FIXED in the release workflow; ships with the next build |

## 1. The 300M cap
The reward rule in src/validation.cpp (GetThcSubsidy, the clamp in GetBlockSubsidy, SetThcMinted) was written out for the Z3 solver with the node's own integer sizes.
* Proved: for any height, any block kind and any running total within the cap, the next total stays within the cap, is never negative and never wraps around. By induction it holds for the whole chain.
* Proved: no block can pay more than 10,000 THC.
* Proved: while there is room, the clamp never cuts a reward.
* Checked the proof can fail: with the clamp removed, or with a huge mega bonus, Z3 finds a counterexample.
* Every reward path (block checks, block making, vault staker) uses the same limit.
* Schedule: 288.33M THC with no jackpots, 299.57M with jackpots at their odds, 300M only if every cap is hit in every period, after about 9.3 years.

## 2. Jackpot fairness
* 3,000,000 draws with the exact rule: 128 mega (111 expected), 1,169 wild (1,111), 15,017 lucky (14,994). Chi square p = 0.13. The three draws are independent of each other and of height.
* 1.62 million blocks with caps: never over 3 mega, 3 wild or 30 lucky per period.
* The node's own draw matches an independent copy on all 220 blocks checked (test_jackpot_draw.py, 5 of 5).
* Gaming: whoever makes block H minus 100 fixes the kind of block H, and only gains if they also make block H. Choosing between coins adds about 0.06%, 0.8% and 1.4% income at 10%, 30% and 50% of the weight. Holding back a block costs 0.9 THC and gains at most 0.36 THC, so it never pays.

## 3. Genesis snapshot
* The 229 coinbase txids the node enforces equal tools/verify-genesis/expected_coinbases.txt, and the total matches: 274,142,817.77391741 THC.
* A snapshot block with anything other than its committed coinbase is refused.
* PENDING: rebuild every payout from the old chain with verify_genesis.py.

## 4. Governance and admin keys
* Qtum's governance contracts are in the genesis state at 0x80 to 0x84 (byte for byte Qtum's). They have no admins, and anyone can call setInitialAdmin.
* On a chain that reads them, one user alone claimed admin and changed the block size to 600,000 bytes in 5 blocks (audit/governance/admin_changes_rules.py).
* HempCoin mainnet and testnet never read them: src/qtum/qtumDGP.cpp returns the fixed defaults whenever HempCoin rules are on, and the testnet inherits the mainnet rules. Block size 2 MB, min gas price 40, block gas limit 40M and the gas schedule are fixed in code.

## 5. Deposits and confirmations
Chance that an attacker with a share of all staking weight rewrites a deposit after z confirmations (Nakamoto's catch up formula, 32 second blocks):

| Attacker share | Risk under 1 in 1,000 | Risk under 1 in 1,000,000 |
|---|---|---|
| 10% | 5 (3 min) | 11 (6 min) |
| 20% | 11 (6 min) | 21 (11 min) |
| 30% | 24 (13 min) | 49 (26 min) |
| 40% | 89 (48 min) | 184 (98 min) |
| 45% | 340 (3 h) | 704 (6.3 h) |

Recommended: 60 confirmations. Hard limit: nothing deeper than 2,000 blocks can be reversed.

## 6. Attacks
* Long range (test_long_range.py, 4 of 4): a heavier chain splitting inside the limit is accepted; one splitting past the limit is refused, also after a restart.
* Signature spam: ML-DSA-44 checks take 0.148 ms and each spends 2,420 from a budget equal to the witness size, so a block can force at most about 3,306 (0.49 s). SLH-DSA checks take 0.52 ms, at most about 1,018 per block (0.53 s). Blocks are 32 seconds apart.

## 7. Independent review
A reviewer that had never seen the code diffed HempCoin against Qtum v30.3 (10,337 lines) and tried to break it. Results are in the findings table.

## 8. Fuzzing and planted bugs
* New targets thc_pq_verify_any, thc_pq_no_forgery, thc_block_sig: millions of runs, no crash, no random signature ever verified, no changed byte ever passed.
* Bitcoin Core targets script_interpreter: clean. script and block: stopped on harness checks that do not know HempCoin's rules (malformed vault outputs refused by policy; block checks read the clock); harness fixed. script_flags: Qtum's SCRIPT_OUTPUT_SENDER flag permits OP_SENDER instead of restricting (same in Qtum), so the harness keeps it fixed. A second block run found the X-1 overflow, now fixed.
* Planted bugs (a rule broken on purpose, then the tests run): 4 of 7 caught (jackpot cap off by one, wrong draw word, quantum signature ignored, cap clamp removed). The three that were not caught at first (a staker paying itself 1 THC extra, a cold coin not returned whole, the rewrite limit removed) are now caught by new tests. The last one showed the rewrite limit is enforced twice, by height and by time (older-than-checkpoint).

## 9. Full test run on the build with every audit fix (work branch, December 16, 2026)

| Suite | Result |
|---|---|
| NIST ML-DSA and SLH-DSA vectors | pass |
| test_quantum_vault | 21 pass |
| test_claim_types | 6 pass |
| test_vault_staking | 31 pass |
| test_hash_vault_precompile | 28 pass |
| test_anchor_tools | 4 pass |
| test_badges | 16 pass |
| test_node_storage | 12 pass |
| test_backstop_rewards | 8 pass |
| test_rescue_cap | 13 pass |
| test_script_cold_canary | 66 pass (2 new attack checks) |
| test_fuzz_script_cold | 5 pass |
| test_vault_wallet | 33 pass |
| test_stake_split | 7 pass |
| test_wallet_buttons | 35 pass |
| test_vault_restore | 6 pass |
| test_jackpot_draw | 5 pass |
| test_long_range (new) | 5 pass |
| test_messaging (new) | 2 pass |
| test_vault_sender (new) | 4 pass |
| test_mutated_pos_block (new) | 2 pass |
| test_switch_supply | 8 pass |
| test_stress | 13 pass |
| test_clock_timing | 7 pass |
| test_prune_clock_flood | 9 pass |
| exchange_rpc (new) | 11 pass |
| test_old_wallet_sweep | not run: needs test wallet files that are not in this workspace |

Total: 357 checks, all passing. Every planted bug from section 8 is now caught by a test.

Build 19 wallet (December 16, 2026), on the wallet and node built from the published source: test_claim_pieces (new) 16 pass, test_one_to_one_claim (new) 12 pass, test_stake_split 7 pass, test_wallet_buttons 35 pass, and the wallet starts and answers without a screen.

## 10. Design audits (one time; only change if the rules change)

### Post quantum security levels
* Vault, script and block signatures use ML-DSA-44 (FIPS 204). FIPS 204 offers security categories 2, 3 and 5; ML-DSA-44 is category 2, the smallest, chosen for signature size (2,420 bytes).
* Hash vaults use SLH-DSA-SHA2-128s (FIPS 205), category 1, a different math family (hash based) as a backup to the lattice scheme.
* Signatures are domain separated: a transaction signature can never pass as a block signature (fuzzed, section 8).
* Vault addresses commit to SHA256 of the public key: a quantum computer needs about 2^128 work to find another key for the same address.

### Key generation
* The wallet master key comes from Bitcoin Core's strong random source (GetStrongRandBytes: operating system randomness mixed with hardware sources).
* Vault master = SHA256("THC vault master v1" || master private key || chain code). Each vault key seed = SHA256("THC vault key v1" || vault master || chain || index), fed to the standard ML-DSA key generation.
* ML-DSA signing is deterministic, so no signature depends on a random number at signing time.
* Note: anyone holding the wallet's master private key (for example an export with listdescriptors true) can rebuild every vault key. Guard such exports like the 24 words.

### Clock rules
* A staked or rescue block may be at most 3 seconds ahead of a node's own clock (FutureDrift = clock + staking time step of 3 seconds), compared with 2 hours in Bitcoin. This stops timestamp games but means a node with a slow clock briefly refuses valid blocks. Exchanges must run their nodes with NTP time sync. Slow clocks of 2, 5, 10 and 30 seconds are covered by test_clock_timing.py.

### Inflation (expected, jackpots at their odds and caps)
| Years | New THC per year | Inflation per year |
|---|---|---|
| 1 to 8 | about 1,573,000 | 0.57% falling to 0.55% |
| 9 to 16 | about 787,000 | 0.27% |
| 17 to 24 | about 393,000 | 0.13% |
| 25 to 32 | about 197,000 | 0.07% |
| 33 to 40 | about 98,000 | 0.03% |
Supply passes 298.5M after 40 years and never reaches 300M.

### Cost of spam
At the minimum relay fee (0.004 THC per kB), filling every 2 MB block costs about 8 THC per block, about 21,600 THC per day.

### Licenses
* Bitcoin Core: MIT. Qtum states it is GPLv3 licensed, and the bundled Ethereum engine (src/eth_client) is GPL version 3, so the HempCoin programs as distributed are GPLv3. Full source for every release is public, which GPLv3 requires.
* PQClean ML-DSA and ML-KEM: public domain (CC0). SLH-DSA (slhdsa-c): ISC. libsecp256k1: MIT. LevelDB: BSD. blst: Apache 2.0. Crypto++: Boost style license.
* Finding: the README says the Bitcoin Core and Qtum code is under MIT. It should say the combined program is GPLv3, as Qtum does.

## 11. Live upgrade of the test network (December 16, 2026)

Several rule changes switch on at testnet block 20,000. Every project node was upgraded to build 18 two days ahead, one at a time:

| Node | Build | Self test | Offline |
|---|---|---|---|
| seed1 | 18 | passed | about 1 minute |
| seed2 | 18 | 14 of 14 passed | about 1 minute |
| seed3 | 18 | 14 of 14 passed | about 1 minute |
| explorer | 18 | 14 of 14 passed, website and faucet back | about 1 minute |

Each server checked the download against the published checksum before installing it, kept its old program for a rollback, and installed operating system security updates with the same restart. Afterwards every node reported build 18 and all followed one chain, within a block or two of each other. The network kept making blocks throughout.


## Appendix A. Supply and distribution at launch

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

1. Every balance on the old chain at its final block, 3,296,715 (January 2, 2026), was carried over to the same key.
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


## Appendix B. How rules change and what happens when something goes wrong

Part of the HempCoin (THC) chain audit, December 2026. DRAFT. Lines marked PROPOSED are policy choices waiting for
the project's sign off.

## B.1 What can never change

* No vote, key or person can ever raise the 300M cap. The cap is in the consensus code and proved for every block
  (audit report section 1).
* There are no admin keys. No person can freeze, move or reverse anyone's coins, and no contract on the chain can
  change block size, gas or fee rules (audit report section 4).
* The only freeze in the rules applies to everyone the same way and is published years ahead: unmoved old style coins
  freeze at the backstop (block 9,860,000 and never before January 1, 2037), or earlier only if the public quantum
  canary coin is spent (appendix A.4).

## B.2 How a rule change happens

A change to the consensus rules needs every node operator to run new software. Nobody can switch it on remotely.

1. The change is written in the open code repository with tests, and described in plain words.
2. It runs first on the Seedling test network, switched on at a fixed future block height so the test network never
   splits.
3. A release is published with checksums. Each rule change switches on at a block height written into that release.
4. Notice before the switch height: at least 48 hours on the test network, and at least 30 days on the main network,
   sent to exchanges, pools and node operators by email and posted on the website and social channels (PROPOSED).
5. The release notes say plainly whether a node that does not upgrade will stop following the chain at that height.

Changes that touch only the wallet or how a node talks to its peers (not consensus) can ship in any release.
Exchanges are told when a release fixes a security problem.

Example from the test network: build 18 switched four rule changes on at block 20,000. Every project node was upgraded
about two days before that height, and testers were told to install before it.

## B.3 Incidents

| Event | What the chain does on its own | What the project does |
|---|---|---|
| No blocks for 5 minutes (most stakers offline) | A connected staking node makes a zero reward rescue block (proof of work, fixed easy target, valid only 300 seconds after the last block) so the chain keeps moving; staking resumes when stakers return | Investigate, post a status note |
| Network split (cable cut, provider outage) | The two sides rejoin by themselves after up to 2,000 blocks (about 17.8 hours) of separation (tested at 600 and 1,500) | Post a status note; advise exchanges to pause deposits until the split heals |
| Split longer than 2,000 blocks | Nodes refuse to rewrite that much history | Publish a manual rejoin procedure; exchanges pause deposits and withdrawals until it is done |
| A node's clock is several seconds off | That node sees new blocks late; a staker with a fast clock has its blocks refused | Node warns its owner; run NTP |
| Security problem reported | n/a | Private report to info@hempcoin.org (subject "Security", see SECURITY.md); fix, release, then publish the finding. Problems inherited from another project (Qtum, Bitcoin Core) are reported to them privately first |
| Quantum canary spent | Every old style coin freezes from the next block; vault coins keep moving | Announce at once; no action can undo it |

Planned before mainnet (not yet in place): an automatic stall alarm that emails the project, more seed nodes on other
providers, published contacts for exchanges, and a status page.

## B.4 Releases

* Every release lists SHA256 checksums of every download; the release tag points at the exact source commit.
* Windows code signing, macOS notarization and reproducible builds (anyone can rebuild the same files) are planned
  for mainnet.


## Appendix C. Compliance facts for exchanges and analytics firms

Part of the HempCoin (THC) chain audit, December 2026. DRAFT. These are technical facts about the chain, not legal
advice or a legal opinion.

## C.1 A public, traceable ledger

* Every transaction, address and amount is public on the chain, as on Bitcoin. The chain has no mixing, no hidden
  amounts, no stealth addresses and no ring signatures.
* Post quantum vault addresses (thc1z, thc1y, thc19, thc1r) are ordinary public addresses. Only the signature type is
  new; they are as traceable as any Bitcoin address.
* An open block explorer with a public API: explorer.hempcoin.org (claims, jackpots, vault totals, the canary and
  migration countdowns, rich list).

## C.2 No one can control funds

* No admin keys, no blacklist and no way for anyone (including the project) to freeze, seize or move a person's coins.
* The only freeze is the published, rule based one for unmoved old style coins (appendix A.4), applied to everyone.
* Supply is fixed by code: at most 300M THC, and nobody receives coins except stakers (block rewards).

## C.3 Wallet messaging (off chain)

The node can relay short wallet to wallet messages, end to end encrypted with post quantum keys (ML-KEM-768 and
ML-DSA-44). Messages carry no value and are never written to the chain. They expire after 7 days, and every message
needs proof of work, with rate limits and size caps to stop spam. Every payment stays on the public ledger.

Planned: a node setting to turn message relay off, so exchange nodes can choose not to carry messages.

## C.4 Smart contracts and other components

* The chain runs Ethereum style smart contracts (from Qtum). Anyone can deploy a contract, including tokens. Tokens
  issued by others are not THC and are not covered by this report.
* THC on Base (a bridge to the Base network) is a separate component with its own security review and threat model
  (bridge/base in the code repository).

## C.5 Blockchain analytics coverage

Exchanges usually need their analytics provider to support a chain before they list it. The project will ask
Chainalysis, Elliptic and TRM Labs to add THC, and will give them node access, the address formats (see the exchange
integration guide) and this report. Status: not yet contacted.

## C.6 What exchanges handle themselves

Customer identity checks, sanctions screening, Travel Rule messages and transaction monitoring are the exchange's
own duties. THC is a standard public ledger, so the usual tools work once an analytics provider supports it.

## C.7 Project facts

* Founded 2013; public fair launch by mining in early 2014. No premine, presale, ICO or outside funding.
* Code: github.com/hempcoin-THC-project/hempcoin (GPLv3 as distributed).
* Contact: info@hempcoin.org (security reports: subject "Security").


## Appendix D. Custody spec: signing and checking vault payments without the node wallet

Part of the HempCoin (THC) chain audit, December 2026. For exchanges and custody providers that build and sign
transactions with their own systems. Every rule here was checked against a real spend made by the node
(test/thc/custody/test_vault_spend_spec.py, 11 of 11), with the hash written from scratch and the signature checked
by a separate verifier.

## D.1 Vault address (thc1z)

* Encoding: bech32m (BIP350), human readable part thc on mainnet (tthc on the test network), witness version 2,
  32 byte program. The address starts with thc1z because z encodes version 2.
* Program: SHA256 of the 1,312 byte ML-DSA-44 public key.
* Output script: 0x52 0x20 followed by the 32 byte program (OP_2, push 32 bytes).

Other vault types use the same encoding with another version: thc1r (version 3, hash vault, SLH-DSA-SHA2-128s),
thc1y (version 4, script vault), thc19 (version 5, cold staking vault).

## D.2 Spending a vault coin

1. Build the transaction as for any SegWit input (version 2, normal sequence and lock time).
2. Signature hash: exactly BIP143 (SegWit version 0) with SIGHASH_ALL, using as script code the output script
   0x52 0x20 <program> (serialized with its length byte 0x22) and the coin's amount in satoshis.
3. Sign the 32 byte hash, in raw digest order, with ML-DSA-44 (NIST FIPS 204, pure, external) and the context string
   "THC quantum vault v1" (20 ASCII bytes). The signature is 2,420 bytes. No sighash byte is added.
4. Witness: two items, the signature then the 1,312 byte public key. The input script stays empty.

A vault input weighs about 976 virtual bytes. Every node checks: exactly two witness items of these sizes, SHA256
of the key equals the program, and the signature verifies over the hash.

## D.3 Worked example and test vectors

* test/thc/custody/vault_spend_example.json: a complete spend with every value in hex: address, program, output script,
  amount, unsigned transaction, BIP143 preimage, signature hash, public key, signature and signed transaction.
* test/thc/custody/vault_verify.c: a short verifier (25 lines) using the ML-DSA-44 code the node ships (PQClean). It checks the
  example's signature, and fails if the hash, the amount or any output changes, or if the hash bytes are reversed.
* test/thc/custody/address_vectors.json: 38 mainnet address vectors (vault, hash vault, cold staking vault, legacy,
  P2SH and native SegWit), valid and corrupted, each with the node's own verdict. All upper case bech32m is valid;
  mixed case, a changed character, a missing character, the testnet prefix and the Bitcoin prefix are all refused.
* The ML-DSA-44 code matches all official NIST test vectors (audit report, checklist item 11).

## D.4 Notes

* Signing is deterministic: the same key and hash always give the same signature.
* Keys: any FIPS 204 ML-DSA-44 implementation works. The node wallet derives vault keys from its HD key by a published
  rule (audit report section 10), so a wallet backup or the 24 vault words recover every vault.
* Coins carried over from the old chain (created in blocks 1 to 229) may only be paid to vault outputs.


## Appendix E. The live test network, measured

Part of the HempCoin (THC) chain audit, December 2026. A fresh node (the published build 19, checksum verified)
synced the live Seedling test network from block 0 on a GitHub server with no connection to the project, then read
every block (.github/workflows/audit-live-network.yml on branch claude/audit). Measured December 17, 2026 at block
16,100. Staking started at block 503, so 15,598 staked blocks were measured.

## E.1 Block times

| Measure | Result |
|---|---|
| Target | 32 seconds |
| Average | 31.9 seconds |
| Median | 24 seconds |
| 95% of blocks within | 92 seconds |
| Longest gap | 336 seconds |
| Gaps over 5 minutes | 3 (the rescue rule that covers such gaps switches on at testnet block 20,000) |
| Blocks with a time earlier than the block before | 0 |

## E.2 Supply

Coins in existence at block 16,100: 60,234,178.6 test THC. That is exactly the 60,200,000 test snapshot plus the
34,178.6 THC the reward rules say were paid. Nothing was created outside the rules.

## E.3 Jackpots against their odds

| Kind | Seen | Expected at the odds | Note |
|---|---|---|---|
| Lucky (1 in 200) | 78 | 78.0 | exact |
| Wild (1 in 2,700) | 2 | 5.8 | a shortfall this size happens about 7% of the time by chance |
| Mega (1 in 27,000) | 2 | 0.6 | two or more happens about 11% of the time by chance |

The test network still uses the first jackpot draw until block 20,000; the new draw and caps were tested separately
(audit report section 2).

## E.4 Who makes the blocks (decentralization)

| Measure | Result |
|---|---|
| Different staking addresses | 6 |
| Share of the three project seed servers | 33.77%, 32.93%, 32.91% (99.6% together) |
| Nakamoto coefficient (fewest stakers that together make more than half the blocks) | 2 |
| Chain forks seen by the fresh node | none |

**Finding (open, before mainnet):** the test network's blocks come almost entirely from the project's own three
servers, so two of them together could control it. That is normal for a project run test network, but mainnet must
start with independent stakers run by different people on different providers. The project's launch plan calls for
3 or 4 launch stakers run by different people on different providers, and for more seed nodes on other providers;
this report will publish the mainnet figures once it runs.


## Appendix F. Security fixes inherited from Bitcoin Core

Part of the HempCoin (THC) chain audit, December 2026. HempCoin builds on Qtum 30.3, which builds on Bitcoin Core
30. Every Bitcoin Core security advisory published up to December 17, 2026 (bitcoincore.org/en/security-advisories)
was checked against the HempCoin code. Advisories fixed before Bitcoin Core 30.0 are in the base code. The ones
below were fixed in Bitcoin Core 30.0 or later and were checked one by one in the source.

| Advisory | What it is | Severity (Bitcoin Core) | HempCoin |
|---|---|---|---|
| CVE-2025-62859 | Block processing stall through a malleated compact block | Medium | Present: the block is checked for tampering before its download state is cleared |
| CVE-2025-62860 | Inbound Tor connections wrongly given whitelist permissions | Medium | Present: inbound onion connections are never whitelisted |
| CVE-2025-62861 | Block making halted by TRUC sibling eviction during a reorg | High | Present: TRUC checks are skipped when transactions return from a disconnected block |
| CVE-2025-46597, -46598, -54604, -54605 | Four low severity issues fixed in Core 30.0 | Low | Present (in the Core 30 base) |
| CVE-2026-117348 | Node stall through one inv message repeating an orphan's id 50,000 times (fixed in Core 30.5) | Medium | **Was affected; FIXED** on the work branch: each announced transaction is handled once per message. Test test_orphan_inv_stall.py: before the fix, 10 such messages tied the node up for 5.5 seconds with waits up to 1.47 seconds; the test requires a worst wait under 0.5 seconds |
| CVE-2026-117350 | Unbounded memory growth through TCP urgent data, Windows and macOS only (fixed in Core 30.4) | Medium | **Was affected; FIXED** on the work branch: an exceptional socket event no longer forces a read while the peer's reads are paused |
| CVE-2026-117349 | Unbounded memory growth from peers that claim to be older than BIP31 (fixed in Core 30.4) | Medium | Not affected: HempCoin refuses every peer older than protocol version 70023 |
| CVE-2026-117346 | Undo file positions stored in 32 bits (fixed in Core 30.4); on Windows the limit is 2 GiB | Low | **Affected; OPEN.** To be fixed with the rest of the Bitcoin Core 30.4 and 30.5 patches before mainnet |

Plan: bring in all Bitcoin Core 30.x security patches with every HempCoin release from now on, and recheck this table
before mainnet. Problems found in inherited Qtum code are reported to the Qtum developers privately first (one so far,
X-1 in the findings table).


## Appendix G. Software supply chain

Part of the HempCoin (THC) chain audit, December 2026.

## G.1 How a release is built

* Every download is built on GitHub's servers from the public source (.github/workflows/hempcoin-release.yml), never on
  a developer's computer. Windows and Linux are built from bundled libraries (depends/), macOS likewise.
* Each release lists SHA256 checksums, and its tag points at the exact source commit.
* Before any Windows release is published, the Windows build checks its post quantum signature code against the NIST
  test vectors on a real Windows machine; a mismatch stops the release.
* The Linux node must need nothing but the standard C and math libraries, or the build stops.
* GitHub actions used by the release are pinned to exact commits (from the next release on), so a changed action
  cannot slip into a build.

## G.2 Findings

| # | Finding | Status |
|---|---|---|
| G-1 | The release branch (claude/seedling) has no protection rule: any push to it publishes new wallets with no second approval | OPEN. The owner adds a rule in GitHub that requires his approval for every change to that branch |
| G-2 | GitHub actions were referenced by version label, which their publisher can move | FIXED: pinned to exact commits |
| G-3 | Linux downloads carried the node with full debug information and left it out of the inner checksum list (finding A-5) | FIXED in the release workflow |
| G-4 | Two libraries in the Linux wallet's window toolkit are old: expat 2.4.8 and FreeType 2.11.0 (FreeType before 2.13.1 has CVE-2025-27363). They only read the computer's own font settings and font files, are not in the node, and are not used by the Windows or macOS builds | OPEN, low: upgrade both before mainnet |
| G-5 | Builds can not yet be reproduced byte for byte by outsiders; Windows builds are not code signed and macOS builds are not notarized | OPEN: planned for mainnet |

## G.3 Bundled libraries (software bill of materials)

| Library | Version | Used by | License |
|---|---|---|---|
| OpenSSL | 3.5.10 (long term support) | node and wallet | Apache 2.0 |
| Boost | 1.88.0 | node and wallet (headers) | Boost |
| libevent | 2.1.12 | node and wallet | BSD 3 clause |
| GMP | 6.3.0 | node and wallet | LGPL 3 or GPL 2 |
| SQLite | 3.46.1 | wallet database | public domain |
| ZeroMQ | 4.3.5 | node notifications | MPL 2.0 |
| Cap'n Proto | 1.2.0 | build support | MIT |
| Qt | 6.7.3 | wallet window | LGPL 3 |
| qrencode | 4.1.1 | wallet QR codes | LGPL 2.1 |
| expat 2.4.8, FreeType 2.11.0, fontconfig 2.12.6, libxcb and its utilities, libxkbcommon 0.8.4, libXau 1.0.9, xcb-proto 1.15.2, xproto 7.0.31 | as listed | Linux wallet window only | MIT style, FreeType License |
| systemtap | 4.8 | tracing headers only | header only |

Code kept inside the source tree: libsecp256k1 (MIT), LevelDB (BSD), PQClean ML-DSA and ML-KEM (public domain, CC0),
slhdsa-c SLH-DSA (ISC), the Ethereum engine evmone and cpp-ethereum (Apache 2.0 and GPL 3), blst (Apache 2.0),
Crypto++ (Boost). The programs as distributed are GPL 3 (audit report section 10).


## Appendix H. The project's servers and websites, checked from outside

Part of the HempCoin (THC) chain audit, December 2026. Checked from a GitHub server with no access to the project's
machines (.github/workflows/audit-ports.yml and audit-live-network.yml on branch claude/audit), December 17, 2026.

## H.1 Open ports on the project's five servers

TCP ports 1 to 10,000 plus the node ports (36777, 36778, 36877, 36878) were scanned.

| Server | Open | Node RPC ports (36778, 36878) |
|---|---|---|
| seed1, seed2, seed3 | SSH (22), testnet peers (36877) | blocked |
| explorer | SSH (22), web (80, 443), testnet peers (36877) | blocked |
| play | SSH (22), web (80, 443) | blocked |

Nothing else is reachable. On every server the node's RPC port listens only on the machine itself, SSH accepts keys
only (no passwords) behind fail2ban, and a firewall allows only the ports above (project server checks, December 13).
Operating system security updates were installed on all five on December 16.

## H.2 Websites

| Site | TLS 1.0 and 1.1 | TLS 1.2 and 1.3 | Certificate valid until | http redirects to https |
|---|---|---|---|---|
| hempcoin.org | refused | accepted | April 15, 2027 | yes |
| explorer.hempcoin.org | refused | accepted | March 11, 2027 (renews itself) | yes |
| play.hempcoin.org | refused | accepted | March 10, 2027 (renews itself) | yes |

## H.3 Findings

| # | Finding | Status |
|---|---|---|
| H-1 | None of the three sites sends the standard browser protection headers: Strict-Transport-Security, Content-Security-Policy, X-Frame-Options and X-Content-Type-Options | OPEN: add to the web server settings (a few lines each) |
| H-2 | The explorer and play servers show their web server version | OPEN: turn off the version banner |
| H-3 | SSH is reachable from the whole internet (keys only) | Acceptable; a cloud firewall rule limiting SSH to known addresses would remove it |


## Appendix I. Deposit safety and running a node

Part of the HempCoin (THC) chain audit, December 2026.

## I.1 Never credit an unconfirmed deposit

Like Bitcoin Core since version 28, a THC node accepts a higher fee payment of the same coin in place of an
unconfirmed one (full replace by fee). Test test_deposit_safety.py (4 of 4, regtest):

| Step | Result |
|---|---|
| A customer pays an exchange's vault deposit address; the payment is unconfirmed | the exchange's wallet shows it |
| The customer sends the same coin back to himself with a higher fee | the node replaces the deposit |
| The exchange's wallet | the deposit is gone |
| After one confirmation, a double spend of a deposit | refused |

Credit deposits only after confirmations: 60 recommended (about 32 minutes; risk table in section 5 of the report),
and nothing deeper than 2,000 blocks can ever be reversed. Watch for replaced transactions with `walletnotify`,
`listsinceblock` and the `walletconflicts` field of `gettransaction`, as on Bitcoin.

## I.2 What a node needs

Measured on the project's test network servers (DigitalOcean, 1 shared CPU, 1 or 2 GB memory, December 16):
the node runs with memory use around a third of 1 GB and the whole system disk (node plus operating system) under
6 GB. The main network starts with about 1 million carried over addresses, so its coin database is larger from day
one.

Recommended for an exchange node: 2 CPU cores, 4 GB memory, 50 GB SSD, NTP time sync (blocks may be at most 3
seconds ahead of the node's clock), the peer port open (36777 on mainnet) and the RPC port (36778) closed to the
internet. With `-coinstatsindex=1` the node can report supply at any height.
