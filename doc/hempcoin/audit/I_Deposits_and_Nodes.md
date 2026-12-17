# Appendix I. Deposit safety and running a node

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
