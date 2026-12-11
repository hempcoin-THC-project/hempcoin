# HempCoin (THC) MCP server

Lets AI agents read the THC chain: balances, blocks, transactions, jackpots, quantum vaults, wake ups and migration stats. Sending is off unless you run your own node and turn it on.

One file, no dependencies, Python 3.9 or newer.

## Claude Desktop

Add this to `claude_desktop_config.json` and restart Claude:

```json
{"mcpServers": {"hempcoin": {"command": "python3", "args": ["/full/path/to/thc_mcp_server.py"]}}}
```

Then ask things like "how much THC is in quantum vaults", "check my old address R...", or "who won the last mega block".

## Tools

thc_chain_stats, thc_network, thc_get_balance, thc_check_migration, thc_get_transaction, thc_get_block, thc_jackpots, thc_quantum_vaults, thc_wakeups, thc_swap_stats, thc_supply, thc_send.

## Letting an agent send THC

Only do this with a separate wallet holding small amounts.

```
THC_RPC_URL=http://127.0.0.1:36778/wallet/agent
THC_RPC_USER=youruser
THC_RPC_PASS=yourpass
THC_ALLOW_SEND=1
THC_MAX_SEND=25
```

Each send is capped by THC_MAX_SEND, and your AI app still asks you before every tool call that can spend. The server never handles private keys or seeds.

## Settings

THC_EXPLORER points at the explorer API (default https://explorer.hempcoin.org).

## Paying websites with x402 (version 1.1)

`thc_pay_url` fetches a page. If the site answers HTTP 402 Payment Required with an x402 offer in THC
(`"network":"thc"`, `"scheme":"exact"`), the agent pays it and fetches the page again. The agent signs the
payment but the site broadcasts it, so nothing leaves unless the site accepts it.

Paying is off unless you set all of these:

| Setting | Meaning |
|---|---|
| `THC_ALLOW_SEND=1` | turn paying on |
| `THC_X402_SITES` | the only sites it may pay, comma separated |
| `THC_MAX_SEND` | most THC for one payment (default 100) |
| `THC_DAILY_MAX` | most THC in 24 hours, sends and x402 together (default 500) |

Point `THC_RPC_URL` at a separate wallet that holds only pocket money, e.g. `http://127.0.0.1:36778/wallet/agent`.
`thc_spending` shows the limits and every payment, which are also kept in `~/.thc_agent_ledger.json`.

## Selling with x402

`thc_x402.py` is a small kit for sites and APIs that want to accept THC from agents. `check_payment()` decodes
the payment, checks it pays your address at least the price, asks your node whether it would accept it, refuses
a payment that was used before, then broadcasts it. Run the file for a demo shop on port 8402.
