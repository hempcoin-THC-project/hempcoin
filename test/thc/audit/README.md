# HempCoin chain audit: how to rerun it on the final build

The audit has two kinds of checks.

## Done once (no need to repeat unless that rule changes)
| Check | Script | Result Dec 15, 2026 |
|---|---|---|
| 300M cap proof (Z3) | cap_proof.py, proof_sanity.py | proved; the proof fails when the rule is broken |
| Jackpot fairness and gaming | fairness.py | 3M draws, p = 0.13; caps hold; gaming at most 1.4% at 50% weight |
| Deposit confirmations | confirmations.py | recommend 60 |
| Governance contracts ignored on mainnet and testnet | check_dgp.py, claim_admin.py, admin_changes_rules.py | contracts claimable on plain Qtum rules; HempCoin never reads them |
| Signature spam timing | bench.c, bslh.cpp | worst block about 0.5 s |
| Genesis snapshot | ../../tools/verify-genesis/verify_genesis.py | node and kit match; full rebuild needs the old chainstate |

## Run on every release candidate (final build)
Run in this order on the final build. Point HEMPCOIND at that build's qtumd.

1. Every suite in test/thc (see ../README.md). All honor HEMPCOIND now. Thc_regtest based suites accept THC_ROOT and THC_PORT_BASE so they can run side by side.
2. exchange_rpc.py (11 checks).
3. Cross platform: push the workflow .github/workflows/audit-cross-platform.yml (branch claude/audit) with the new release tag; all three systems must report MATCH.
4. Coin stats index on the live testnet: .github/workflows/audit-coinstats.yml (branch claude/audit), with ref set to the release commit.
5. Fuzzing: copy fuzz/thc_quantum.cpp into src/test/fuzz, add it to src/test/fuzz/CMakeLists.txt, apply harness_script.patch and harness_block.patch, build with clang (-DBUILD_FOR_FUZZING=ON -DSANITIZERS=fuzzer,address,undefined), then fuzz/run_fuzz.sh.
6. Planted bugs: mutate.py (needs a normal build tree; it restores every file it changes).
7. Memory checks: ctest with an address sanitizer build.
8. Release files: check SHA256SUMS.txt and that the tag points at the released commit.

## Open items found on Dec 15 to settle before the final run
* script_flags fuzz target: removing a verification flag changed a script's result. Replay out/script_flags crash with harness_script_flags_debug.patch and THC_FUZZ_DEBUG=1 to see which flag and script.
* test_long_range.py L2: the deep fork is refused, but a node with the depth check removed refuses it too, so the test does not yet show which rule refuses it. Find the refusing rule before relying on L2.
* Planted bugs M6 (staker pays itself 1 THC extra) and M7 (cold stake key takes part of a cold vault coin) were not caught by any test: add tests for both.
* test_prune_clock_flood F1 timed out once under heavy CPU load: rerun on a quiet machine.
