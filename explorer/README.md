# HempCoin (THC) Explorer

This is a small explorer that runs next to a THC node. It's Python with SQLite and needs no other packages. A $5 server handles it. A full index of the snapshot chain (690K addresses) takes about 30 seconds.

## Pages

| Page | What it shows |
|---|---|
| **Overview** | Supply against the 300M cap, the share of migrated coins claimed, addresses with a balance, blocks since the last mega and the last wildcard, the next block's type, the latest blocks and the latest jackpots. |
| **Swap** | Migrated coins and wallets, claimed and unclaimed (THC and wallets). The claimed share is broken down by wallet size. It counts the 2014 wallets untouched since 2019 that have woken up, and shows claims per day, the latest claims, where the returned pool coins came from, the lock refunds and the snapshot file hash. |
| **Network** | Height, average block time, share of coins staking, stakers in the last 24h, new coins in 24h and the yearly rate, days to the next halving, transactions, active and new addresses, top 10 and top 100 share, node peers and jackpot totals by type. |
| **Jackpots** | Every wildcard, mega and lucky block, with the winner and the amount paid. |
| **Rich list** | The top 100 addresses and their share of supply. |
| **Migration checker** | Enter an old R address to see its old balance, its bonus, its balance at launch and its balance now. It uses public addresses only. |
| **Search** | Block height, block hash, txid, T address or old R address. |

"Claimed" means coins from the migration have moved or staked. Importing a key doesn't touch the chain, so a holder who imported but hasn't moved or staked yet can't be seen.

## API

These endpoints are for listing sites and bots. Each returns JSON unless the table says otherwise.

| Endpoint | Returns |
|---|---|
| `/api/stats` | Chain stats |
| `/api/swap` | Migration stats |
| `/api/network` | Network stats |
| `/api/blocks` | Recent blocks |
| `/api/block/<h>` | One block |
| `/api/tx/<txid>` | One transaction |
| `/api/address/<addr>` | One address |
| `/api/check/<old R address>` | Migration checker result |
| `/api/richlist` | Top addresses |
| `/api/jackpots` | Jackpot blocks |
| `/api/search?q=` | Search result |
| `/api/supply/total` | Plain number, for CoinMarketCap and CoinGecko |
| `/api/supply/circulating` | Plain number, for CoinMarketCap and CoinGecko |

### How supply is counted

* **Total supply** is every coin ever minted: the snapshot carried over in blocks 1 to 229 plus every block reward
  since. Nothing is ever burned by the protocol, so this only grows. It can never pass 300,000,000. No vote, key or
  person can ever raise the 300M cap.
* **Circulating supply** is total supply minus old style coins that are frozen. Until old style coins freeze, the two
  numbers are the same.
* **When old style coins freeze.** At block 2,960,000 and never before January 1, 2030 (the backstop), or from the
  block after the canary coin is spent, whichever comes first. The explorer asks the node (`getquantumstatus`,
  `legacy_frozen`) rather than guessing.
* **What is left out after that.** Every unspent output on an address that is not a vault (thc1z, thc1r, thc1y,
  thc19). Those coins can move again only through the rescue path, into a vault, and they count as circulating again
  the moment they land there.
* Anyone with a node can check both numbers: `gettxoutsetinfo` for the total and the address type of each unspent
  output for the frozen part.

## Setup on Ubuntu

1. Run the THC node with the RPC enabled. Put these lines in `~/.hempcoin/hempcoin.conf`:

   ```
   server=1
   rpcuser=thc
   rpcpassword=<long random>
   rpcallowip=127.0.0.1
   txindex=1
   ```

   The explorer creates an empty watch only wallet called `explorer` in the node so it can read staking stats. That wallet holds no keys.

2. Copy this folder to the server along with these three files:
   - `genesis_balances.csv`, the migration checker data
   - `dormant_since_2019.txt`
   - `snapshot_summary.json`

3. Run two services, using systemd or screen:

   ```
   python3 indexer.py --db thc.db --rpc http://thc:<pass>@127.0.0.1:36778
   python3 server.py --db thc.db --rpc http://thc:<pass>@127.0.0.1:36778 --port 8080
   ```

4. Put nginx or Caddy in front of port 8080 for HTTPS, for example at explorer.hempcoin.org. Caddy handles HTTPS by itself with a single line: `explorer.hempcoin.org { reverse_proxy 127.0.0.1:8080 }`.

The indexer follows the chain tip every 5 seconds and rolls back on its own if the chain reorganizes.
