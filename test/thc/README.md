# THC test suites

Each script starts its own private regtest node(s) from `qtum/build/bin/qtumd`, runs, and stops them.
Python needs `dilithium-py` (FIPS 204) and `slh-dsa` (FIPS 205), used as independent checkers.

| Script | Covers | Time |
|---|---|---|
| test_quantum_vault.py | thc1z vault create, spend, sweep, forged and tampered spends | 5 min |
| test_vault_staking.py | claim rule, vault staking, block signature attacks, witness stripping, legacy sunset | 25 min |
| test_hash_vault_precompile.py | thc1r hash vault, EVM verifier at 0x87, Bitcoin anchored checkpoints | 8 min |
| test_anchor_tools.py | anchor.py and verify_anchors.py end to end | 3 min |
| test_stress.py | two nodes vault staking under traffic, transaction and block fuzzing | 30 min |
| test_badges.py | OG badge contract on the chain's EVM | 5 min |

| test_claim_types.py | claim rule for every snapshot output type: P2PKH compressed and uncompressed, P2SH multisig | 1 min |
| thc_regtest.py | shared regtest harness, plus sync tests (node off 500+ blocks, wallet asleep 13 hours, network splits 100 and 600 blocks) | 15 min |
| test_node_storage.py | vault staked blocks survive restart, hard kill, -reindex, -reindex-chainstate; new nodes sync on a young chain | 15 min |
| test_jackpot_draw.py | old draw can be rigged; new draw uses the stake modifier, no jackpot from a mined seed, caps hold, same after restart | 10 min |
| test_backstop_rewards.py | backstop calendar floor (B1 to B6); jackpot rewards under the real reward check; staked split and rejoin agree on kinds and supply | 25 min |
| test_prune_clock_flood.py | prune mode, a staker with a fast clock, a flood of 320 vault spends and the minimum fee | 25 min |
| test_clock_timing.py | node clock 2, 5, 10, 30 seconds slow with real 4 second stake steps | 10 min |
| crypto_kat/run.sh | ML-DSA-44 and SLH-DSA-SHA2-128s code against 43 official NIST ACVP vectors; `run.sh x86_64-w64-mingw32-gcc` with `KAT_RUN=wine` for Windows | 1 min |
| issuance_sim.py | expected issuance per year with the jackpot caps | 1 s |
| test_wallet_buttons.py | THC Tools buttons run as the page runs them: move into vault in parts, send from vault, combine coins, create and empty vaults by seed, scam shield, sign in, backup and restore, encryption, vault staking, send everything, restart (35 checks) | 3 min |

The tests added on December 13, 2026 read the node binary from HEMPCOIND (default build/bin/qtumd). Some regtest switches they use: -thcjackpottest, -thccheckpointspan, -thcsunsettimefloor, -thcstakeneedspeers.

Run one: `python3 test_vault_staking.py`. Each prints PASS or FAIL per check and a total.
Stress sizes can be raised: `VAULT_BLOCKS=300 TX_FUZZ=10000 BLOCK_FUZZ=2000 python3 test_stress.py`.
| test_vault_restore.py | restore from the 24 words after 300 sends and a 150 address gap (shows the look ahead gap; 4/6 until fixed) | 4 min |
| test_switch_supply.py | jackpot switch crossing, block by block supply audit, reorg across the switch, restart, fresh node sync (8 checks) | 6 min |
| test_stake_split.py | stake splitting: pieces, exact totals, a non splitting node agrees, pieces win on their own, the cap (7 checks) | 5 min |
