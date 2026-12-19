# HempCoin (THC) genesis proof files

These files let anyone check, without trusting the project, that the opening balances of the new HempCoin chain
are exactly the balances of the old Komodo era THC chain **that Komodo notarized**, at THC block 3,031,022.

## The snapshot block

THC block 3,031,022, hash `01be54d10337c4516a081e999bf7be3b2e60ee61349b12951d9b325ce8b6de54` (December 20, 2025).
Komodo wrote it into the KMD chain in transaction `c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b`
(KMD block 4,749,596, December 21, 2025). Komodo's notaries recorded THC for the last time on January 7, 2026
(THC block 3,031,350, KMD transaction `4d2374a7…da54`).

## Files

| File | What it is |
|---|---|
| THC_chainstate_3031030_dexstats.tar.gz | The coin database (chainstate) of the public dexstats THC bootstrap, as downloaded on December 18, 2026. It ends at block 3,031,030. |
| rollback_3031030_to_3031022.json | Undo of that copy's last 8 blocks back to 3,031,022, made from the bootstrap's own undo file (net 7.2 THC, 8 block rewards) |
| thc_snapshot.txt | Every opening balance on the new chain (block, satoshis, script); 690,127 addresses in 229 blocks |
| snapshot_summary.json | Totals, pool, multiplier and the 7 lock refunds |
| kmd_records_notarized_snapshot.json | The KMD transactions above, the split evidence, and 10 more notarizations checked live |
| kmd_thc_notarizations.json | THC notarizations found in the KMD chain in January 2026 and in monthly samples |
| stress_test_dec18.txt | Six independent checks of this snapshot, all passed |
| side_branch_superseded/ | The earlier snapshot files. They came from a node on a side branch that left Komodo's notarized chain at block 2,974,010 (March 13, 2025). Kept for the record; not used. |

Check downloads with `sha256sum -c SHA256SUMS.txt`.

## How to check it

1. Extract the chainstate: `tar -xzf THC_chainstate_3031030_dexstats.tar.gz`
2. Get the Verify Genesis kit (tools/verify-genesis on branch claude/next-build, or hempcoin.org/downloads/THC_Verify_Genesis.zip).
3. Run `python3 verify_genesis.py --chainstate chainstate`. The kit undoes the last 8 blocks with the published undo file and
   must print MATCH three times: snapshot fingerprint `b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a`,
   total 273,345,514.07657541 THC, and 229 of 229 opening block payouts.
4. Open KMD transaction `c7e2ef4a…051b` on any KMD explorer and read its OP_RETURN: it names block 3,031,022 and the hash above.

* genesis_balances.csv.gz: every carried over address with old balance, pool share and launch balance (gzip of genesis_balances.csv, sha256 9b7c54a8d121fa69b159d580de0f208415992a28eaa287f7270c26e1c080f9cf). Used by the explorer.
