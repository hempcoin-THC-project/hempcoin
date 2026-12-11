# HempCoin (THC): start here

Read this first if you are an AI or a developer taking over work on HempCoin. It says where everything lives, how to change it, and the rules. Owner: Tim Renzetti (tim@hempcoin.org). Last updated December 11, 2026, 4:40 pm Central. Where this file and an older doc disagree, this file wins. The long handoff doc (HempCoin_THC_Handoff_Dec2026.md) is history: its testnet and GitHub sections are out of date.

## 1. What this is

HempCoin (THC) has been around since 2013 and fair launched in 2014. It is upgrading from its old Komodo asset chain to its own post quantum layer 1, called the "Quantum Harvest" upgrade. The stages are Sprout (devnet, done), Seedling (public testnet, live since December 11, 2026) and Harvest (mainnet, after an outside audit).

The node is a fork of Qtum 30.3, which is built on Bitcoin Core 30. Every Komodo era balance is carried over at launch (274,142,817.77 THC to 1,027,968 addresses). The cap is 300M. Post quantum vault addresses (NIST FIPS 204 and 205) work from block 0.

## 2. Where everything lives

| Thing | Where |
|---|---|
| Node, wallet and Qt code | github.com/hempcoin-THC-project/hempcoin, branch **claude/seedling** (src/). This branch is the source of truth for everything. Original 2014 code: github.com/hempcoin-project/THC (old org, read only). |
| Release builds | GitHub Actions workflow "HempCoin release builds" (.github/workflows/hempcoin-release.yml). It runs on a push to claude/seedling and publishes a new release tagged seedling-build-N, marked latest (Windows, Mac, Linux, SHA256SUMS.txt). The website links to releases/latest/download/ so it always serves the newest build. Old tags are never reused. Changes only in contrib, explorer, website, doc or .md files do not trigger it. |
| Website and whitepaper source | website/ in the same repo. See website/README.md for how to build and upload. |
| Explorer and faucet | explorer/ in the repo. Runs on the explorer droplet as services thc-web and thc-indexer. |
| Testnet tools | contrib/seedling/: install.sh (roles seed, explorer, node; pulls the latest release), stake_setup.sh, launch scripts, selftest.sh (end to end test), practice_keys.json, the snapshot file, make_seedling_snapshot.py, and launcher/ (source of Start HempCoin Testnet.exe, built into the Windows zip). |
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
* **hempchain.com:** registered at ResellerClub (panel resellerclub.webpropanel.com, order 111537119, expires April 20, 2027). Its name servers point at dns1/dns2.namecheaphosting.com, but the zone lives in a different, apparently dead Namecheap hosting account (A record 193.163.203.36, which does not answer). Proposed fix, waiting on the owner's yes: switch the name servers to ResellerClub DNS and add A records @ and www to 104.236.11.248, then add hempchain.com to the explorer's HTTPS certificate. Any @hempchain.com email would stop.
* **Email for the game:** Resend, domain hempcoin.org verified. The key is on the play droplet in /opt/budempire/.env. Never print it.
* **Game admin key:** in /opt/budempire/.env on the play droplet. Do not put it in any doc or repo.

## 3b. How work gets done (tools that work)

* **Browser:** Claude in Chrome, in the owner's Chrome. He signs in to DigitalOcean, Namecheap, ResellerClub and GitHub himself.
* **Servers:** type commands into the DigitalOcean web console tab and read the page text back. Wait for long commands.
* **Moving a file to a server:** upload it to the hempcoin.org folder in cPanel under a random name (file upload limit is about 3.8 MB per upload, so split bigger files), curl it from the droplet, check the SHA256, then delete it from cPanel.
* **Website upload:** zip the changed files, upload the zip in cPanel File Manager (tick Overwrite), then extract and delete it with the cPanel API2 call `Fileman::fileop` (op=extract, then op=unlink) using the cpsess token from the cPanel address bar.
* **GitHub:** a Claude session can push only to branches named claude/... It cannot create tags or releases. Releases are made by the GitHub workflow.
* **Builds:** pushing src/ or the workflow to claude/seedling starts a build of all three wallets, about 45 to 60 minutes. Add [skip ci] to the commit message for changes that need no build.

## 4. Seedling testnet facts

* P2P 36877, RPC 36878, data folder "seedling". Addresses start with tthc1 (vaults tthc1z) or t.
* Genesis 00002aa64c2365705c67077ff5475f5f50453d112ed1e378ca3324b6d5254f0e.
* Blocks 1 and 2 are the test snapshot: a 60M launch key and 20 published practice keys of 10,000 each. Blocks 3 to 502 are proof of work. Staking runs from 503, with 32 second blocks.
* Stakers are seed1, seed2 and seed3, using vault seed files in /home/thc/.hempcoin/vaultseeds. The faucet gives 100 test THC once a day per address.
* Health check: `curl -fsSL https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/seedling/contrib/seedling/selftest.sh | bash` as root on any node. 18 checks should pass. raw.githubusercontent caches for about 5 minutes, so use a commit URL right after a push.
* The testnet launch key is private and is not in the repo. The launch wallet was deleted after launch.
* All four servers run the header fix build (December 11, sha256 of the tarball ca7916f19789ae296e095cfa8f2a10f87d99537dc5f5bb2e5806b0bedf6fb153). The previous binary is kept as /root/hempcoind.old.
* First outside wallet: the owner's Windows wallet synced on December 11 after the header fix.

## 5. Mainnet facts (fixed in code)

* P2P 36777, RPC 36778. Genesis 0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999.
* The snapshot is Komodo block 3,296,715, January 2, 2026. Snapshot file SHA256 02019b93fd398915de507404999785fbfb442498ff3e232cc83af978f72ff201.
* Blocks 1 to 229 pay the snapshot. Block 729 is the last proof of work block and holds the quantum canary. Rewards start at 730: 0.9 THC a block plus lucky, wildcard and mega blocks, halving every 8 years.
* Phase A at block 1,480,000 (about 18 months): no new old style outputs. Backstop freeze of old style coins at block 9,860,000 (about 10 years), or right away if the canary is ever spent.
* The pool split: about 72.11M THC from the old Bittrex exchange wallet and other reserve wallets is split across every holder, about 1.357x each.
* Consensus fix of December 10: snapshot coins are spendable at once (IsThcSnapshotHeight). This must be in the outside audit scope.

## 5b. Changes on December 11 (all on claude/seedling)

* **Header sync fix (important for mainnet too).** With 32 second blocks the DGP block size is 500 KB, which capped P2P messages at 2 MB. 1,000 headers with vault signatures came to 2.04 MB and more, so new nodes stayed at block 0. Now the message limit never drops below 8 MB, servers send at most 400 headers per message, and a batch of 400 or more means more may follow (src/net_processing.h MAX_HEADERS_TO_SEND, src/consensus/consensus.cpp). Must be in the audit scope.
* **Wallet made easy.** THC Tools opens with Start Here: Move Into My Vault (sendall of every coin not in a vault, into a new vault of the wallet), Start Staking (optionally on wallet open), Back Up Wallet, and a What is a vault? page. IN YOUR VAULT card. A banner on My wallet shows what is not protected. Receive gives a vault address by default. Transaction links open explorer.hempcoin.org. Testnet aware text. Leftover qtum wording replaced.
* **Windows zip** includes Start HempCoin Testnet.exe (starts hempcoin-qt.exe with -testnet). Release binaries are stripped.
* **Release process changed.** Recreating the release tag seedling-v0.1.0 was refused (HTTP 403) and left the downloads empty. Each build now makes its own release seedling-build-N marked latest, and hempcoin.org links to releases/latest/download/HempCoin-win64.zip (and macos, linux, SHA256SUMS.txt). Check after each build that the latest release has all four files.
* **Website.** Wallets page has a download box at the top. Testnet page has the Windows launcher step and a Protect and stake section. Phone number removed. Bittrex named respectfully (owner's decision). Since 2013 everywhere. GitHub badges for the new and the original repo. The January 2018 CoinMarketCap screenshot is back in a small From the Archive section. Short Play link in the top bar.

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

## 7. Open items (December 11, 2026, evening)

1. **Check the first build under the new release process** (run 48888455268, started 4:20 pm Central). The latest release must have HempCoin-win64.zip, HempCoin-macos.tar.gz, HempCoin-linux64.tar.gz and SHA256SUMS.txt, and https://github.com/hempcoin-THC-project/hempcoin/releases/latest/download/HempCoin-win64.zip must download. Until it publishes, the website download buttons fail. If the publish job fails, read its log; the macOS job uploads after publish.
2. hempchain.com DNS (see section 3), waiting on the owner's yes.
3. Owner decisions:
   * Phase A: keep 18 months, shorten to 3 to 6 months, or vault only from launch.
   * Backstop calendar floor: proposed January 1, 2037.
4. Code signing certificate for Windows and Mac, so SmartScreen stops blocking the wallet. Until then, users click More info, then Run anyway.
5. Outside security audit (Quarkslab first choice) and a bug bounty before mainnet. Scope must include the snapshot maturity fix and the header sync fix.
6. Update the GitHub link on CoinMarketCap and CoinGecko.
7. Attorney: the Bittrex pool split wording (now public), the game's terms and privacy, GPL questions.
8. Bridge: pick the 3 pause signers and the cosigner operator.
9. HempTRAC (farm records platform) is designed but not deployed. The name may change to Tracetor.
10. Optional: crop the pot stocks ad out of the 2018 screenshot (asked, no answer yet). Add the Bud Empire code to GitHub (asked, no answer yet).

## 8. How to verify after any change

* Node code: build, then run test/functional THC suites (215 checks), then push and let the workflow build.
* Testnet: run contrib/seedling/selftest.sh on a node.
* Website: run linkcheck.py (0 bad). After upload, load the live pages and check the changed text.
* Whitepaper: every number must match the code (chainparams.cpp) and the handoff doc.

## 9. Taking over in a new chat

* Start the new chat inside the claude.ai Project "HempCoin THC". The project docs and the memory come along; the old chat's private workspace does not.
* Clone the code fresh: `git clone -b claude/seedling https://github.com/hempcoin-THC-project/hempcoin`. Everything needed to rebuild the website, the whitepaper and the wallets is in it.
* For work on the owner's own computer, the chat must be opened in the Claude desktop app with a folder added (+ menu, Add folder). For websites, use Claude in Chrome. Read START_HERE first, then the open items.
