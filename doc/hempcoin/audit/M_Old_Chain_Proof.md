# Appendix M. Proof of the old chain at the snapshot

Part of the HempCoin (THC) chain audit, December 18, 2026. How anyone can check that the new chain's opening balances
are exactly the balances on the old Komodo era THC chain at its final block, what has been proven so far, and the
outside link still being added.

## M.1 What is claimed

The 229 opening blocks of the new chain pay out exactly the coins that existed on the old Komodo THC chain at its
final block, 3,296,715 (January 2, 2026). Every address is carried over one to one. Nothing was added, dropped or
changed, except that the coins in the old pool wallets were spread across every other carried over address in
proportion to its balance (Appendix A).

## M.2 What has been proven

| Check | Result |
|---|---|
| Total of all coins on the old chain at block 3,296,715 | 274,142,817.77391741 THC (27,414,281,777,391,741 satoshis) |
| Total of all opening balances on the new chain | 274,142,817.77391741 THC, the same to the satoshi |
| Carried over addresses | 1,027,968, in 229 snapshot blocks |
| Snapshot file fingerprint (SHA256) | 02019b93fd398915de507404999785fbfb442498ff3e232cc83af978f72ff201, the same value the chain's code is built from |
| Opening block payouts | 229 of 229 transaction ids match the ones every node enforces |
| Outputs that could not be carried over | 0 |
| Rewards contract locks | 7, all refunded to their owners (3,700,010 THC) |
| Pool spread | 72,111,723.69 THC spread across 202,031,094.08 THC of ordinary balances, a factor of 1.3569337879 |

**How it was checked.** The published Verify Genesis kit (tools/verify-genesis/verify_genesis.py) reads the old
chain's coin database directly, rebuilds every opening payout from it, and compares the result with what the new
chain enforces. A change to any balance on any address changes a transaction id, so a match on all 229 blocks means
every balance matches.

**Runs.**

| Date | Check | Result |
|---|---|---|
| December 12, 2026 | Rebuild from the old chain's coin database | PASS: fingerprint, total and 229 of 229 payouts match |
| December 12, 2026 | Read blocks 1 to 229 from a running new chain node and compare | PASS: 229 of 229 |
| December 18, 2026 | Rebuild again from a pinned copy of the old coin database (117,360,953 bytes; fingerprint of all its files 0f7d06dbbc317e90d6042c42616bb1c3d3593886a462a15a6d0c1b914f3f532a) | PASS: fingerprint, total and 229 of 229 payouts match |

## M.3 The largest wallet and why it is spread

The largest single balance on the old chain, 55,816,211.39 THC, sat in the wallet of Bittrex, the exchange where THC
traded from March 2014. Bittrex has since wound down, and according to the project's records the wallet has not moved since. Rather than carry over one
address holding about 20% of all THC with no owner anyone can identify or reach, the project spreads those coins
across every carried over address in proportion to its balance, together with the old rewards pool, reserve wallet
and contract balances. Bittrex's estates were notified in writing on December 17, 2026, with replies requested by
January 8, 2027, before mainnet starts (Appendix J.10).

## M.4 How to check it yourself

1. Get the old chain's coin database at block 3,296,715: sync any old Komodo THC node to that block and copy its
   chainstate folder with the node stopped, or use a copy you trust.
2. Install the kit's requirements: pip install plyvel base58.
3. Run: python3 verify_genesis.py --chainstate /path/to/old/THC/chainstate
4. Confirm the three MATCH lines (snapshot fingerprint, total, 229 payouts) and the fingerprint above.
5. Optional: run the same kit with --rpc against any new chain node to compare blocks 1 to 229 there.

The kit, the expected payouts (expected_coinbases.txt) and the snapshot file's fingerprint are all public in the
repository.

## M.5 Still being added: the outside link

The checks above prove the new chain matches a copy of the old chain's coin database. They do not, on their own,
prove that copy is the real old chain, because the database is read directly, not through the old network. The
outside link comes from Komodo: the old THC chain was protected by Komodo's notary nodes, which wrote THC block hashes
into the KMD chain, which Komodo in turn notarizes into Bitcoin. Neither the project nor anyone else can change those
records.

To be published here:

* The old chain's final block hash at 3,296,715, and the old node's own count of all coins at that block
  (gettxoutsetinfo and coinsupply), which should equal the total above.
* The last KMD notarization of the THC chain: the KMD transaction id, the THC block height and hash it records, and
  that the final block descends from it.

Finding P-6 tracks this until it is published.

## M.6 Why trackers show a different total

CoinMarketCap lists a total supply of about 267.6M THC for the old chain, about 6.5M below the old chain's own total
at its final block. The old chain kept paying staking and lock rewards until it stopped, so the likely cause is a
tracker figure that was not updated before the chain stopped. The old node's supply count at earlier heights will
confirm when the supply passed 267.6M. Until then this is tracked as finding P-7, and the migration notice to the
trackers (Appendix L.3) gives the final total.
