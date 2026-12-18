# Verify the THC genesis yourself

HempCoin's new chain starts with 229 snapshot blocks that pay every holder of the old chain. Nobody has to take our word for any of it. These files let anyone rebuild every payout from the old chain and prove the new chain pays exactly that.

## What the chain enforces

Blocks 1 to 229 may contain only a coinbase, and each coinbase txid must equal a value hardcoded in the node. A txid is a hash of every output in the block, so changing one balance by one satoshi changes the txid and every node rejects the block. The expected txids are in `expected_coinbases.txt`.

## Check 1: rebuild from the old chain

You need the `chainstate` folder of the old THC chain that Komodo notarized, at block 3,031,022. Two ways to get it:

* The public dexstats bootstrap (https://eu.bootstrap.dexstats.info/THC-bootstrap.tar.gz; the copy used on December 18, 2026 had SHA256 A068309A5E3C9ADEF19A68EAE4F9F6B434BE3D834C4894B1F708B09EC757BE4F). Its chainstate ends at block 3,031,030. The builder undoes the last 8 blocks for you with `rollback_3031030_to_3031022.json`, made from the bootstrap's own undo file.
* An old THC node of your own on the notarized chain, rolled back to block 3,031,022 (`invalidateblock` on block 3,031,023), stopped before copying.

Any other chainstate is refused. Block 3,031,022 is hash 01be54d10337c4516a081e999bf7be3b2e60ee61349b12951d9b325ce8b6de54, recorded by Komodo in KMD transaction c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b (KMD block 4,749,596, December 21, 2025). Open it on any KMD explorer: the OP_RETURN holds that block hash, the height and "THC".

```
pip install plyvel base58
python3 verify_genesis.py --chainstate /path/to/copy/of/chainstate
```

It applies the published rules (1:1 balances, P2PK coins to the same key's address, the 7 rewards contract locks refunded to their owners, pool coins split pro rata to every holder, the payouts spread evenly over blocks 1 to 229) and compares the result with the chain. You should see MATCH three times.

## Check 2: check your own THC node

```
python3 verify_genesis.py --rpc http://127.0.0.1:36778 --user YOURUSER --password YOURPASS
```

## Fixed numbers

| Item | Value |
|---|---|
| Old chain snapshot block | 3,031,022 (last block notarized by Komodo in the copy used) |
| Genesis hash | 0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999 |
| Snapshot file sha256 | b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a |
| Total at launch | 273,345,514.07657541 THC |
| Addresses paid | 690,127 |
| Hard cap | 300,000,000 THC |

No vote, key or person can ever raise the 300M cap.

## Files

`build_snapshot.py` builds the snapshot. `parse_chainstate.py` reads the old Komodo chainstate. `locks.json` maps the 7 rewards contract locks to their owners. `rollback_3031030_to_3031022.json` undoes the bootstrap's last 8 blocks. `expected_coinbases.txt` lists the 229 txids the chain enforces. `verify_genesis.py` runs the checks.
