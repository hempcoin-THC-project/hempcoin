# HempCoin (THC): start here

Read this first if you are an AI or a developer taking over work on HempCoin. It says where everything lives, how to change it, and the rules. Owner: Tim Renzetti (tim@hempcoin.org). Last updated December 11, 2026.

## 1. What this is

HempCoin (THC) has been around since 2013 and fair launched in 2014. It is upgrading from its old Komodo asset chain to its own post quantum layer 1, called the "Quantum Harvest" upgrade. The stages are Sprout (devnet, done), Seedling (public testnet, live since December 11, 2026) and Harvest (mainnet, after an outside audit).

The node is a fork of Qtum 30.3, which is built on Bitcoin Core 30. Every Komodo era balance is carried over at launch (274,142,817.77 THC to 1,027,968 addresses). The cap is 300M. Post quantum vault addresses (NIST FIPS 204 and 205) work from block 0.

## 2. Where everything lives

| Thing | Where |
|---|---|
| Node, wallet and Qt code | github.com/hempcoin-THC-project/hempcoin, branch **claude/seedling** (src/). Original 2014 code: github.com/hempcoin-project/THC (old org, read only). |
| Release builds | GitHub Actions workflow "HempCoin release builds" (.github/workflows/hempcoin-release.yml). It runs on a push to claude/seedling and publishes a new release tagged seedling-build-N, marked latest (Windows, Mac, Linux, SHA256SUMS.txt). The website links to releases/latest/download/ so it always serves the newest build. Old tags are never reused. Changes only in contrib, explorer, website, doc or .md files do not trigger it. |
| Website and whitepaper source | website/ in the same repo. See website/README.md for how to build and upload. |
| Explorer and faucet | explorer/ in the repo. Runs on the explorer droplet as services thc-web and thc-indexer. |
| Testnet tools | contrib/seedling/: install.sh (roles seed, explorer, node), stake_setup.sh, launch scripts, selftest.sh (end to end test), practice_keys.json, the snapshot file. |
| AI agent server | agents/ in the repo. |
| Base bridge (planned) | bridge/base/ in the repo. |
| Detailed history and decisions | claude.ai Project "HempCoin THC" docs: HempCoin_THC_Handoff_Dec2026.md (full technical handoff and rules), Seedling_Testnet_Progress.md (testnet log), THC_Base_Bridge_* (bridge), Bud_Empire_* (game). |

## 3. Servers and accounts

The owner signs in to every account himself. Never ask for or type his passwords. Work through his signed in browser session.

| Server | IP | DigitalOcean id | Role |
|---|---|---|---|
| seed1 | 138.197.114.188 | 628647802 | Seed node and staker (NYC3) |
| seed2 | 134.209.82.74 | 628648024 | Seed node and staker (AMS3) |
| seed3 | 167.71.194.168 | 628647624 | Seed node and staker (SGP1) |
| explorer | 104.236.11.248 | 628648616 | https://explorer.hempcoin.org, faucet wallet "faucet" |
| play | 157.245.112.172 | 628648402 | https://play.hempcoin.org, Bud Empire game in /opt/budempire |

* **Droplet shell:** use the browser console at cloud.digitalocean.com/droplets/ID/terminal/ui/. On each node `thc` is the CLI, for example `thc getblockchaininfo`. Data is in /home/thc/.hempcoin/seedling.
* **Website hosting:** Namecheap shared hosting cPanel, server premium220.web-hosting.com, folder /home/webtkmtw/hempcoin.org. DNS for hempcoin.org is in the same cPanel Zone Editor, not in Namecheap Advanced DNS.
* **hempchain.com:** registered through a reseller (PDR). It still needs A records for @ and www pointing to 104.236.11.248. The owner has to do this or sign in.
* **Email for the game:** Resend, domain hempcoin.org verified. The key is on the play droplet in /opt/budempire/.env. Never print it.
* **Game admin key:** in /opt/budempire/.env on the play droplet. Do not put it in any doc or repo.

## 4. Seedling testnet facts

* P2P 36877, RPC 36878, data folder "seedling". Addresses start with tthc1 (vaults tthc1z) or t.
* Genesis 00002aa64c2365705c67077ff5475f5f50453d112ed1e378ca3324b6d5254f0e.
* Blocks 1 and 2 are the test snapshot: a 60M launch key and 20 published practice keys of 10,000 each. Blocks 3 to 502 are proof of work. Staking runs from 503, with 32 second blocks.
* Stakers are seed1, seed2 and seed3, using vault seed files in /home/thc/.hempcoin/vaultseeds. The faucet gives 100 test THC once a day per address.
* Health check: `curl -fsSL https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/seedling/contrib/seedling/selftest.sh | bash` as root on any node. 18 checks should pass. raw.githubusercontent caches for about 5 minutes, so use a commit URL right after a push.
* The testnet launch key is private and is not in the repo. The launch wallet was deleted after launch.

## 5. Mainnet facts (fixed in code)

* P2P 36777, RPC 36778. Genesis 0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999.
* The snapshot is Komodo block 3,296,715, January 2, 2026. Snapshot file SHA256 02019b93fd398915de507404999785fbfb442498ff3e232cc83af978f72ff201.
* Blocks 1 to 229 pay the snapshot. Block 729 is the last proof of work block and holds the quantum canary. Rewards start at 730: 0.9 THC a block plus lucky, wildcard and mega blocks, halving every 8 years.
* Phase A at block 1,480,000 (about 18 months): no new old style outputs. Backstop freeze of old style coins at block 9,860,000 (about 10 years), or right away if the canary is ever spent.
* The pool split: about 72.11M THC from the old Bittrex exchange wallet and other reserve wallets is split across every holder, about 1.357x each.
* Consensus fix of December 10: snapshot coins are spendable at once (IsThcSnapshotHeight). This must be in the outside audit scope.

## 6. Rules (always)

Writing:
* No em dashes and no hyphens in prose. Keep it short and plain.
* Never say "quantum proof". Never call dormant coins "burnt". Say "upgrade", never "relaunch".
* The cap line is exactly: "No vote, key or person can ever raise the 300M cap."
* Only claim "first" after checking it.
* No price or returns talk in public copy. Do not disclose the owner's holdings or name key holders. No wash trading.
* Bittrex may be named, respectfully, as THC's home exchange since 2014 and the source of the pool split (owner's decision, December 11). An attorney review of the split is still pending.
* Use "since 2013" in titles and branding.

Security:
* Never type, print, store or upload private keys, WIF keys, seed words, passwords or API keys. The owner pastes them himself into a prompt on his screen.
* Never ask for wallet.dat files with real coins or the owner's private SSH key.
* Purchases and billing need the owner's OK.
* RPC passwords on servers are random and local only.

## 7. Open items (December 11, 2026)

1. Qt wallet fixes:
   * THC Tools shows mainnet text (block 730, thc1) on testnet.
   * Receive should default to a vault address.
   * "qtum" strings remain in the sync dialog.
   * Strip the binaries in the workflow (the Linux tarball is 458 MB).
   After these, rebuild.
2. hempchain.com DNS at the reseller.
3. Owner decisions:
   * Phase A: keep 18 months, shorten to 3 to 6 months, or vault only from launch.
   * Backstop calendar floor: proposed January 1, 2037.
4. Outside security audit and bug bounty before mainnet.
5. Update the GitHub link on CoinMarketCap and CoinGecko.
6. The game's terms and privacy need an attorney.
7. HempTRAC (farm records platform) is designed but not deployed. The name may change to Tracetor.

## 8. How to verify after any change

* Node code: build, then run test/functional THC suites (215 checks), then push and let the workflow build.
* Testnet: run contrib/seedling/selftest.sh on a node.
* Website: run linkcheck.py (0 bad). After upload, load the live pages and check the changed text.
* Whitepaper: every number must match the code (chainparams.cpp) and the handoff doc.
