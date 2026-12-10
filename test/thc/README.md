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

Run one: `python3 test_vault_staking.py`. Each prints PASS or FAIL per check and a total.
Stress sizes can be raised: `VAULT_BLOCKS=300 TX_FUZZ=10000 BLOCK_FUZZ=2000 python3 test_stress.py`.
