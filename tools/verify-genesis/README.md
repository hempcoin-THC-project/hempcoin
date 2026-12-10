# Verify the THC genesis yourself

HempCoin's new chain starts with 229 snapshot blocks that pay every holder of the old chain. Nobody has to take our word for any of it. These files let anyone rebuild every payout from the old chain and prove the new chain pays exactly that.

## What the chain enforces

Blocks 1 to 229 may contain only a coinbase, and each coinbase txid must equal a value hardcoded in the node. A txid is a hash of every output in the block, so changing one balance by one satoshi changes the txid and every node rejects the block. The expected txids are in `expected_coinbases.txt`.

## Check 1: rebuild from the old chain

You need a copy of the `chainstate` folder from any old Komodo THC node synced to the final block 3,296,715. Stop the old node before copying.

```
pip install plyvel base58
python3 verify_genesis.py --chainstate /path/to/copy/of/chainstate
```

It applies the published rules (1:1 balances, P2PK coins to the same key's address, the 7 rewards contract locks refunded to their owners, pool coins split pro rata to every holder) and compares the result with the chain. You should see MATCH three times.

## Check 2: check your own THC node

```
python3 verify_genesis.py --rpc http://127.0.0.1:36778 --user YOURUSER --password YOURPASS
```

## Fixed numbers

| Item | Value |
|---|---|
| Old chain final block | 3,296,715 |
| Genesis hash | 0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999 |
| Snapshot file sha256 | 02019b93fd398915de507404999785fbfb442498ff3e232cc83af978f72ff201 |
| Total at launch | 274,142,817.77391741 THC |
| Addresses paid | 1,027,968 |
| Hard cap | 300,000,000 THC |

No vote, key or person can ever raise the 300M cap.

## Files

`build_snapshot.py` builds the snapshot. `parse_chainstate.py` reads the old Komodo chainstate. `locks.json` maps the 7 rewards contract locks to their owners. `expected_coinbases.txt` lists the 229 txids the chain enforces. `verify_genesis.py` runs the checks.
