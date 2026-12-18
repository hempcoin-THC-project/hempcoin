# Appendix L. Platform readiness and the audit plan after launch

Part of the HempCoin (THC) chain audit, December 18, 2026. What exchanges, wallets, trackers, custodians, analytics
firms and app platforms each check, where this audit answers them, what is still open, and the checks that can only
be done once mainnet is live. Most of the chain was audited before launch; this appendix is the plan for the rest.

## L.1 Who checks what

| Platform | What they check | Where it is answered | Status |
|---|---|---|---|
| Large exchanges (security and listing teams) | Supply cap, emission, genesis, attacks, review, fuzzing, deposits, node needs, release integrity | Sections 1 to 12, Appendices A, D, E, F, G, I, K | Done before launch; mainnet numbers after launch (L.6) |
| Large exchanges (legal and compliance) | Securities classification, sales history, team, sanctions, traceability | Appendices C and J, L.5 | Done; findings J-1 to J-5 open |
| Large exchanges (outside review) | A report from an outside audit firm | Not yet. Self audited, every check reproducible, live bug bounty | OPEN (P-1) |
| CoinMarketCap and CoinGecko | Supply links, explorer, migration notice, dates | Appendix K, L.3 | Kit ready; notice to send before launch (P-2) |
| Software and hardware wallets | Coin type, address formats, signing spec, test vectors | Appendix D, L.4 | Coin type 113 registered; address prefix not yet registered (P-3) |
| Custodians | Signing without the node wallet, cold storage, key handling | Appendix D, section 10 | Spec and test vectors done; no custodian supports post quantum signing yet (P-4) |
| Analytics firms (Chainalysis, Elliptic, TRM Labs) | Public ledger, address formats, snapshot mapping | Appendix C | Ready; outreach not yet made |
| Independent explorers and node runners | A second view of the chain the project does not run | L.5 | One explorer today (P-5) |
| App stores, banks, payment platforms | Gambling words, drug references, money transmission | Appendix J.5, J.6, J.8 | Website wording fixes pending (J-2, J-3) |

## L.2 Cost of attack (model before launch)

Proof of stake security depends on how much THC is staking. To take over block making, an attacker needs more
staking weight than all honest stakers together, and every coin used must first be claimed into a vault on chain,
where anyone can see it, and wait 500 blocks before it can stake.

| Share of supply staking honestly | THC an attacker needs to stake (more than) |
|---|---|
| 5% | 13.7M |
| 10% | 27.4M |
| 25% | 68.5M |
| 50% | 137.1M |

Limits that hold whatever the attacker holds:

* No chain switch deeper than 2,000 blocks (about 17.8 hours) is ever accepted, so finished history cannot be
  rewritten (section 6).
* Long range rewrites from old keys are refused (section 6).
* A majority staker can delay or leave out transactions and steer which blocks it wins. It cannot create coins, pass
  the 300M cap, or spend anyone else's coins.

What this means at launch: the largest 100 addresses hold 58% of supply (Appendix A), so if only a small share of
supply stakes, a few large holders staking together could hold most of the weight. That is why mainnet needs
independent launch stakers (finding N-1), and why staking participation and the cost of attack are measured with
real numbers in the first 30 days (L.6).

## L.3 Kit for CoinMarketCap and CoinGecko

Send at least 14 days before launch, with the launch date announcement:

1. **Migration notice:** THC moved from its Komodo asset chain (last notarized by Komodo on January 7, 2026; the snapshot is block 3,031,022, a block Komodo notarized) to its
   own layer 1. Every address is carried over one to one. Total supply at launch is 273,345,514.07657541 THC;
   balances of ordinary addresses grow about 1.355 times because the old pool wallets are spread across them
   (Appendix A).
2. **Launch date and time,** and the block at which rewards start (730).
3. **New links:** explorer.hempcoin.org, explorer.hempcoin.org/api/supply/total and
   explorer.hempcoin.org/api/supply/circulating, the repository, the whitepaper and this audit.
4. **Maximum supply:** 300,000,000. No vote, key or person can ever raise the 300M cap.
5. **Wrapped THC:** the contract addresses on Base and Solana, listed separately, only once the bridge is open.
6. **After launch:** confirm the supply links return the right numbers and ask both sites to switch the explorer.

## L.4 Wallet registries and hardware wallets

| Item | Status |
|---|---|
| SLIP-0044 coin type | 113, registered to THC (Hempcoin) |
| SLIP-0173 address prefixes thc (mainnet), tthc (testnet), qcrt (regtest) | Not registered. No other coin uses thc. Register with a short pull request to the SatoshiLabs registry |
| Address formats and signing | Fully specified with test vectors (Appendix D) |
| Hardware wallets (Ledger, Trezor) | Can not sign post quantum vault payments today. Old style addresses use the usual elliptic curve keys until they are retired (Appendix A.4). A hardware wallet app is on the roadmap |
| Software wallets | The HempCoin wallet supports every address type. Other wallets need ML-DSA-44 (FIPS 204) signing for thc1z vaults |

## L.5 Explorers and people

* **A second explorer.** The project runs explorer.hempcoin.org. Its source is in the repository (explorer/), so
  anyone can run their own. Anyone with a node can also check supply and balances directly (gettxoutsetinfo,
  getblock). Goal before launch: at least one explorer run by someone outside the project.
* **Who runs the project.** HempCoin is led by its founder, Tim Renzetti. Contacts: info@hempcoin.org, the security
  contact in hempcoin.org/.well-known/security.txt, and the bug bounty page. There is no legal entity today
  (Appendix J.10). Exchanges that need identity checks on the team get them directly and privately, not on this page.

## L.6 Audit plan after launch

Most of the chain was audited before launch. These checks need the live mainnet and will be published here.

| When | What gets checked | Published as |
|---|---|---|
| Before launch | Final build: full test suite rerun, full fuzzing run, cross platform sync, checksums, launch rehearsal | Update to sections 8, 9 and 12 |
| Launch day | Genesis: blocks 1 to 229 match the committed txids; supply at block 729 equals the snapshot (273,345,514.07657541 THC). Bootstrap fairness: every claim in blocks 230 to 729 against the memory pool (launch procedure) | Launch report |
| First 7 days | Block times, rescue blocks, chain tips and reorg depth, staking participation, how many addresses make blocks, supply against the schedule | Weekly update |
| First 30 days | Everything above, plus: share of coins and addresses claimed, harvest block counts against their odds, cost of attack with the real staking share (L.2), node count and versions, a real exchange style deposit and withdrawal test, coinstatsindex on mainnet | First 30 days of mainnet report |
| Every new build | Full test suite and fuzzing on the release, release checksums, inherited security advisories | Sections 9 and F |
| Every 3 months | Bitcoin Core and Qtum advisories, library updates, outside scans of servers and websites, supply check against the rules, decentralization numbers | Quarterly update |
| Block 1,480,000 (about 18 months) | Phase A: no new old style outputs. Checked on testnet first | Upgrade report |
| Never before January 1, 2037 | Backstop freeze at block 9,860,000; circulating supply leaves frozen coins out (K-1). The canary coin is watched all along | Upgrade report |
| January 8, 2027 | Replies from the Bittrex estates to the December 17 notice (J-1) | Update to Appendix J.10 |

## L.7 Open before mainnet

| Item | Finding |
|---|---|
| Independent launch stakers and published block share | N-1 |
| Bitcoin Core 30.4 and 30.5 patches | S-3 |
| Release branch protection | G-1 |
| Newer expat and FreeType in the Linux wallet | G-4 |
| Security headers on the explorer and play servers | W-1 |
| Website wording, payment pitch, terms and privacy | J-2, J-3, J-5 |
| Bridge fee burn and operator review | J-4 |
| Circulating supply after the freeze | K-1 |
| Outside review, tracker kit, address prefix registration, hardware wallets, a second explorer | P-1 to P-5 |

## L.8 Keeping this audit current

* Sources: doc/hempcoin/audit/ in the repository (the report and Appendices A to L).
* Every finding has its own ID, used once. Prefixes in use: H, A, M, L, I, X (code review), S (inherited advisories),
  N (network), G (supply chain), W (websites), J (legal), K (listing data), P (platform readiness).
* Nothing is removed from this page. Fixed findings stay, marked fixed, with the date.
