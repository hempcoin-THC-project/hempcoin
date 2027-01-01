# HempCoin (THC) chain audit, December 2026

Status: published December 17, 2026, updated as work continues. One time checks are final. Checks tied to a specific build (test suites, fuzzing, cross platform, release files) will be rerun on the final mainnet build and this report updated with those numbers. The genesis rebuild from the old chain is done and matched to the satoshi (December 12).
Scope: the HempCoin node (fork of Qtum 30.3, which is based on Bitcoin Core 30), Seedling testnet build 17, plus the fixes made during this audit. Those fixes shipped in build 18 (December 16, 2026); build 19 (the same day) changed only the wallet.
What this is: an in house technical audit with machine checks, math proofs, attack tests, fuzzing and an independent code review by a separate AI agent that had not written or seen the code. HempCoin is self audited: every check is published so anyone can run it again.
Every check has its script and raw output in the audit folder, so anyone can run it again.

## Exchange listing checklist

| # | Item an exchange checks | Result |
|---|---|---|
| 1 | Maximum supply is enforced by code | PASS. Proved for every block (Z3, 64 bit arithmetic). No vote, key or person can ever raise the 300M cap. |
| 2 | Emission schedule is public and matches the code | PASS. 0.9 THC per block, halving every 7,884,000 blocks (8 years), jackpots with hard caps. Final supply 298.77M at the jackpot odds, never above 300M. |
| 3 | Genesis and premine are disclosed and verifiable | PASS for the node side: 229 snapshot blocks, total 273,345,514.07657541 THC, txids committed in code and in the public Verify Genesis Kit. Full rebuild from the old chain: DONE December 18 for the snapshot at block 3,031,022, a block Komodo itself notarized; every payout and the total matched to the satoshi (appendix M). |
| 4 | No admin keys or governance that can change the rules | PASS. Inherited Qtum governance contracts sit in the genesis state and anyone could claim them, but HempCoin mainnet and testnet never read them. Block size and gas rules are fixed in code (proof below). |
| 5 | Replay protection against the old chain and other forks | PASS. Every coin lives in new snapshot outputs with new txids, so no old chain or Qtum transaction can be valid here, and the reverse. Own network magic, ports and address prefixes. Komodo notarized the old chain for the last time on January 7, 2026. |
| 6 | Deposit safety and confirmations | PASS. Recommended 60 confirmations (about 32 minutes). No chain switch deeper than 2,000 blocks (17.8 hours) is ever accepted. |
| 7 | Transaction id malleability | PASS. Vault spends carry their signatures in the witness, so the txid can not be changed by re-encoding a signature. |
| 8 | Standard wallet RPC for deposits and withdrawals | PASS, 11 of 11: address checks, deposits to vault and ordinary addresses, listsinceblock, gettransaction, sendmany, fee from amount, block decoding, reorg handling, walletnotify and blocknotify. |
| 9 | Consensus attacks (51%, long range, timestamps, grinding) | PASS. Long range rewrite refused. Clock attacks tested. Jackpot gaming bounded (at most about 1.4% extra income at 50% of all weight). |
| 10 | Denial of service limits | PASS after fixes. Worst signature block about 0.5 s to check. Two network message floods found and fixed (see findings). |
| 11 | Post quantum cryptography | PASS. ML-DSA-44 and SLH-DSA-SHA2-128s match 43 official NIST test vectors. Random signatures never verify, and a single changed byte breaks a real signature (fuzzed). |
| 12 | Independent code review (an AI agent that did not write the code) | DONE. 2 high, 4 medium, 5 low. Both highs fixed and retested. No coin creation, no way past the cap, no forgery, no chain split found. |
| 13 | Fuzzing | DONE (first pass): 7 targets including 3 new HempCoin targets. Found one real bug, a heap overflow inherited from Qtum that any peer could trigger (X-1), now fixed and covered by a network test. Harness checks that did not know HempCoin or Qtum rules were corrected. Full run on the final build. |
| 14 | Static analysis | PASS. cppcheck over the 53 changed C++ files: no defect in HempCoin code. December 29 and 30, 2026 (in house): GitHub CodeQL security queries over the whole node, 47 notes, each reviewed: none in THC's own changes needs a fix (section 15). |
| 15 | Same result on Windows, macOS and Linux | PASS. The published build 17 synced the live testnet to block 10,000 on all three: same block hash, same 20,285 coins, same coin set fingerprint (muhash b059e1a5...c73c). Coins in existence, 60,218,640 THC, equal the 60,200,000 test snapshot plus the 18,640 THC minted. |
| 16 | Release integrity | PASS. All three downloads match SHA256SUMS.txt, and the release tag points at the published source commit. Windows builds are not code signed yet and macOS builds are not notarized yet (testnet). Reproducible builds are planned for mainnet. |
| 17 | Third party libraries | PASS after fix: OpenSSL 3.5.10 (long term support) in every build, replacing end of life 1.1.1k. Linux now ships its own libraries; the node needs only the standard C and math libraries. Known vulnerability check December 29 and 30: no CVE found for any bundled library by version; OpenSSL 3.5.10 has six Low issues fixed in the coming 3.5.11, none reachable from THC (R3-5). |
| 18 | Full test suite | PASS: 570 checks in 48 test files on mainnet release candidate 4, December 30, 2026, plus 320 checks in 20 files on release candidate 6 after the last fixes (section 14). Earlier: 357 checks on the build with every audit fix (section 9). |
| 19 | Open source and licenses | PASS. github.com/hempcoin-THC-project/hempcoin. The programs are GPLv3 as distributed (Qtum and the Ethereum engine); the README should say so. |
| 20 | Key generation | PASS. Strong system randomness, tagged SHA256 derivation, standard ML-DSA key generation. |
| 21 | Inflation schedule | PASS. 0.57% a year at start, halving every 8 years. |
| 22 | Node clock requirement | NOTE. Staked blocks may be only 3 seconds ahead of a node clock: run exchange nodes with NTP. |
| 23 | Post quantum strength | PASS. NIST FIPS 204 ML-DSA-44 (category 2) and FIPS 205 SLH-DSA-SHA2-128s (category 1). |
| 24 | Live network behaves as designed | PASS. A fresh outside node read all 15,598 staked testnet blocks: 31.9 second average against 32, supply exact to the coin, lucky blocks exactly at their odds (appendix E). |
| 25 | Decentralization of block making | OPEN. On the testnet the project's 3 servers make 99.6% of blocks (Nakamoto coefficient 2). Mainnet must start with independent stakers (appendix E). |
| 26 | Inherited security advisories | PASS after fixes: every Bitcoin Core advisory to December 17, 2026 checked; 2 that applied are fixed, 1 low one is open (appendix F). |
| 27 | Custody without the node wallet | PASS. Byte level vault signing spec, a worked example rebuilt from the rules alone (11 of 11), an independent verifier and 38 address test vectors (appendix D). |
| 28 | Unconfirmed deposits | NOTE. Replace by fee is on, as in Bitcoin Core: never credit before confirmation (appendix I, 4 of 4). |
| 29 | Release pipeline | PASS with open items: built only on GitHub from public source, actions pinned; release branch protection, reproducible builds and code signing still to come (appendix G). December 29 and 30: the Linux node and command line tool rebuild byte for byte from the public source; the wallet app fix (one fixed build time) is in the release workflow (R3-6). |
| 30 | Project servers and websites | PASS with open items: only expected ports open, RPC closed, modern TLS only; browser security headers missing (appendix H). Security headers added December 18 (W-1). Email and domain checked December 29: four low items open (R3-1 to R3-4). |
| 31 | Token classification (is THC a security?) | PASS in the project's own analysis, not a legal opinion: THC fits the SEC's March 2026 description of a digital commodity; carry over and staking are outside the securities laws. Open: the old exchange wallet spread, wording fixes, launch stakers (appendix J). |
| 32 | Listing data (supply, issuance, distribution, deposits) | PASS: one page fact sheet with the issuance schedule worked out from the rules; expected final supply about 298.5M, cap never reached in 2,000 simulations. Open: circulating supply method after the freeze (appendix K). |
| 33 | Platform readiness (wallets, trackers, explorers, custodians) and the audit plan after launch | PASS with open items: wallet coin type 113 registered, tracker kit ready, post launch checks scheduled; outside review, address prefix registration and a second explorer still open (appendix L). |
| 34 | Proof of the old chain at the snapshot | PASS December 18: the snapshot is THC block 3,031,022, recorded by Komodo in KMD transaction c7e2ef4a…051b, and the new chain matches that block's coin database to the satoshi. The first snapshot came from a side branch that left Komodo's chain in March 2025; it was replaced (finding P-8, appendix M). |

## Findings and fixes

| # | Severity | Finding | Status |
|---|---|---|---|
| H-1 | High | A peer could ask for the same message 5,000 times in one request and get 25 to 60 MB back, enough to exhaust a node's memory with many connections | FIXED and retested: one reply per message, 1 MB per request, stops while the peer is not reading |
| H-2 | High | Stake splitting (build 17) stopped cold staking vault coins of 20,000 THC or more from staking, and the staker counted the refused block as a win | FIXED and retested: cold coins are never split; a block counts only once it is the tip |
| A-1 | Medium | Starting a node with -coinstatsindex=1 (used by many exchanges) crashed it on HempCoin chains, because the index did not know about the snapshot and jackpot amounts | FIXED in code, being retested |
| A-2 | Low | The Linux download needs Ubuntu 24.04 system libraries (libevent, Boost 1.83 and others) | FIXED: Linux is built from bundled libraries like Windows and macOS, and the build fails if the node needs anything but standard system libraries |
| A-3 | Low | The node reports Qtum's version string (v30.3.0 qtumd) and user agent | FIXED: user agent /HempCoin:.../ and the version names the HempCoin build |
| A-4 | Low | OpenSSL 1.1.1k bundled in Windows and macOS builds | FIXED: OpenSSL 3.5.10 (long term support) |
| M-1 | Medium | Rescue headers are cheap and skip the proof of stake check, so header spam is cheap | FIXED and retested: rescue headers only on a parent within 6 blocks of the tip, at most 3 per parent; the spam test now adds no chain tips and the peer is dropped |
| M-2 | Medium | After the quantum freeze, OP_SENDER still accepts elliptic curve signatures | FIXED: no transaction may carry OP_SENDER once old style signatures are frozen |
| M-3 | Medium | After Phase A and the backstop, standard transactions can not call contracts | FIXED and tested (4 of 4): vault coins pay for contract calls, each vault has its own msg.sender, unused gas returns to the vault |
| M-4 | Medium | The header proof of stake check is skipped whenever the tip is over 2 hours old | FIXED: the check runs whenever the staked coin is known; only headers whose coin is not yet known are deferred, so sync after time away still works |
| L-1 | Low | Jackpot draw can be steered a little during rescue stalls and by choosing between coins | FIXED for rescue stalls: no jackpot seeded within 10 blocks after a rescue block, and rescue blocks do not use jackpot slots. Choosing between coins remains, bounded (section 2) |
| L-2 | Low | A full message pool refused everything for a week | FIXED and tested: lowest scoring messages are evicted |
| L-3 | Low | Peers with slow clocks were disconnected for relaying valid messages | FIXED: time failures no longer punish the peer |
| L-4 | Low | Vault seed commands stayed in the console history | FIXED: kept out of history |
| L-5 | Low | Whoever mines the launch bootstrap blocks picks whose claims stake first | ADDRESSED by the published launch procedure (doc/hempcoin/LAUNCH_BOOTSTRAP.md) |
| I-4 | Info | A vault program wrapped in P2SH could be spent by anyone | FIXED: refused from the v2 switch |
| I-7 | Info | The scam shield is advice only | FIXED: the wallet says so |
| I-1 | Info | With the non default -checklevel=4, a restart in a narrow window around the backstop date could fail block checks | NOTED: default settings are not affected |
| I-5, I-6 | Info | Fixed IV for the encrypted vault seed; deterministic ML-DSA signing | KEPT on purpose: changing wallet encryption risks funds and leaks nothing practical; deterministic signing is allowed by FIPS 204 |
| X-1 | High | A peer could make a node write past the end of a buffer with one crafted block message (inherited from Qtum, found by fuzzing) | FIXED and tested. Details withheld until the Qtum developers have been told |
| X-2 | Info | The README called the Qtum code MIT; the programs as distributed are GPLv3 | FIXED |
| S-1 | Medium | Inherited from Bitcoin Core (CVE-2026-117348): one inv message repeating an orphan's id 50,000 times stalls the node | FIXED on the work branch and tested (appendix F) |
| S-2 | Medium | Inherited from Bitcoin Core (CVE-2026-117350): TCP urgent data grows a Windows or macOS node's memory without limit | FIXED on the work branch (appendix F) |
| S-3 | Low | Inherited from Bitcoin Core (CVE-2026-117346): 32 bit undo file positions | FIXED Dec 31 (e5f0bb4): Bitcoin Core 30.4 to 30.6 fixes applied (64 bit file positions, on-disk format unchanged; stalled peer timeout; unique transaction announcements; two socket fixes). The upgrade activation change of 30.4 was left out on purpose. 68 checks in 8 tests pass; mainnet draft built and checked |
| N-1 | High (before mainnet) | Testnet block making is concentrated on the project's own 3 servers | OPEN: independent launch stakers (appendix E) |
| G-1 | Medium | The release branch has no protection rule | FIXED Dec 31: GitHub ruleset on claude/seedling and claude/mainnet blocks direct pushes, force pushes and deletion; every change arrives as a pull request that only the owner merges (appendix G) |
| G-4 | Low | Old expat and FreeType in the Linux wallet window | FIXED Dec 31 (e5f0bb4): build now uses expat 2.11.0 and FreeType 2.14.3. Note: as in Bitcoin Core, the Linux wallet loads the computer's own FreeType and fontconfig at run time, so the user's system updates decide the version in use |
| W-1 | Low | Websites send no browser security headers | FIXED on hempcoin.org December 18 (HSTS, content security policy and the other headers); OPEN on the explorer and play servers (appendix H) |
| J-1 | High (before mainnet) | The snapshot spreads the old Bittrex exchange wallet's 55.8M THC to every address; Bittrex's estates in the U.S., Liechtenstein and Bermuda still exist and could claim those coins | ACCEPTED by the owner on December 17, 2026, to avoid a 20% address of unknown control. Notice SENT to the three estates on December 17, 2026; no objection as of that date; replies due January 8, 2027; mainnet not before January 9, 2027; the spread goes ahead. Disclosure and wording OPEN (appendix J.10) |
| J-2 | Medium | Public wording: commodity claims, "Exchange listings" on the roadmap, "bonus" for the pool | FIXED on the website December 18: roadmap item, commodity line and pool wording changed; the whitepaper PDF follows with its rebuild |
| J-3 | High (for listings) | The old home page offered THC as a payment option for sellers outside lawful hemp and named large companies in that trade as prospective partners; adult use sales above the hemp limit are still federally illegal | FIXED December 17: the redesigned website has no such payment pitch and names no such companies |
| J-4 | Medium | The Base bridge operator may need money transmitter review | DECIDED: the 0.05 THC redemption fee only pays the network fee, the operator keeps nothing, savings above a working amount are burned; bridge closed to the public until review. Code change for the burn OPEN (appendix J.5) |
| J-5 | Low | No terms of use or privacy policy for the site, explorer, faucet or wallet | OPEN (appendix J.10) |
| K-1 | Low | The circulating supply endpoint will overstate supply once old style coins can freeze | FIXED in the explorer code Dec 31: circulating supply leaves out frozen old style coins once the node reports them frozen; the freeze countdown reads its heights from the node (it showed an old backstop height); method published in explorer/README.md. Live on explorer.hempcoin.org since Dec 31 |
| P-1 | Medium | No outside audit firm has reviewed the chain; large exchanges weigh this | ACCEPTED: self audited, with every check reproducible and the audit continuing with each build; no outside review yet; independent reviewers are welcome and real findings earn the bug bounty (appendix L) |
| P-2 | Medium (before launch) | CoinMarketCap and CoinGecko need a migration notice, or their numbers will look wrong after launch | OPEN: kit ready, send 14 days before launch (appendix L.3) |
| P-3 | Low | The bech32 address prefixes thc and tthc are not in the SLIP-0173 registry | SUBMITTED Dec 31: pull request satoshilabs/slips#2154 adds Hempcoin with thc and tthc (regtest prefix left out; qcrt belongs to Qtum) |
| P-4 | Info | Hardware wallets and custodians can not sign post quantum vault payments yet | NOTED: signing spec and test vectors published (appendix D) |
| P-5 | Low | Only one block explorer, run by the project | OPEN: explorer source is public; find an outside operator before launch (appendix L.5) |
| P-6 | Medium (before launch) | The outside link (KMD notarization of the old chain) was not published | FIXED December 18: KMD notarizations of THC published with block numbers and hashes; last one January 7, 2026, THC block 3,031,350; the snapshot block itself is notarized (appendix M) |
| P-7 | Low | CoinMarketCap lists about 267.6M THC for the old chain, below the coin database's total | NOTED: the figure matches the dexstats richlist and stopped updating when THC left its last exchange; the launch total comes from the chain data, and the migration notice gives it (appendix M.9) |
| P-8 | Medium (before launch) | The first snapshot (block 3,296,715) came from a node on a side branch that left Komodo's notarized chain at block 2,974,010 on March 13, 2025; nothing after that date on it had an outside record | FIXED December 18: snapshot moved to THC block 3,031,022 on the chain Komodo notarized (KMD transaction c7e2ef4a…051b), built from the public dexstats bootstrap and checked six ways; new node data for build 20 (appendix M) |
| A-5 | Low | The Linux downloads of builds 18 and 19 ship the node with full debug information (524 MB instead of about 29 MB), and the checksum list inside the Linux and macOS packages leaves the node out, because the file pattern hempcoin-* does not match hempcoind. The download's own checksum in SHA256SUMS.txt is correct | FIXED in the release workflow; ships with the next build |
| B21-1 | Medium | A pruned node of builds 18 to 20 kept only about 380 blocks, so it could not undo a chain rewrite of 1,000 blocks (the reorg limit is 2,000) | FIXED in build 21 and retested: pruned nodes keep at least 2,100 blocks (test_prune_keep 5 of 5; the build 18 control fails 2 of 5) |
| B22-1 | High | When a contract call paid from a vault was refused, the coins sent with it went to a key hash address made from the vault's 20 byte identity, which nobody can spend, so they were lost (gas refunds were already right) | FIXED in build 22 and retested (test_thc_names_contract N4): the coins come back to the vault. Chain rule: on from the start on mainnet, testnet block 56,500 |
| B22-2 | High | Coins a contract sent back to the vault calling it (a withdrawal, a vote refund) went to the same unspendable key hash address | FIXED in build 22 and retested (test_thc_names_vote V7): they land in the calling vault. Same switch as B22-1 |
| B22-3 | Medium | A contract that sends THC to a different vault (not the caller) still pays the unspendable key hash address | SCHEDULED after launch (owner's decision Dec 31): the chain record mapping a vault identity to its vault comes as the first planned upgrade, tested on Seedling first. Until then contracts pay only the caller (doc/hempcoin/CONTRACT_DEVELOPERS.md); THC contracts already work this way and the bridge design is checked against it |
| B22-4 | Medium | The 24 words did not bring back guarded vaults (their script holds other people's keys), and a plain wallet backup lost their names, approvers and message channel | FIXED in build 22 and retested (feature_thc_guarded_recovery 8 of 8): an encrypted on chain recovery record only the 24 words can read; approvals still work after a restore |
| B22-5 | Low | Open My Old Wallet could not read 2014 HempCoin wallets with a password (scrypt key derivation); the offline key tool could | FIXED in build 22 and retested (test_old_wallet_sweep 11 of 11, all four wallet formats) |
| B22-6 | Low | The vault staker read every coin on the chain and flushed the coin cache to disk every 20 blocks and after every win | FIXED in build 22 and retested (test_staker_follows_blocks 6 of 6): one full scan at start, then each new block updates the list |
| B22-7 | Low | Wallets made with createwallet send change to old style addresses unless vault change is on; old style outputs stop after the freeze | CLOSED Dec 29: vault change is on by default (-vaultchange=1) and a new wallet, with and without a password, sent its change to a vault (5220...) on the build 22 node |
| B23-1 | Low | During the 90 day grace after a name runs out, resolvename called it "free" (the contract's resolve gives no target after expiry), so the wallet offered Register, which the contract would refuse | FIXED in build 23 and retested (test_thc_names_contract N14): status "expired" with the renew deadline; the names window and Send box say it ran out and pays nobody |
| B24-1 | Medium (caught before release) | With one signature per block, the staker built its witness commitment as if the block were not staked, so its own unsigned blocks were refused | FIXED before any release; covered by test_one_sig_block |
| B24-2 | Info | Step 1 of a rescue needs a few THC already in a vault, because frozen coins can not pay its fee | ACCEPTED: the wallet explains it and shows a vault address to receive a little THC |
| B24-3 | Low | Bootstrap blocks 230 to 729 are proof of work at the easiest target: the rehearsal made all 500 in 11 seconds. Anyone, not only the seed nodes, could make them quickly and publish a longer chain, choosing which claims go first and the first stake modifier (L-5). No coins can be taken: claims left out stay in the memory pool | FIXED (Tim asked for the best option): consensus rule, block 230 + n not before the published start plus n times 32 seconds and never ahead of the clock; the launch gate script refuses a release without the start time; test_fair_bootstrap |
| B24-4 | Medium | Old style coins (new ones are allowed until Phase A) could still stake on mainnet with an old style block signature, and old style delegated (offline) staking still worked until the freeze, so not every block was post quantum signed and offline staking existed against the owner's decision | FIXED: consensus rule nThcVaultStakeOnlyHeight = 1 on mainnet (only vault coins stake); Delegations and Super Staking pages removed from the wallet; test_vault_stake_only |
| B24-5 | Low | Wallet first start: text said the chain began in 2017; a backup screen showed before any wallet existed; checkboxes in the create wallet dialog were invisible on the dark theme; before launch THC Tools said Not connected | FIXED: HempCoin text, no first start backup screen, visible checkboxes, THC Tools shows the network start time until launch |
| B24-6 | Info | The wallet ticks 'Save disk space' (pruning) by default. A pruned node validates and stakes, but can not give old blocks to new nodes | ACCEPTED (Tim, Dec 30): keep it on. Wallets keep only recent blocks; the seed servers and the explorer keep the full chain |
| B24-7 | Medium | Rescue headers were counted toward the limit of 3 per parent on every arrival, before the future time check. A node whose clock was a little behind saw an honest rescue header as too new from several peers, used up the limit, then refused the real rescue block for good and stayed stalled until restarted (found by the four node launch simulation; also in build 24 on the testnet) | FIXED: count distinct headers that passed every other check; test_rescue_header_retry 5/5 (fails on the old build) |
| B24-8 | Low | My NFTs and Find tokens only looked at receive addresses. Staking rewards, fees and change often land in new change vaults, and a token or NFT belongs to the vault that paid for it, so a newly minted NFT did not show | FIXED before any release: both screens look at every vault the wallet holds, change vaults included (from the wallet itself, so it survives a restore); walkthrough passed |
| B24-9 | Medium | The Stake page switch timer (since build 17) kept a plain pointer to the wallet model. When the wallet closed, the model was deleted but the timer still fired, so the wallet could crash on exit (2 of 3 test runs) and lose its last unsaved blocks, which then download again | FIXED: Stake page, THC Tools and QRC Tokens hold a self clearing pointer and stop at shutdown; 3 of 3 clean exits under a debugger |
| B24-10 | Medium (inherited from Qtum) | After an unclean exit the contract event log can name blocks the chain no longer has. Token history then looked those blocks up and the wallet stopped with an assertion at every start | FIXED: the lookup is skipped for blocks above the tip; the damaged test data folder opens normally |
| B24-11 | Low | Token history labelled another person's vault with an old style address made from its 20 byte ID (a vault can not be rebuilt from 20 bytes). THC sent to that label would be lost. The Send screen's entry and the confirmed transfer were also listed twice | FIXED: other people's IDs show as the 40 character token and NFT ID; the Send screen's entry is merged with the confirmed one, keeping the typed thc1z address and the note; checked in the wallet (1.5 by command shows the ID, 7.25 through Send shows one row to the thc1z address) |
| B24-12 | Low | A wallet opened before launch switched the automatic token check off for the whole session (a search of block 0 alone is refused and any refusal was taken as no event log) | FIXED: waits for the first block; stops only when the node keeps no event log |
| B24-13 | Low | The mainnet explorer's systemd units hold the local RPC password and were readable by every local user (the testnet installer on the live testnet servers does the same) | FIXED: both installers chmod 600; on the live testnet explorer server the two units were set to 600 on Dec 30 (services still running, explorer answers); the play server has no such unit |
| R3-1 | Low | hempcoin.org mail policy (DMARC) has sp=none, so mail faking a subdomain of hempcoin.org is not quarantined | FIXED Dec 30: sp=quarantine set (p=none kept so the owner's own mail is never blocked) |
| R3-2 | Low | hempchain.com mail policy (DMARC) is p=none, which only reports and stops no fake mail | FIXED Dec 31: DNS moved to the registrar's own servers with DMARC p=quarantine, sp=quarantine and SPF -all; domain now forwards to explorer.hempcoin.org |
| R3-3 | Low | No CAA record on hempcoin.org or hempchain.com (it lists which certificate authorities may issue certificates for the domain) | FIXED for hempcoin.org Dec 30 (ssl.com, sectigo.com, letsencrypt.org). hempchain.com: its DNS host offers no CAA records and it serves no certificate of its own, accepted |
| R3-4 | Low | DNSSEC is not signed on either domain | ACCEPTED: neither DNS host offers signing; would need a DNS move, not worth the risk before launch |
| R3-5 | Low | OpenSSL 3.5.10 has six Low issues (Dec 22 and Dec 29, 2026) listed as fixed in 3.5.11. None is reachable from THC: only src/key.cpp and the libff rng use OpenSSL; no TLS, CCM, RSA or X.509 checks; the wallet's Qt is built without OpenSSL | WAITING: OpenSSL has not released 3.5.11 yet (checked Dec 30: no tag, no download; 3.5.10 of Dec 1 is the newest 3.5). Update the pin when it is out |
| R3-6 | Low | The wallet app was not byte for byte reproducible: the packed MIME database inside Qt carried a build time | FIXED: release workflows set one fixed SOURCE_DATE_EPOCH (1767225600) before the dependency build, plus the gzip -n step; recheck on the next release |
| R3-7 | Low | getquantumstatus returned backstop_not_before without listing it in its help, so debug builds (and -rpcdoccheck) stopped the call | FIXED: listed; test_sender_many_inputs S1 runs the call with -rpcdoccheck |
| R3-8 | Low (inherited from Qtum) | A contract call that needed more than one coin could fail at random with "Sender could not be set" (nothing was sent): the sender's coin was put first, then a sorted set lost that order | FIXED: the sender's coin is put first after the shuffle; test_sender_many_inputs 3/3 (0/3 on the old build) |

## 1. The 300M cap
The reward rule in src/validation.cpp (GetThcSubsidy, the clamp in GetBlockSubsidy, SetThcMinted) was written out for the Z3 solver with the node's own integer sizes.
* Proved: for any height, any block kind and any running total within the cap, the next total stays within the cap, is never negative and never wraps around. By induction it holds for the whole chain.
* Proved: no block can pay more than 10,000 THC.
* Proved: while there is room, the clamp never cuts a reward.
* Checked the proof can fail: with the clamp removed, or with a huge mega bonus, Z3 finds a counterexample.
* Every reward path (block checks, block making, vault staker) uses the same limit.
* Schedule: 287.53M THC with no jackpots, 298.77M with jackpots at their odds, 300M only if every cap is hit in every period, after about 9.3 years.

## 2. Jackpot fairness
* 3,000,000 draws with the exact rule: 128 mega (111 expected), 1,169 wild (1,111), 15,017 lucky (14,994). Chi square p = 0.13. The three draws are independent of each other and of height.
* 1.62 million blocks with caps: never over 3 mega, 3 wild or 30 lucky per period.
* The node's own draw matches an independent copy on all 220 blocks checked (test_jackpot_draw.py, 5 of 5).
* Gaming: whoever makes block H minus 100 fixes the kind of block H, and only gains if they also make block H. Choosing between coins adds about 0.06%, 0.8% and 1.4% income at 10%, 30% and 50% of the weight. Holding back a block costs 0.9 THC and gains at most 0.36 THC, so it never pays.

## 3. Genesis snapshot
* The 229 coinbase txids the node enforces equal tools/verify-genesis/expected_coinbases.txt, and the total matches: 273,345,514.07657541 THC.
* A snapshot block with anything other than its committed coinbase is refused.
* Done December 12: every payout rebuilt from a full copy of the old Komodo chain with verify_genesis.py. The snapshot fingerprint, the total and all 229 block payouts matched.
* **No premine.** No coins are created at launch: blocks 1 to 229 pay exactly what the old chain held, and rewards start at block 730. Every address gets its old balance times the same 1.3546, and nobody gets more. The pool shared with everyone holds the old Bittrex wallet, the project's reserve wallet, the rewards fund and the founders reward wallet. The snapshot block is itself notarized by Komodo, every new coin on the old chain follows its own rules to the satoshi, the 7 locks go back to the addresses that locked them, and the largest transfer before the snapshot was one holder moving their own coins (appendix M).
* KMD chain: the snapshot block, 3,031,022, is recorded by Komodo in KMD transaction c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b (KMD block 4,749,596, December 21, 2025). The first snapshot came from a node on a side branch that left Komodo's chain on March 13, 2025; it was replaced on December 18 (finding P-8, appendix M).
* Done again December 18 against a pinned copy of the old coin database (fingerprint 0f7d06dbbc317e90d6042c42616bb1c3d3593886a462a15a6d0c1b914f3f532a): the same fingerprint, total and 229 of 229 payouts. That copy was on the side branch and is superseded. Done December 18 (evening) for the new snapshot, from the published dexstats bootstrap coin database: fingerprint b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a, total 273,345,514.07657541 THC and 229 of 229 payouts MATCH (appendix M.4).

## 4. Governance and admin keys
* Qtum's governance contracts are in the genesis state at 0x80 to 0x84 (byte for byte Qtum's). They have no admins, and anyone can call setInitialAdmin.
* On a chain that reads them, one user alone claimed admin and changed the block size to 600,000 bytes in 5 blocks (audit/governance/admin_changes_rules.py).
* Contract rule (Dec 29, 2026): HempCoin contracts that guard value identify people by vault only (msg.sender is the calling vault). They never use ecrecover, the alt_bn128 add, multiply and pairing precompiles, KZG point evaluation, or ECDSA, SignatureChecker and permit libraries, since a quantum computer could break them. test/thc/test_no_curve_tools.py scans every HempCoin chain contract on each build (3 of 3; its control check catches each pattern, and a planted ecrecover in the names contract is caught). The bridge's HempCoin side is a guarded vault with post quantum keys, not a contract; its Base side uses Base keys, which the bridge page discloses.
* HempCoin mainnet and testnet never read them: src/qtum/qtumDGP.cpp returns the fixed defaults whenever HempCoin rules are on, and the testnet inherits the mainnet rules. Block size 2 MB, min gas price 40, block gas limit 40M and the gas schedule are fixed in code.

## 5. Deposits and confirmations
Chance that an attacker with a share of all staking weight rewrites a deposit after z confirmations (Nakamoto's catch up formula, 32 second blocks):

| Attacker share | Risk under 1 in 1,000 | Risk under 1 in 1,000,000 |
|---|---|---|
| 10% | 5 (3 min) | 11 (6 min) |
| 20% | 11 (6 min) | 21 (11 min) |
| 30% | 24 (13 min) | 49 (26 min) |
| 40% | 89 (48 min) | 184 (98 min) |
| 45% | 340 (3 h) | 704 (6.3 h) |

Recommended: 60 confirmations. Hard limit: nothing deeper than 2,000 blocks can be reversed.

## 6. Attacks
* Long range (test_long_range.py, 4 of 4): a heavier chain splitting inside the limit is accepted; one splitting past the limit is refused, also after a restart.
* Signature spam: ML-DSA-44 checks take 0.148 ms and each spends 2,420 from a budget equal to the witness size, so a block can force at most about 3,306 (0.49 s). SLH-DSA checks take 0.52 ms, at most about 1,018 per block (0.53 s). Blocks are 32 seconds apart.

## 7. Independent review
A separate AI review agent, one that had not written or seen the code, diffed HempCoin against Qtum v30.3 (10,337 lines) and tried to break it. Results are in the findings table.

## 8. Fuzzing and planted bugs
* New targets thc_pq_verify_any, thc_pq_no_forgery, thc_block_sig: millions of runs, no crash, no random signature ever verified, no changed byte ever passed.
* Bitcoin Core targets script_interpreter: clean. script and block: stopped on harness checks that do not know HempCoin's rules (malformed vault outputs refused by policy; block checks read the clock); harness fixed. script_flags: Qtum's SCRIPT_OUTPUT_SENDER flag permits OP_SENDER instead of restricting (same in Qtum), so the harness keeps it fixed. A second block run found the X-1 overflow, now fixed.
* Planted bugs (a rule broken on purpose, then the tests run): 4 of 7 caught (jackpot cap off by one, wrong draw word, quantum signature ignored, cap clamp removed). The three that were not caught at first (a staker paying itself 1 THC extra, a cold coin not returned whole, the rewrite limit removed) are now caught by new tests. The last one showed the rewrite limit is enforced twice, by height and by time (older-than-checkpoint).

## 9. Full test run on the build with every audit fix (work branch, December 16, 2026)

| Suite | Result |
|---|---|
| NIST ML-DSA and SLH-DSA vectors | pass |
| test_quantum_vault | 21 pass |
| test_claim_types | 6 pass |
| test_vault_staking | 31 pass |
| test_hash_vault_precompile | 28 pass |
| test_anchor_tools | 4 pass |
| test_badges | 16 pass |
| test_node_storage | 12 pass |
| test_backstop_rewards | 8 pass |
| test_rescue_cap | 13 pass |
| test_script_cold_canary | 66 pass (2 new attack checks) |
| test_fuzz_script_cold | 5 pass |
| test_vault_wallet | 33 pass |
| test_stake_split | 7 pass |
| test_wallet_buttons | 35 pass |
| test_vault_restore | 6 pass |
| test_jackpot_draw | 5 pass |
| test_long_range (new) | 5 pass |
| test_messaging (new) | 2 pass |
| test_vault_sender (new) | 4 pass |
| test_mutated_pos_block (new) | 2 pass |
| test_switch_supply | 8 pass |
| test_stress | 13 pass |
| test_clock_timing | 7 pass |
| test_prune_clock_flood | 9 pass |
| exchange_rpc (new) | 11 pass |
| test_old_wallet_sweep | not run: needs test wallet files that are not in this workspace |

Total: 357 checks, all passing. Every planted bug from section 8 is now caught by a test.

Build 19 wallet (December 16, 2026), on the wallet and node built from the published source: test_claim_pieces (new) 16 pass, test_one_to_one_claim (new) 12 pass, test_stake_split 7 pass, test_wallet_buttons 35 pass, and the wallet starts and answers without a screen.

## 10. Design audits (one time; only change if the rules change)

### Post quantum security levels
* Vault, script and block signatures use ML-DSA-44 (FIPS 204). FIPS 204 offers security categories 2, 3 and 5; ML-DSA-44 is category 2, the smallest, chosen for signature size (2,420 bytes).
* Hash vaults use SLH-DSA-SHA2-128s (FIPS 205), category 1, a different math family (hash based) as a backup to the lattice scheme.
* Signatures are domain separated: a transaction signature can never pass as a block signature (fuzzed, section 8).
* Vault addresses commit to SHA256 of the public key: a quantum computer needs about 2^128 work to find another key for the same address.

### Key generation
* The wallet master key comes from Bitcoin Core's strong random source (GetStrongRandBytes: operating system randomness mixed with hardware sources).
* Vault master = SHA256("THC vault master v1" || master private key || chain code). Each vault key seed = SHA256("THC vault key v1" || vault master || chain || index), fed to the standard ML-DSA key generation.
* ML-DSA signing is deterministic, so no signature depends on a random number at signing time.
* Note: anyone holding the wallet's master private key (for example an export with listdescriptors true) can rebuild every vault key. Guard such exports like the 24 words.

### Clock rules
* A staked or rescue block may be at most 3 seconds ahead of a node's own clock (FutureDrift = clock + staking time step of 3 seconds), compared with 2 hours in Bitcoin. This stops timestamp games but means a node with a slow clock briefly refuses valid blocks. Exchanges must run their nodes with NTP time sync. Slow clocks of 2, 5, 10 and 30 seconds are covered by test_clock_timing.py.

### Inflation (expected, jackpots at their odds and caps)
| Years | New THC per year | Inflation per year |
|---|---|---|
| 1 to 8 | about 1,573,000 | 0.57% falling to 0.55% |
| 9 to 16 | about 787,000 | 0.27% |
| 17 to 24 | about 393,000 | 0.13% |
| 25 to 32 | about 197,000 | 0.07% |
| 33 to 40 | about 98,000 | 0.03% |
Supply passes 298.5M after 40 years and never reaches 300M.

### Cost of spam
At the minimum relay fee (0.004 THC per kB), filling every 2 MB block costs about 8 THC per block, about 21,600 THC per day.

### Licenses
* Bitcoin Core: MIT. Qtum states it is GPLv3 licensed, and the bundled Ethereum engine (src/eth_client) is GPL version 3, so the HempCoin programs as distributed are GPLv3. Full source for every release is public, which GPLv3 requires.
* PQClean ML-DSA and ML-KEM: public domain (CC0). SLH-DSA (slhdsa-c): ISC. libsecp256k1: MIT. LevelDB: BSD. blst: Apache 2.0. Crypto++: Boost style license.
* Finding: the README says the Bitcoin Core and Qtum code is under MIT. It should say the combined program is GPLv3, as Qtum does.

## 11. Live upgrade of the test network (December 16, 2026)

Several rule changes switch on at testnet block 20,000. Every project node was upgraded to build 18 two days ahead, one at a time:

| Node | Build | Self test | Offline |
|---|---|---|---|
| seed1 | 18 | passed | about 1 minute |
| seed2 | 18 | 14 of 14 passed | about 1 minute |
| seed3 | 18 | 14 of 14 passed | about 1 minute |
| explorer | 18 | 14 of 14 passed, website and faucet back | about 1 minute |

Each server checked the download against the published checksum before installing it, kept its old program for a rollback, and installed operating system security updates with the same restart. Afterwards every node reported build 18 and all followed one chain, within a block or two of each other. The network kept making blocks throughout.

## 12. Testing record, December 16 to 18, 2026

Every run below used the published build or the work branch, on GitHub's servers or a clean test machine.

| Date | What was tested | Result |
|---|---|---|
| Dec 16 | Build 19 wallet changes on GitHub (one to one claims, staking pieces, rest times, win estimate) | test_claim_pieces 16 of 16, test_one_to_one_claim 12 of 12, test_stake_split 7 of 7, test_wallet_buttons 35 of 35; the wallet starts and answers |
| Dec 16 | Claim planner in the wallet checked against an independent reference | Same plan: 143 transactions, largest 89,942 virtual bytes, all under the 90,000 limit |
| Dec 17 | Orphan inv stall (CVE-2026-117348), on build 19 and on the work branch fix | Build 19 fails as expected (worst wait 1.47 s); the fix passes (worst wait 0.00 s) |
| Dec 17 | Full test list on the work branch with both security fixes (claims, staking, wallet buttons, messaging, bad blocks, long range attack) | All passed; the wallet starts and answers |
| Dec 17 | Vault custody spec rebuilt from the written rules alone, with an independent verifier | 11 of 11; 38 address test vectors with the node's own verdicts (appendix D) |
| Dec 17 | Unconfirmed deposits and replace by fee | 4 of 4 (appendix I) |
| Dec 17 | Live testnet measured by an outside node | Supply exact; 31.9 s average block; lucky blocks exactly at their odds (appendix E) |
| Dec 17 | Ports, TLS and certificates of every project server, from outside | Only expected ports open; RPC closed; TLS 1.2 and 1.3 only (appendix H) |
| Dec 17 | Rules that switch on at testnet block 20,000, on the build 19 node | Jackpot draw 5 of 5, supply across the switch 8 of 8, rescue rule and caps 13 of 13, vault sender 4 of 4 |
| Dec 17 | Issuance schedule, 2,000 simulated futures of the jackpot draws | The 300M cap was never reached; expected final supply about 298.5M with the new snapshot (appendix K) |
| Dec 18 | Live check before the block 20,000 switch | Tip 19,405, one chain, all four project nodes on build 18, 31.9 s average, supply matches the rules, every switch height set to 20,000 |
| Dec 18 | Genesis rebuilt again from a pinned copy of the old chain's coin database | Snapshot fingerprint, total (274,142,817.77391741 THC) and 229 of 229 payouts match; that copy turned out to be a side branch and the snapshot was replaced the same day (appendix M) |


## 13. Testing record, December 27 and 28, 2026 (builds 21 and 22)

From December 28 the audit is carried out in house: Tim decided there will be no outside audit firm. Each build gets the full test list, new tests for every change, and a fresh check of anything a change touches.

| Date | What was tested | Result |
|---|---|---|
| Dec 27 | Full test list on the build 21 node | 32 suites, 414 checks, all passed |
| Dec 27 | Build 21 release from GitHub (run 21) | Checksums match; the node reports HempCoin build 21 and needs only standard system libraries |
| Dec 28 | Coin Control and split sends in the real build 21 wallet (by Tim) | Works |
| Dec 28 | THC names contract on regtest (register, wrong payment, owner rules, renewal, expiry, bad names, reserved names, fees locked) | 13 of 13; found B22-1 |
| Dec 28 | Name price votes (bounds, one vote at a time, 180 day gap, quorum, withdrawals) | 10 of 10; found B22-2 |
| Dec 28 | Wallet call data for names checked byte for byte against an independent encoder (eth_abi) | All match |
| Dec 28 | Restore from 24 words with guarded vaults, approvals after the restore, locked wallet, restart | 8 of 8; found and fixed a status display bug during testing |
| Dec 28 | Old wallet import, all four formats (plain, Komodo style, 2014 style, 3,000 keys) | 11 of 11; found B22-5 |
| Dec 29 | THC names build 23: one click setup, reserved names, 90 day grace, auto renew (wallet on a virtual screen, regtest, renewal 30 days before expiry) | 14 of 14, 8 of 8, 10 of 10; found B23-1 |
| Dec 28 | 690,127 distinct old style coins on one chain (snapshot size) | Restart 1.0 s, staker full scan about 1.5 s, one address lookup 0.2 s, restore rescan 0.1 s, node memory 112 MB (2 core machine) |
| Dec 28 | Wallet app on a virtual screen: Send box with names, new name warning, Get a name, Name Price Votes, a vote and a registration | Work; three layout and wording fixes made |
| Dec 28 | Full test list on the frozen build 22 node | 41 test files, 498 checks, all passed; functional tests for guarded vaults, messaging and recovery pass. Two checks that depended on luck were rewritten to test the rule itself (no node or wallet change) |
| Dec 28 | Testnet node with the block 56,500 switch | Starts cleanly; mainnet and regtest have the fixes from the start |

## 14. Testing record, December 29 and 30, 2026 (mainnet rules, release candidates 1 to 6)

The four mainnet rules were built and tested on December 29: the rescue path for frozen old coins, one signature per block, upgrade hooks with staker signaling, and the final freeze date (block 2,960,000, never before January 1, 2030, confirmed by Tim).

| Date | What was tested | Result |
|---|---|---|
| Dec 29 | Rescue path: commit and reveal, the 2,700 block wait, outputs fixed by the commitment, vault outputs only, someone else's commitment refused, one old address to one vault address | 13 of 13 |
| Dec 29 | One signature per block: staked blocks switch at the start height, about 3.7 KB smaller, header signature checked by separate FIPS 204 code; hand built attack blocks (unsigned coinstake before the start, header from another vault, payout changed after signing) refused | 18 of 18; found B24-1 |
| Dec 29 | Upgrade hooks: address versions 6 to 15 never relayed, counted as vaults by the freeze, claim and rescue rules, refused with the hook off; staked blocks carry a deployment bit and one period of them locks it in and activates it | 19 of 19 |
| Dec 29 | Private mainnet launch rehearsal (two mainnet nodes, no internet, final snapshot file sha256 b7504fd3...): genesis, snapshot blocks 1 to 229 against the committed coinbase txids, total 273,345,514.07657541 in 690,127 outputs, bootstrap to 729 with no reward, canary in block 729, no proof of work after 729, a zero reward rescue block after the 300 second gap when nobody stakes, second node in full agreement | 17 of 17; an old snapshot file is refused by the node as it should be |
| Dec 29 | Full test list on the frozen release candidate 1 node (sha256 53f175744961...) | 45 test files, 552 checks, all passed; functional tests for guarded vaults, messaging and recovery pass |
| Dec 30 | Full test list on release candidate 2 (fair bootstrap, mainnet data folder; qtumd sha256 aee8ae0ce3e4...) | 46 test files, 559 checks, all passed; functional tests pass |
| Dec 30 | Mainnet draft build 25 (not public): Windows, macOS, Linux built by GitHub, NIST vectors on real Windows, checksums match, Linux node starts on mainnet at the published genesis, mainnet files kept in a 'mainnet' folder | Passed |
| Dec 30 | Full pre launch review: four node launch simulation with every mainnet rule (fair paced bootstrap, claims in pieces, two stakers, split and heal, hard crash, new node from zero, backup restore, rescue block) | 22 of 22; found B24-7 |
| Dec 30 | Wallet walkthrough of the mainnet build (first start, create wallet, THC Tools, Stake) | found B24-4 (wallet side), B24-5, B24-6 |
| Dec 30 | Full test list on release candidate 4 (qtumd sha256 01b30296b5ca...) | 48 test files, 570 checks, all passed; functional tests pass |
| Dec 30 | Mainnet draft build 25 rebuilt from 288083c (not public), all three systems, NIST vectors on real Windows, checksums | Passed |
| Dec 30 | Tokens and NFTs from vaults: test_vault_tokens (create token, vault to vault transfer, NFT mint, transfer and limits, contract ID lookup) and a wallet walkthrough of the new screens on regtest (create token, create collection, mint, My NFTs, send) | 6 of 6; walkthrough passed; found B24-8 |
| Dec 30 | install_mainnet.sh on the real seed3 server (Ubuntu 24.04, beside its testnet node), seed role, draft build 25 programs checked by sha256 | Exit 0; mainnet node at genesis, build 25, event log on, data and settings private, ports 36777/36778 beside testnet 36877/36878, firewall rule added; a build 25 wallet elsewhere connected to it by name; testnet node unaffected; then fully removed |
| Dec 30 | QRC Tokens walkthrough on regtest with two wallets: tokens added by themselves (per vault, not checked marks, own tokens unmarked), send to many (25 vaults, a bad line refused, 25 of 25 balances right), token payment QR decoded and pasted into Send (7.25 arrived), token details and template check; three start and stop rounds under a debugger | All passed after fixes; found B24-9, B24-10, B24-11 |
| Dec 30 | rc5 (qtumd sha256 a3b459a7...): wallet, token, claim, rescue, one signature, fair bootstrap and upgrade hook tests | 15 files, 199 checks, all passed |
| Dec 30 | install_mainnet.sh run for real on Ubuntu 24.04 with the draft build 25 tarball (BIN_TAR), seed then explorer role; only apt, ufw, systemd, nginx and certbot stubbed | Node: main chain at genesis, build 25, mainnet folder, config 600, three seeds, event log on; explorer served on 8090; HTTPS failure message shown; found B24-12, B24-13 |
| Dec 30 | rc6 (qtumd sha256 8563b07a...) after the audit round 3 fixes: wallet, token and contract sender tests, claims, rescue, one signature, fair bootstrap, upgrade hooks, vault staking, stress, backstop rewards and script cold canary | 20 files, 320 checks, all passed; test_sender_many_inputs fails on the earlier build (R3-7, R3-8) |
| Dec 29 | Build 24 Mac release (Apple Silicon) | Native arm64, build 24, only system libraries, signed ad hoc so it runs; needs macOS 13 or newer |

Findings from this work (B24-1 to B24-13 and R3-1 to R3-8) are listed with the others in the findings table at the top.

## 15. Audit round 3, December 29 and 30, 2026 (in house)

Deeper checks run on GitHub's machines from a separate audit branch that publishes nothing and touches no server. Rechecked on the mainnet candidate on December 30.

### Code scan (CodeQL)

GitHub CodeQL security queries over the whole node, C and C++. 47 notes: 19 in bundled third party code (LevelDB, secp256k1, evmone and others), 28 in the node's own tree, almost all inherited unchanged from Bitcoin Core. Each was reviewed. Files the node creates are private (it sets a strict permission mask at startup), paths come only from the operator's own settings, and allocation sizes from the network are capped. None in THC's own changes needs a fix; nothing is reachable from the network. The December 30 recheck found the same 47 notes.

### Memory and undefined behavior checks

Every THC test was run on a node built with AddressSanitizer and UndefinedBehaviorSanitizer. The checks found no memory errors and no undefined behavior (0 reports in 49 test files on the mainnet candidate). Two tests stopped on a help text gap that only debug builds check (R3-7, fixed).

### Timing safety of the post quantum code

ML-DSA-44 signing, ML-KEM-768 decryption and SLH-DSA signing were run with every secret input marked, using Valgrind secret tracking. Every place flagged is a rejection step or a value that becomes public, as each NIST standard expects. ML-KEM decryption, including the rejection of a forged ciphertext, has no secret dependent step at all. Same result on December 30.

### THC names contract

The published contract bytecode rebuilds byte for byte from the source (solc 0.8.24, optimizer 200, Shanghai), so anyone can confirm the code on chain is this source. Mythril (symbolic execution, two transactions deep, one hour): no issues detected. Slither (102 detectors): 14 notes, none real. The time rules (yearly terms, 90 day grace, 30 day votes) are the design; the single payout in withdraw() zeroes the caller's lock before sending; the one Medium note compares the length of the proposal list, not a balance.

### Known vulnerabilities in bundled libraries

Every bundled library and version was checked against the US National Vulnerability Database: no CVE matched by version for Boost, libevent, GMP, SQLite, ZeroMQ, Cap'n Proto, Qt, qrencode, expat, fontconfig or libxkbcommon (G-4 still covers the old expat and FreeType). OpenSSL was checked against OpenSSL's own list: six Low issues are fixed in 3.5.11, which OpenSSL has not released yet; THC uses none of the affected features (R3-5).

### Reproducible builds

Two separate clean builds of the release on GitHub's machines are byte for byte identical to the published Linux node and command line tool, so anyone can rebuild them from the public source and get the exact published files. The wallet app differed only by a build time inside a packed Qt file; the release workflow now sets one fixed build time (R3-6), checked on test builds.

### Servers and domains

Stored setup passwords (the cloud init notice, December 2026), checked on all four node servers: root password locked, no account has a password, SSH accepts keys only, so the stored password opens nothing. Domains: hempcoin.org and hempchain.com both have transfer lock on, SPF and a DKIM key; four low items are open (R3-1 to R3-4).

## Appendix A. Supply and distribution at launch

Part of the HempCoin (THC) chain audit, December 2026. Revised December 18, 2026 for the snapshot at THC block
3,031,022, the last block Komodo notarized in the copy used (Appendix M).

Sources: the genesis snapshot statistics (website/web/numbers/stats.json and explorer/snapshot_summary.json, built
from the snapshot file with SHA256 b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a) and the
consensus rules in src/kernel/chainparams.cpp. Every figure here can be checked against the chain once mainnet runs:
the snapshot blocks' transaction ids are fixed in the node and in tools/verify-genesis.

## A.1 Supply

| Item | Amount |
|---|---|
| Carried over from the old chain (blocks 1 to 229) | 273,345,514.07657541 THC |
| Addresses carried over one to one | 690,127 |
| Premine, presale, team, treasury or foundation allocation | none |
| New coins | only block rewards to stakers, from block 730 |
| Hard cap, enforced by code and proved for every block | 300,000,000 THC |
| Room left under the cap at launch | 26,654,485.92342459 THC |

No vote, key or person can ever raise the 300M cap.

Block rewards: 0.9 THC per block (32 second blocks), halving every 7,884,000 blocks (about 8 years). By chance some
blocks pay more: lucky blocks (1 in 200) pay 3 times the base, wild blocks (1 in 2,700) add 1,000 THC, mega blocks
(1 in 27,000) add 9,000 THC, with hard caps per period (at most 30 lucky and 3 wild per 2,700 blocks, 3 mega per
27,000 blocks). Final supply: 287.53M THC with no jackpots, about 298.77M with jackpots at their odds, and never
above 300M. Details and proofs: sections 1, 2 and 10 of the audit report.

## A.2 How old balances became new balances

1. Every balance in the old chain's coin database at block 3,031,022, a block Komodo itself notarized (KMD transaction c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b), was carried over to the same key (Appendix M).
2. Some old addresses did not belong to ordinary users: an old exchange wallet, project rewards and reserve wallets, and
   old contracts, including the founders reward wallet. Their balances form the returned pool and are
   shared across every other address in proportion to what it held. Nobody, including the project, keeps them.
3. Seven locked deposits in old rewards contracts (3,700,010 THC) went back to the addresses that made them.

| Returned pool source | THC | Share of launch supply |
|---|---|---|
| Old exchange wallet (untouched since the exchange wound down) | 55,816,211.39 | 20.42% |
| Rewards pool | 9,448,315.91 | 3.46% |
| Reserve wallet | 3,747,740.50 | 1.37% |
| Old contract balances, mostly the founders reward wallet (6 addresses) | 2,541,275.90 | 0.93% |
| **Total returned pool** | **71,553,543.69** | **26.18%** |

Ordinary balances before sharing: 201,791,970.38 THC. After sharing, each address holds about 1.3546 times its old
balance. The website's Numbers page has a checker for any old address.

## A.3 Distribution by balance

| Balance at launch | Addresses | Share of addresses | THC | Share of supply |
|---|---|---|---|---|
| Over 1M | 41 | under 0.01% | 120,623,662 | 44.13% |
| 100K to 1M | 367 | 0.05% | 104,033,672 | 38.06% |
| 10K to 100K | 912 | 0.13% | 42,961,522 | 15.72% |
| 1K to 10K | 1,036 | 0.15% | 3,568,408 | 1.31% |
| 100 to 1K | 949 | 0.14% | 336,971 | 0.12% |
| 1 to 100 | 685,296 | 99.30% | 1,820,860 | 0.67% |
| Under 1 | 1,526 | 0.22% | 420 | under 0.01% |
| **All** | **690,127** | **100%** | **273,345,514** | **100%** |

Concentration: the largest 10 addresses hold 25.40% of supply, the largest 100 hold 58.06%, the largest 1,000 hold
96.03% and the largest 10,000 hold 99.36%. The median address holds 2.44 THC. 2,356 addresses hold 1,000 THC or more.

Read this with care: an address is not a person. One person or exchange can use many addresses, and most carried over
addresses hold small amounts. The figures describe addresses only.

## A.4 Dormant coins

8,896 addresses holding 63,985,699 THC (23.41% of supply) had not moved since 2019 on the old chain. They are carried
over like every other address. 27 of the largest 100 addresses are dormant (23,731,224 THC).

Old style coins must move into a post quantum vault before the backstop: block 2,960,000 (about three years after
launch, and never before January 1, 2030), or earlier if the public quantum canary coin is ever spent. Unmoved old style coins then stay frozen unless their owner rescues them into a vault by commit and reveal. The schedule is in the code and in doc/hempcoin/QUANTUM_UPGRADE.md.

## A.5 How to check this yourself

* Snapshot transaction ids: tools/verify-genesis/expected_coinbases.txt, enforced by the node
  (src/kernel/thc_snapshot.h).
* After launch: a node started with `-coinstatsindex=1` answers `gettxoutsetinfo muhash 229` with the snapshot total;
  the explorer's open API lists every snapshot output.
* tools/verify-genesis/verify_genesis.py rebuilds every payout from the old chain's coin database at block 3,031,022
  (published on the claude/genesis-proof branch) and compares all 229 payouts with the chain. Result: Appendix M.4.

## Appendix B. How rules change and what happens when something goes wrong

Part of the HempCoin (THC) chain audit, December 2026. DRAFT. Lines marked PROPOSED are policy choices waiting for
the project's sign off.

## B.1 What can never change

* No vote, key or person can ever raise the 300M cap. The cap is in the consensus code and proved for every block
  (audit report section 1).
* There are no admin keys. No person can freeze, move or reverse anyone's coins, and no contract on the chain can
  change block size, gas or fee rules (audit report section 4).
* The only freeze in the rules applies to everyone the same way and is published years ahead: unmoved old style coins
  freeze at the backstop (block 2,960,000 and never before January 1, 2030), or earlier only if the public quantum
  canary coin is spent (appendix A.4).

## B.2 How a rule change happens

A change to the consensus rules needs every node operator to run new software. Nobody can switch it on remotely.

1. The change is written in the open code repository with tests, and described in plain words.
2. It runs first on the Seedling test network, switched on at a fixed future block height so the test network never
   splits.
3. A release is published with checksums. Each rule change switches on at a block height written into that release.
4. Notice before the switch height: at least 48 hours on the test network, and at least 30 days on the main network,
   sent to exchanges, pools and node operators by email and posted on the website and social channels (PROPOSED).
5. The release notes say plainly whether a node that does not upgrade will stop following the chain at that height.

Changes that touch only the wallet or how a node talks to its peers (not consensus) can ship in any release.
Exchanges are told when a release fixes a security problem.

Example from the test network: build 18 switched four rule changes on at block 20,000. Every project node was upgraded
about two days before that height, and testers were told to install before it.

## B.3 Incidents

| Event | What the chain does on its own | What the project does |
|---|---|---|
| No blocks for 5 minutes (most stakers offline) | A connected staking node makes a zero reward rescue block (proof of work, fixed easy target, valid only 300 seconds after the last block) so the chain keeps moving; staking resumes when stakers return | Investigate, post a status note |
| Network split (cable cut, provider outage) | The two sides rejoin by themselves after up to 2,000 blocks (about 17.8 hours) of separation (tested at 600 and 1,500) | Post a status note; advise exchanges to pause deposits until the split heals |
| Split longer than 2,000 blocks | Nodes refuse to rewrite that much history | Publish a manual rejoin procedure; exchanges pause deposits and withdrawals until it is done |
| A node's clock is several seconds off | That node sees new blocks late; a staker with a fast clock has its blocks refused | Node warns its owner; run NTP |
| Security problem reported | n/a | Private report to info@hempcoin.org (subject "Security", see SECURITY.md); fix, release, then publish the finding. Problems inherited from another project (Qtum, Bitcoin Core) are reported to them privately first |
| Quantum canary spent | Every old style coin freezes from the next block; vault coins keep moving | Announce at once; no action can undo it |

Planned before mainnet (not yet in place): an automatic stall alarm that emails the project, more seed nodes on other
providers, published contacts for exchanges, and a status page.

## B.4 Releases

* Every release lists SHA256 checksums of every download; the release tag points at the exact source commit.
* Windows code signing, macOS notarization and reproducible builds (anyone can rebuild the same files) are planned
  for mainnet.


## Appendix C. Compliance facts for exchanges and analytics firms

Part of the HempCoin (THC) chain audit, December 2026. DRAFT. These are technical facts about the chain, not legal
advice or a legal opinion.

## C.1 A public, traceable ledger

* Every transaction, address and amount is public on the chain, as on Bitcoin. The chain has no mixing, no hidden
  amounts, no stealth addresses and no ring signatures.
* Post quantum vault addresses (thc1z, thc1y, thc19, thc1r) are ordinary public addresses. Only the signature type is
  new; they are as traceable as any Bitcoin address.
* An open block explorer with a public API: explorer.hempcoin.org (claims, jackpots, vault totals, the canary and
  migration countdowns, rich list).

## C.2 No one can control funds

* No admin keys, no blacklist and no way for anyone (including the project) to freeze, seize or move a person's coins.
* The only freeze is the published, rule based one for unmoved old style coins (appendix A.4), applied to everyone.
* Supply is fixed by code: at most 300M THC, and nobody receives coins except stakers (block rewards).

## C.3 Wallet messaging (off chain)

The node can relay short wallet to wallet messages, end to end encrypted with post quantum keys (ML-KEM-768 and
ML-DSA-44). Messages carry no value and are never written to the chain. They expire after 7 days, and every message
needs proof of work, with rate limits and size caps to stop spam. Every payment stays on the public ledger.

Planned: a node setting to turn message relay off, so exchange nodes can choose not to carry messages.

## C.4 Smart contracts and other components

* The chain runs Ethereum style smart contracts (from Qtum). Anyone can deploy a contract, including tokens. Tokens
  issued by others are not THC and are not covered by this report.
* THC on Base (a bridge to the Base network) is a separate component with its own security review and threat model
  (bridge/base in the code repository).

## C.5 Blockchain analytics coverage

Exchanges usually need their analytics provider to support a chain before they list it. The project will ask
Chainalysis, Elliptic and TRM Labs to add THC, and will give them node access, the address formats (see the exchange
integration guide) and this report. Status: not yet contacted.

## C.6 What exchanges handle themselves

Customer identity checks, sanctions screening, Travel Rule messages and transaction monitoring are the exchange's
own duties. THC is a standard public ledger, so the usual tools work once an analytics provider supports it.

## C.7 Project facts

* Founded 2013; public fair launch by mining in early 2014. No premine, presale, ICO or outside funding.
* Code: github.com/hempcoin-THC-project/hempcoin (GPLv3 as distributed).
* Contact: info@hempcoin.org (security reports: subject "Security").


## Appendix D. Custody spec: signing and checking vault payments without the node wallet

Part of the HempCoin (THC) chain audit, December 2026. For exchanges and custody providers that build and sign
transactions with their own systems. Every rule here was checked against a real spend made by the node
(test/thc/custody/test_vault_spend_spec.py, 11 of 11), with the hash written from scratch and the signature checked
by a separate verifier.

## D.1 Vault address (thc1z)

* Encoding: bech32m (BIP350), human readable part thc on mainnet (tthc on the test network), witness version 2,
  32 byte program. The address starts with thc1z because z encodes version 2.
* Program: SHA256 of the 1,312 byte ML-DSA-44 public key.
* Output script: 0x52 0x20 followed by the 32 byte program (OP_2, push 32 bytes).

Other vault types use the same encoding with another version: thc1r (version 3, hash vault, SLH-DSA-SHA2-128s),
thc1y (version 4, script vault), thc19 (version 5, cold staking vault).

## D.2 Spending a vault coin

1. Build the transaction as for any SegWit input (version 2, normal sequence and lock time).
2. Signature hash: exactly BIP143 (SegWit version 0) with SIGHASH_ALL, using as script code the output script
   0x52 0x20 <program> (serialized with its length byte 0x22) and the coin's amount in satoshis.
3. Sign the 32 byte hash, in raw digest order, with ML-DSA-44 (NIST FIPS 204, pure, external) and the context string
   "THC quantum vault v1" (20 ASCII bytes). The signature is 2,420 bytes. No sighash byte is added.
4. Witness: two items, the signature then the 1,312 byte public key. The input script stays empty.

A vault input weighs about 976 virtual bytes. Every node checks: exactly two witness items of these sizes, SHA256
of the key equals the program, and the signature verifies over the hash.

## D.3 Worked example and test vectors

* test/thc/custody/vault_spend_example.json: a complete spend with every value in hex: address, program, output script,
  amount, unsigned transaction, BIP143 preimage, signature hash, public key, signature and signed transaction.
* test/thc/custody/vault_verify.c: a short verifier (25 lines) using the ML-DSA-44 code the node ships (PQClean). It checks the
  example's signature, and fails if the hash, the amount or any output changes, or if the hash bytes are reversed.
* test/thc/custody/address_vectors.json: 38 mainnet address vectors (vault, hash vault, cold staking vault, legacy,
  P2SH and native SegWit), valid and corrupted, each with the node's own verdict. All upper case bech32m is valid;
  mixed case, a changed character, a missing character, the testnet prefix and the Bitcoin prefix are all refused.
* The ML-DSA-44 code matches all official NIST test vectors (audit report, checklist item 11).

## D.4 Notes

* Signing is deterministic: the same key and hash always give the same signature.
* Keys: any FIPS 204 ML-DSA-44 implementation works. The node wallet derives vault keys from its HD key by a published
  rule (audit report section 10), so a wallet backup or the 24 vault words recover every vault.
* Coins carried over from the old chain (created in blocks 1 to 229) may only be paid to vault outputs.


## Appendix E. The live test network, measured

Part of the HempCoin (THC) chain audit, December 2026. A fresh node (the published build 19, checksum verified)
synced the live Seedling test network from block 0 on a GitHub server with no connection to the project, then read
every block (.github/workflows/audit-live-network.yml on branch claude/audit). Measured December 17, 2026 at block
16,100. Staking started at block 503, so 15,598 staked blocks were measured.

## E.1 Block times

| Measure | Result |
|---|---|
| Target | 32 seconds |
| Average | 31.9 seconds |
| Median | 24 seconds |
| 95% of blocks within | 92 seconds |
| Longest gap | 336 seconds |
| Gaps over 5 minutes | 3 (the rescue rule that covers such gaps switches on at testnet block 20,000) |
| Blocks with a time earlier than the block before | 0 |

## E.2 Supply

Coins in existence at block 16,100: 60,234,178.6 test THC. That is exactly the 60,200,000 test snapshot plus the
34,178.6 THC the reward rules say were paid. Nothing was created outside the rules.

## E.3 Jackpots against their odds

| Kind | Seen | Expected at the odds | Note |
|---|---|---|---|
| Lucky (1 in 200) | 78 | 78.0 | exact |
| Wild (1 in 2,700) | 2 | 5.8 | a shortfall this size happens about 7% of the time by chance |
| Mega (1 in 27,000) | 2 | 0.6 | two or more happens about 11% of the time by chance |

The test network still uses the first jackpot draw until block 20,000; the new draw and caps were tested separately
(audit report section 2).

## E.4 Who makes the blocks (decentralization)

| Measure | Result |
|---|---|
| Different staking addresses | 6 |
| Share of the three project seed servers | 33.77%, 32.93%, 32.91% (99.6% together) |
| Nakamoto coefficient (fewest stakers that together make more than half the blocks) | 2 |
| Chain forks seen by the fresh node | none |

**Finding (open, before mainnet):** the test network's blocks come almost entirely from the project's own three
servers, so two of them together could control it. That is normal for a project run test network, but mainnet must
start with independent stakers run by different people on different providers. The project's launch plan calls for
3 or 4 launch stakers run by different people on different providers, and for more seed nodes on other providers;
this report will publish the mainnet figures once it runs.


## Appendix F. Security fixes inherited from Bitcoin Core

Part of the HempCoin (THC) chain audit, December 2026. HempCoin builds on Qtum 30.3, which builds on Bitcoin Core
30. Every Bitcoin Core security advisory published up to December 17, 2026 (bitcoincore.org/en/security-advisories)
was checked against the HempCoin code. Advisories fixed before Bitcoin Core 30.0 are in the base code. The ones
below were fixed in Bitcoin Core 30.0 or later and were checked one by one in the source.

| Advisory | What it is | Severity (Bitcoin Core) | HempCoin |
|---|---|---|---|
| CVE-2025-62859 | Block processing stall through a malleated compact block | Medium | Present: the block is checked for tampering before its download state is cleared |
| CVE-2025-62860 | Inbound Tor connections wrongly given whitelist permissions | Medium | Present: inbound onion connections are never whitelisted |
| CVE-2025-62861 | Block making halted by TRUC sibling eviction during a reorg | High | Present: TRUC checks are skipped when transactions return from a disconnected block |
| CVE-2025-46597, -46598, -54604, -54605 | Four low severity issues fixed in Core 30.0 | Low | Present (in the Core 30 base) |
| CVE-2026-117348 | Node stall through one inv message repeating an orphan's id 50,000 times (fixed in Core 30.5) | Medium | **Was affected; FIXED** on the work branch: each announced transaction is handled once per message. Test test_orphan_inv_stall.py: before the fix, 10 such messages tied the node up for 5.5 seconds with waits up to 1.47 seconds; the test requires a worst wait under 0.5 seconds |
| CVE-2026-117350 | Unbounded memory growth through TCP urgent data, Windows and macOS only (fixed in Core 30.4) | Medium | **Was affected; FIXED** on the work branch: an exceptional socket event no longer forces a read while the peer's reads are paused |
| CVE-2026-117349 | Unbounded memory growth from peers that claim to be older than BIP31 (fixed in Core 30.4) | Medium | Not affected: HempCoin refuses every peer older than protocol version 70023 |
| CVE-2026-117346 | Undo file positions stored in 32 bits (fixed in Core 30.4); on Windows the limit is 2 GiB | Low | **Was affected; FIXED** Dec 31 (e5f0bb4): positions stored in 64 bits, Windows uses 64 bit file calls; on-disk format unchanged |

Plan: bring in all Bitcoin Core 30.x security patches with every HempCoin release from now on, and recheck this table
before mainnet. Problems found in inherited Qtum code are reported to the Qtum developers privately first (one so far,
X-1 in the findings table).


## Appendix G. Software supply chain

Part of the HempCoin (THC) chain audit, December 2026.

## G.1 How a release is built

* Every download is built on GitHub's servers from the public source (.github/workflows/hempcoin-release.yml), never on
  a developer's computer. Windows and Linux are built from bundled libraries (depends/), macOS likewise.
* Each release lists SHA256 checksums, and its tag points at the exact source commit.
* Before any Windows release is published, the Windows build checks its post quantum signature code against the NIST
  test vectors on a real Windows machine; a mismatch stops the release.
* The Linux node must need nothing but the standard C and math libraries, or the build stops.
* GitHub actions used by the release are pinned to exact commits (from the next release on), so a changed action
  cannot slip into a build.

## G.2 Findings

| # | Finding | Status |
|---|---|---|
| G-1 | The release branch (claude/seedling) has no protection rule: any push to it publishes new wallets with no second approval | FIXED Dec 31: ruleset "Release branches: owner approval" on claude/seedling and claude/mainnet (no direct or force pushes, no deletion, pull request required; the owner merges) |
| G-2 | GitHub actions were referenced by version label, which their publisher can move | FIXED: pinned to exact commits |
| G-3 | Linux downloads carried the node with full debug information and left it out of the inner checksum list (finding A-5) | FIXED in the release workflow |
| G-4 | Two libraries in the Linux wallet's window toolkit are old: expat 2.4.8 and FreeType 2.11.0 (FreeType before 2.13.1 has CVE-2025-27363). They only read the computer's own font settings and font files, are not in the node, and are not used by the Windows or macOS builds | FIXED Dec 31: build uses expat 2.11.0 and FreeType 2.14.3. At run time the Linux wallet uses the computer's own FreeType and fontconfig (same as Bitcoin Core), kept current by system updates |
| G-5 | Builds can not yet be reproduced byte for byte by outsiders; Windows builds are not code signed and macOS builds are not notarized | Reproducible builds FIXED (R3-6). Windows signing READY in the mainnet workflow (Microsoft Artifact Signing, doc/hempcoin/WINDOWS_SIGNING.md); turns on once the owner's signing account is set up. macOS notarization deferred by the owner |

## G.3 Bundled libraries (software bill of materials)

| Library | Version | Used by | License |
|---|---|---|---|
| OpenSSL | 3.5.10 (long term support) | node and wallet | Apache 2.0 |
| Boost | 1.88.0 | node and wallet (headers) | Boost |
| libevent | 2.1.12 | node and wallet | BSD 3 clause |
| GMP | 6.3.0 | node and wallet | LGPL 3 or GPL 2 |
| SQLite | 3.46.1 | wallet database | public domain |
| ZeroMQ | 4.3.5 | node notifications | MPL 2.0 |
| Cap'n Proto | 1.2.0 | build support | MIT |
| Qt | 6.7.3 | wallet window | LGPL 3 |
| qrencode | 4.1.1 | wallet QR codes | LGPL 2.1 |
| expat 2.4.8, FreeType 2.11.0, fontconfig 2.12.6, libxcb and its utilities, libxkbcommon 0.8.4, libXau 1.0.9, xcb-proto 1.15.2, xproto 7.0.31 | as listed | Linux wallet window only | MIT style, FreeType License |
| systemtap | 4.8 | tracing headers only | header only |

Code kept inside the source tree: libsecp256k1 (MIT), LevelDB (BSD), PQClean ML-DSA and ML-KEM (public domain, CC0),
slhdsa-c SLH-DSA (ISC), the Ethereum engine evmone and cpp-ethereum (Apache 2.0 and GPL 3), blst (Apache 2.0),
Crypto++ (Boost). The programs as distributed are GPL 3 (audit report section 10).


## Appendix H. The project's servers and websites, checked from outside

Part of the HempCoin (THC) chain audit, December 2026. Checked from a GitHub server with no access to the project's
machines (.github/workflows/audit-ports.yml and audit-live-network.yml on branch claude/audit), December 17, 2026.

## H.1 Open ports on the project's five servers

TCP ports 1 to 10,000 plus the node ports (36777, 36778, 36877, 36878) were scanned.

| Server | Open | Node RPC ports (36778, 36878) |
|---|---|---|
| seed1, seed2, seed3 | SSH (22), testnet peers (36877) | blocked |
| explorer | SSH (22), web (80, 443), testnet peers (36877) | blocked |
| play | SSH (22), web (80, 443) | blocked |

Nothing else is reachable. On every server the node's RPC port listens only on the machine itself, SSH accepts keys
only (no passwords) behind fail2ban, and a firewall allows only the ports above (project server checks, December 13).
Operating system security updates were installed on all five on December 16.

## H.2 Websites

| Site | TLS 1.0 and 1.1 | TLS 1.2 and 1.3 | Certificate valid until | http redirects to https |
|---|---|---|---|---|
| hempcoin.org | refused | accepted | April 15, 2027 | yes |
| explorer.hempcoin.org | refused | accepted | March 11, 2027 (renews itself) | yes |
| play.hempcoin.org | refused | accepted | March 10, 2027 (renews itself) | yes |

## H.3 Findings

| # | Finding | Status |
|---|---|---|
| W-1 | None of the three sites sends the standard browser protection headers: Strict-Transport-Security, Content-Security-Policy, X-Frame-Options and X-Content-Type-Options | FIXED on hempcoin.org on December 18, 2026 (HTTPS only with HSTS, a content security policy tested on all pages, and the frame, sniffing, referrer and permissions headers). OPEN on explorer.hempcoin.org and play.hempcoin.org |
| W-2 | The explorer and play servers show their web server version | FIXED Dec 31: server_tokens off on the explorer and play servers; both now answer "Server: nginx" with no version |
| W-3 | SSH is reachable from the whole internet (keys only) | Acceptable; a cloud firewall rule limiting SSH to known addresses would remove it |


## Appendix I. Deposit safety and running a node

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


## Appendix J. Token classification analysis: is THC a security?

Part of the HempCoin (THC) chain audit, December 17, 2026 (second pass: hemp law, payments outside hemp, bridge fee, website wording, scope).

**What this is, and what it is not.** This is the project's own legal analysis, prepared with AI help in the format an
exchange's legal team uses to review a token. It is **not a legal opinion**. No lawyer wrote it, reviewed it or
signed it, and no exchange or regulator has endorsed it. Exchanges do their own legal review of every asset. Some ask
for a memo from outside U.S. counsel as well; this document is built so a licensed lawyer can check it against the
sources and adopt it, change it or reject it with far less work than starting from nothing. Nothing here is legal,
tax or investment advice to anyone.

Every fact below comes from the chain's code, the snapshot data or the project's records. Section J.2 lists them.
Every legal source is a public document listed in J.13. Where we are unsure, we say so.

## J.1 Summary

| Question | Our view | How confident | What could change it |
|---|---|---|---|
| Is THC a security under U.S. federal law? | No. It fits the SEC's 2026 description of a digital commodity. | Fairly confident | Project promises about profits, a project treasury, or the project running most of the network after mainnet |
| Was the 2014 launch a securities offering? | No. It was a public mining launch with no sale by the project. | Confident, if the project's records hold | Evidence of a presale or of coins sold by the founder with promises |
| Is the carry over to the new chain a securities offering? | No. Address owners pay nothing and get the same asset on a new ledger. | Fairly confident | A requirement to pay or do something for the project to receive coins |
| Are staking rewards securities? | No. They are protocol staking rewards paid by the rules. | Confident | A project run staking service that decides for customers when and how much to stake |
| Are jackpot blocks a lottery? | No. Nothing is paid to enter. | Fairly confident | Selling tickets, entries or "jackpot cards" for money |
| Is the project a money transmitter? | No, as long as it never holds or moves other people's coins. | Fairly confident | Running the Base bridge or any custodial service itself |
| Can THC be listed in the EU? | Yes, with a MiCA white paper notified by a legal person or by the exchange. | Confident about the rule; the filer is open | Project has no legal entity today |
| Did the old website's payment pitch outside hemp create risk? | Yes. Adult use sales above the hemp limit are still federally illegal outside state medical programs, so offering payments to those sellers invites money laundering questions. | Confident | Removing the pitch, or limiting it to lawful hemp and medical licensees with a lawyer's review |
| Biggest open legal risk | The 55.8M THC from the old Bittrex exchange wallet that the snapshot spreads to everyone. The owner has decided to keep the spread (J.10); notice sent to Bittrex's estates, no objection as of December 17, 2026. | Moderate, lowered by the written notice | A claim from a Bittrex estate or its former customers |

The rest of this appendix explains each answer and shows the work.

## J.2 Facts relied on

1. **Launch.** HempCoin was created in November 2013 and launched publicly on BitcoinTalk in March 2014 by mining. The
   project's records show no premine, no presale, no ICO and no outside funding. (Whitepaper, section 01; Appendix C.7.)
2. **History.** THC later moved to a PIVX based proof of stake chain with the same supply, then in May 2019 to a Komodo
   asset chain where owners imported their old keys. Komodo's notaries last recorded that chain on January 7, 2026, at block 3,031,350. The snapshot is block 3,031,022, a block Komodo itself notarized (Appendix M).
3. **The new chain.** A fork of Qtum 30.3 (Bitcoin Core 30 based), adding post quantum vault addresses. Public testnet
   since December 2026; mainnet not yet launched.
4. **Carry over.** All 273,345,514.07657541 THC in the snapshot go to 690,127 addresses in blocks 1 to 229. Owners
   keep their own keys and claim by moving coins into a vault they control. No one is asked to pay, register or prove
   identity. (Snapshot file sha256 b7504fd3…b91a.)
5. **The pool.** 71,553,543.69 THC (26.18% of the new supply) from four sources is spread across all other addresses
   in proportion to balance: the old exchange wallet (55,816,211.39), a rewards pool (9,448,315.91), a reserve wallet
   (3,747,740.50) and old contract balances (2,541,275.90). The founders reward wallet from the Komodo era is part of
   the pool. Seven locked deposits in old rewards contracts (3,700,010 THC) went back to their depositors instead.
6. **No allocation to anyone.** No team, founder, investor, foundation or treasury allocation exists on the new chain.
   After the snapshot, new coins come only from block rewards to whoever stakes. (Appendix A.)
7. **Fixed rules.** Supply cap 300M. No vote, key or person can ever raise the 300M cap. No admin key, no blacklist,
   no way for anyone to freeze or move a person's coins, except the published rule based freeze of unmoved old style
   coins (Appendix A.4), which applies to everyone equally.
8. **Rewards.** 0.9 THC per staked block, halving every 7,884,000 blocks, plus jackpot blocks at fixed odds and caps.
   Staking needs no permission and no minimum beyond normal coin maturity. Fees go to stakers.
9. **Code.** Open source (GPLv3 as distributed) at github.com/hempcoin-THC-project/hempcoin. Anyone can run a node,
   stake, or fork the code.
10. **The project.** Led by its founder, Tim Renzetti. No legal entity is listed on the website today. The project
    does not sell THC, take money from buyers, run an exchange or hold user coins.
11. **Testnet block making.** On the testnet the project's three servers make about 99.6% of blocks (Appendix E).
12. **Planned items.** The whitepaper roadmap lists a phone wallet, wrapped THC on Base and Solana, "Exchange
    listings", and HempTRAC (hemp compliance records). The whitepaper states it is not an offer and makes no promise
    about the value of THC.

If any of these facts is wrong, the conclusions that rest on it may be wrong too.

## J.3 United States: securities law

### J.3.1 The rules that apply today

The test for an investment contract is still *SEC v. W.J. Howey Co.*, 328 U.S. 293 (1946): an investment of money,
in a common enterprise, with an expectation of profits from the efforts of others.

On March 17, 2026 the SEC published a Commission level interpretation of how the securities laws apply to crypto
assets (Release No. 33-11412, file S7-2026-09), and the CFTC joined it. It sorts crypto assets into five groups:
digital commodities, digital collectibles, digital tools, stablecoins and digital securities. Only the last group is a
security by nature. It replaced the SEC staff's 2019 "Framework for Investment Contract Analysis of Digital Assets".

Two limits matter:

* It is an interpretation, not a rule or a statute. A later Commission can change it, and courts are not bound by it.
* An asset in a non security group can still be sold as part of an investment contract. Classification looks at
  economic reality and can change as facts change.

Congress has not settled the question. The House passed the CLARITY Act in July 2025, but on September 15, 2026 the
Senate failed to take it up, 49 to 50, short of the 60 votes needed. A new Congress starts in January 2027.

### J.3.2 Does THC fit the description of a digital commodity?

The release describes a digital commodity as an asset that is tied to and gets its value from the programmatic
operation of a functional crypto system, with no built in economic rights such as passive yield or a claim on a
business's income, profits or assets.

| Feature in the release | THC | Fits? |
|---|---|---|
| Tied to a crypto system's programmatic operation | THC is the native coin: it pays fees, is the stake that makes blocks and is the reward the rules create | Yes |
| The system is functional | The chain runs; the testnet makes blocks, moves coins and enforces every rule (Appendix E). Mainnet is not yet live | Yes for the design; mainnet must launch working |
| No right to a business's income, profits or assets | Holding THC gives no claim on anyone. There is no business revenue to share | Yes |
| No passive yield | Staking rewards come only from taking part in block making, which the SEC treats as protocol staking (J.3.5). Simply holding THC earns nothing | Yes |
| Value from the system and from supply and demand | No project revenue, buyback, burn by the project or treasury affects value. Supply follows fixed rules | Yes |

Our view: THC fits the description of a digital commodity. The closest examples the SEC names in that group include
Bitcoin and Dogecoin, both proof of work coins with fair launches. THC's launch history is of the same kind.

### J.3.3 Howey, one transaction at a time

The question is asked about transactions, not about a coin in the abstract. These are the transactions that matter.

**(a) The 2014 launch.** Coins were created by mining, by anyone who ran the software. The project's records show no
sale of coins by the project and no money raised. With no investment of money paid to the project, the first Howey
element fails. *Risk:* weak records from 2013 and 2014. Keep any archive of the BitcoinTalk launch thread and early
announcements.

**(b) Later trading on exchanges, 2014 to 2023.** Buyers paid other sellers on exchanges, not the project. Under the
release, statements count only if the issuer made or authorized them and buyers saw them before or when they bought.
*Risk:* any old project statements that promised price growth, listings or profits. The project should collect and
review its old announcements, social posts and website copies, and be ready to show them.

**(c) The Komodo era rewards contracts, 2019 to 2026.** Users locked THC in on chain contracts to earn rewards.
Arrangements where people hand over coins to earn a return are the kind regulators look at most closely. What helps:
the contracts were on chain programs, they are closed, all 7 locked deposits were returned in full, and the new chain
has no such program. *Open:* who set the reward rates and who funded the rewards. A lawyer should look at this.

**(d) The carry over to the new chain.** Address owners pay nothing and do nothing for the project to receive their coins.
Claiming means moving coins into a vault the owner controls, and the small network fee goes to stakers, not to the
project. The release says an airdrop is outside the securities laws when recipients give the issuer no money, goods,
services or other consideration, and it covers airdrops to holders of another specified asset. The carry over is
closer still to a plain continuation: the same asset, the same balances in proportion, on a new ledger. No investment
of money, so no investment contract.

**(e) The pool spread.** Every address receives the same proportional increase, about 1.355 times. No one pays for
it, so it is not a sale. The securities question is easy here. The property question is not (J.10).

**(f) Staking rewards.** See J.3.5.

**(g) Buying THC on an exchange after mainnet.** The buyer pays a seller, not the project. The project does not sell
THC, holds no treasury that profits from price, and promises no work that would make THC rise in value. The question
left is whether buyers reasonably expect profits from the project's efforts. Section J.3.4 deals with that.

### J.3.4 "Efforts of others": the real test

The release says expectations of profit come from explicit promises of essential managerial work by the issuer, and
that detailed roadmaps with milestones and funding are more likely to create them, while vague plans likely will not.
It also says an investment contract ends once the promised essential work is done or is plainly abandoned, though
the issuer stays responsible for anything it did wrong before.

What points away from "efforts of others":

* **No one profits from the project's work except the people who own THC.** The founder has no allocation. The Komodo era founders
  reward wallet is spread to every carried over address with the rest of the pool. No treasury exists.
* **No one can steer the coin.** No admin key, no vote that can raise the cap, no ability to freeze or seize, no fee
  that flows to the project. The rules run without the project.
* **The essential work is done before mainnet.** The chain, the wallet and the claim are built and tested. After
  launch the network runs by its rules; further work (a phone wallet, a Ledger app) improves convenience and is the
  sort of ongoing, non essential work the release says does not keep an investment contract alive.
* **Open source.** Anyone can run, stake, audit or fork it.
* **Written disclaimers.** The whitepaper says it is not an offer and makes no promise about value.

What points toward it, and must be fixed:

1. **Block making after mainnet.** On the testnet the project's own servers make about 99.6% of blocks. If mainnet
   looks like that, a regulator could say the network depends on one team. Mainnet should launch with independent
   stakers, and the project should publish its own share of blocks and a plan to shrink it. (Finding N-1.)
2. **"Exchange listings" on the roadmap.** In past SEC cases, promises to get a token listed were treated as a sign
   that buyers were told to expect profit. Remove it from the roadmap or reword it as a plain technical item
   ("exchange integration guide published").
3. **HempTRAC.** A project run business service whose success is presented as a reason THC will be used or worth
   more looks like "efforts of others". Keep HempTRAC described as a separate service that uses the chain, never as a
   source of demand or value for THC.
4. **Commodity claims.** The whitepaper says the launch is what regulators "read as a commodity style coin". A third
   party profile says THC is in an "exclusive commodity class". No regulator has classified THC. Remove both.
   Suggested wording: "The project believes THC fits the description of a digital commodity in the SEC's March 2026
   interpretation. This is the project's own view; no regulator has ruled on THC."
5. **Word choice.** Avoid "bonus" and "returned to holders" for the pool (say "spread to every carried over address
   in proportion to its balance"). Never talk about price, gains or returns in public copy, which is already a
   project rule.

### J.3.5 Staking and cold staking vaults

In May 2025 SEC staff said protocol staking is not a securities transaction, and the 2026 release adopted that view at
the Commission level. It covers self staking with one's own coins, staking through a third party where the owner keeps
the keys, and custodial staking where the custodian does not decide whether, when or how much to stake.

THC staking fits:

* **Self staking.** Owners stake their own coins in their own wallet. The rules, not the project, set the reward.
* **thc19 cold staking vaults.** The owner keeps the spending key and gives a staking key to a staking node. The
  staking node cannot move the coins. This is staking through a third party with the owner keeping control.
* **Jackpot blocks.** They are part of the reward schedule in the rules, with fixed odds and caps, paid only for making
  blocks. They do not change the analysis.

*Limit:* if the project, or anyone, runs a staking service that takes custody and decides when and how much to stake
for customers, that service falls outside the release and needs its own review. The project runs none today.

## J.4 United States: commodity law

Because THC fits the SEC's digital commodity description, it is most likely a commodity under the Commodity Exchange
Act, and the CFTC joined the 2026 release. Practical effects: the CFTC's fraud and manipulation powers apply to THC
markets. Anyone running a futures or leveraged THC market needs CFTC compliance. The project must never make false or
misleading statements about THC, which would be fraud under either law.

## J.5 United States: money transmission (FinCEN)

FinCEN's 2019 guidance (FIN-2019-G001) says the person who accepts value from one person and moves it to another is a
money transmitter, and that this is judged by activity, not labels. Under it:

* **Writing and publishing the software** does not make the project a money transmitter.
* **Wallets where users hold their own keys** (unhosted wallets) are not money transmission. The THC wallet is one.
* **Staking with one's own coins** is use for one's own account, not transmission.
* **The faucet** hands out testnet coins with no value.

*Open item, the Base bridge.* Wrapped THC on Base is run by a relayer and a cosigner (bridge/base threat model). Each
redemption costs the user 0.05 THC. In the code (bridge/base/relayer/bridge.js) that amount pays the HempCoin network
fee for the release, which goes to stakers; any unused part stays in the bridge vault as savings for larger fees
later. The operator is never paid from it. The bridge page does not name the operator. A bridge operator that accepts
THC from users and sends wrapped tokens back may be a money transmitter, and state money transmission laws may apply
too, even with no fee. The owner's decision (December 17, 2026): the operator keeps nothing, and savings above a small
working amount are burned, so no one earns from the bridge; the bridge stays closed to the public until its operator
and registration question is reviewed. The wrapped token itself is a redeemable receipt for THC, which the SEC's 2026
release treats as outside the securities laws when the underlying asset is not a security. Before the bridge carries mainnet coins, a lawyer should review who operates it and
whether registration is needed. Until then the project should not operate it for the public.

## J.6 Lottery and gambling

A lottery needs three things: a prize, chance and consideration (payment to enter). Jackpot blocks have a prize and
chance, but no one pays to enter: a staker's coins are not spent or put at risk, and stakers who do not win lose
nothing. With no consideration, it is not a lottery under the usual U.S. test.

*Care points:* never sell entries, tickets or anything tied to jackpot odds. The roadmap item "jackpot cards" must not
involve payment for a chance at a prize. Some app stores and countries treat the words "jackpot", "lucky" and "mega"
as gambling marketing; public copy can say "bonus blocks" where that matters. The consensus rule names do not need to
change.

## J.7 Sanctions

The chain cannot block addresses, the same as Bitcoin. Sanctions duties fall on people and businesses, not on code:
exchanges screen their customers, and the project must not knowingly deal with sanctioned persons in anything it runs
(the website, faucet, any future bridge). The public ledger lets analytics firms trace THC once they support it
(Appendix C.5).

## J.8 Hemp law and the "THC" name

**Hemp law changed this year.** The 2018 Farm Bill made hemp (the plant with no more than 0.3% delta 9 THC) legal to
grow federally. Congress narrowed that definition in November 2025. The ban on synthetic and artificial THC type compounds in hemp goods took effect November 12, 2026, and a later law moved the new total THC limit and the 0.4 mg per
container cap to December 11, 2026. Hemp grown for fiber, grain and lawful products is still legal; most intoxicating
"hemp derived" THC products are not. HempTRAC, which keeps records for licensed growers, should be described only for
lawful hemp.

**Products above the hemp limit are still federally controlled.** Since April 2026 only FDA approved drugs and products under a qualifying state medical license are in Schedule III; adult use products above the hemp limit remain in Schedule I. A broader
rescheduling hearing has been held but no final decision has followed.

**What this means for the website.** The old home page invited payment processors to offer a low cost payment option to sellers outside lawful hemp, showed a payment gateway for that trade, and named six large companies in it as prospective partners. It did not claim any of them used THC. The December 17 redesign removed all of it. Payments to state licensed adult use sellers are proceeds of activity that is
still federally illegal. Exchanges and banks treat that as a money laundering risk, and an exchange's compliance team
may refuse to list a coin marketed for it. Recommended, and done on December 17: remove the payment pitch and the company names, or
limit it to lawful hemp businesses and say so plainly. Never name a company as a user or partner without its written
agreement.

**The name.** THC (the coin) is not a drug and the project sells no plant products. The ticker shares letters with
tetrahydrocannabinol, so some exchanges, banks and app stores may ask. The answer: THC is a general purpose coin with
a 2014 history; the project sells nothing that grows or that anyone consumes.

## J.9 European Union: MiCA

Under MiCA, THC is a crypto asset other than an asset referenced token or e money token (Title II).

* Seeking admission to trading in the EU requires a MiCA white paper, notified to a national regulator, by a legal
  person. A trading platform can also seek admission on its own initiative, and then the platform takes on those
  duties.
* New form and content rules for these white papers apply from December 23, 2025, and EU exchanges expect them.
* ESMA has said that where a crypto asset has no identifiable issuer, no white paper is required. THC began as a
  community launch, but the upgrade is led by an identifiable person, so the safe course is to assume one is needed.

What the project can do now, at no cost: draft a MiCA format white paper from the whitepaper and this audit, so an
EU exchange or a future project entity can notify it. The project has no legal entity, so it cannot notify one itself
today.

## J.10 Open legal risks, most serious first

**1. The old Bittrex exchange wallet (55,816,211.39 THC, 20.4% of the new supply). Serious.**
An exchange wallet normally holds its customers' coins. Bittrex's U.S. company went through bankruptcy in 2023
(District of Delaware, case 23-10598); its customer claim deadline passed on August 31, 2023, and unclaimed customer
funds were to pay other claims and regulatory fines. Bittrex Global wound down from December 2023. Its Liechtenstein
company is still processing withdrawals and charging monthly fees on unclaimed accounts in 2026, and it converted
smaller coins into ETH claims for its customers from January 2024. Its Bermuda company is in a separate court run
liquidation. So the Bittrex companies have wound down, but their estates still exist and still act for former
customers. Any of them, or former customers, could say the coins in that wallet were theirs.

**Owner's decision (December 17, 2026): keep the spread.** The owner's reasons: Bittrex has wound down and the wallet
has not moved since then; and leaving one address with about 20% of all THC, held by a party no one can identify or
reach, would cast a shadow over the project, because buyers and exchanges would always ask who controls it and whether
it could be sold all at once. That second point is a real listing concern too: exchanges look at how concentrated a
coin is, and a dormant 20% address with no known owner is hard to explain.

The remaining risk is a civil claim to the coins, not a securities issue. Steps that lower it, all at little or no
cost:

* **Written notice before mainnet** to the Bittrex Inc. plan administrator (through the Delaware case), Bittrex Global
  GmbH in liquidation (Liechtenstein) and the joint liquidators of Bittrex Global (Bermuda). The notice gives the
  address, the balance, what the snapshot will do, the mainnet date, and a date by which to reply. Keep every reply,
  or proof that no reply came. **Status: sent December 17, 2026, with replies requested by January 8, 2027. As of
  December 17, 2026 no estate has objected, and the project is proceeding with the spread. The notice commits the
  project not to start mainnet before January 9, 2027.**
* **Full public disclosure:** the address, the balance and the reason, on the Numbers page and in this audit.
* **Accurate words:** say "untouched since Bittrex wound down" and "spread to every carried over address in
  proportion to its balance". Do not say the coins were abandoned or that Bittrex is "gone": its estates still exist.
* **Plan of record: the spread goes ahead.** If a Bittrex estate objects before mainnet, the project will reconsider;
  leaving the coins at their own address is free only before genesis.

**2. The payment pitch outside hemp on the old website (removed December 17). High for listings.** See J.8. Easy to fix: it is website text.

**3. The rewards pool, reserve wallet and contract balances (16.3M THC). Moderate.**
Spreading project controlled wallets to everyone, including the founders reward wallet, helps the securities analysis
because it leaves no treasury. The risk is that someone was promised part of them. The project should confirm from its
records that no person or group has a claim to these coins, and write that down.

**4. Block making concentration after mainnet. Moderate (securities and reputation).** See J.3.4 item 1.

**5. Old public statements. Moderate until checked.** Collect and review old announcements for promises about price,
listings or profits (J.3.3 b and c).

**6. The freeze of unmoved old style coins. Low to moderate.** About three years' notice, a fixed date no earlier than
January 1, 2030, a published reason (quantum risk) and a rescue path for late owners (commit and reveal, into vaults only) make this defensible. It still takes away the use of coins.
Notice should be repeated widely and well before each stage (Appendix B).

**7. No legal entity. Practical.** Exchanges need someone to sign listing agreements, and MiCA needs a legal person.
Forming an entity limits personal liability but makes the project more identifiable as an issuer. This is a choice
for the owner with a lawyer.

**8. No terms of use or privacy policy. Practical.** The website, explorer, faucet and wallet have none. Exchanges and
EU users expect both. The faucet logs IP addresses to limit abuse, which an EU privacy policy must disclose.

**9. Tax. Unknown.** Every carried over address receives about 1.355 times its old balance. Whether any of that is income for its owner
depends on each country's rules. The project should not give tax advice and should say so.

## J.11 Answers to the questions listing teams ask

| Question | Answer |
|---|---|
| Was there an ICO, presale or private sale? | No, according to the project's records. Launched by public mining in 2014. |
| Team, founder or investor allocation? | None. The Komodo era founders reward wallet is spread to every carried over address. |
| Treasury or foundation that holds THC? | None after the snapshot. |
| Who receives new coins? | Only stakers who make blocks, by fixed rules. |
| Can anyone raise the supply? | No. No vote, key or person can ever raise the 300M cap. |
| Admin key, freeze, blacklist, upgrade key? | None. The only freeze is the published rule for unmoved old style coins. |
| Does holding THC pay anything? | No. Rewards are earned only by staking. |
| Does the project earn fees or revenue from THC? | No. Network fees go to stakers. The planned Base bridge charges 0.05 THC per redemption to pay the network fee; the operator keeps nothing and excess savings are burned (J.5). |
| Does the project promise price, returns or listings? | No. Public copy has no price or returns talk; the roadmap wording is being cleaned up. |
| Who runs the network? | Anyone with THC can stake. Testnet is concentrated on the project's servers; mainnet launches with outside stakers. |
| Is the code open and audited? | Open source, GPLv3. In house audit published (this report); self audited, continuing with each build. |
| Is the ledger traceable? | Yes. Fully public, no privacy features (Appendix C). |
| Known legal risks? | Listed in J.10, including the old exchange wallet. |
| EU white paper? | Draft available on request; filer to be agreed. |

## J.12 Actions before mainnet, in order

1. Send the written notices about the old exchange wallet to the three Bittrex estates and keep the replies (J.10 item 1).
2. Confirm in writing that no one holds a claim to the rewards pool, reserve wallet or contract balances.
3. Remove the commodity claims and change the roadmap and pool wording (J.3.4 items 2 to 5). On the website: the
   "Pool Coins Go Back to Holders" heading, "returned" in the FAQ, "exchange listings" in the roadmap and the "Where
   should THC trade first?" poll. On the Buy page, describe swapping on Base with any wallet rather than "the Coinbase
   app", so it does not read as a Coinbase listing.
4. Remove the payment pitch outside hemp and the company names from the home page (J.8, done December 17), and the "Industry
   Validation" list of food companies that "have already invested billions": it borrows other companies' names and
   reads as a reason to expect THC to grow.
5. Line up independent stakers for launch and publish the project's own block share.
6. Collect the project's old public statements from 2014 to 2026 and keep them on file.
7. Keep the Base bridge closed to the public until its operator and registration question is reviewed.
8. Draft a MiCA format white paper.
9. Publish terms of use and a privacy policy for the site, explorer, faucet and wallet.
10. When money allows, ask a U.S. lawyer to review this appendix. Reviewing a finished analysis costs far less than
   writing one.

## J.13 What this analysis does not cover

* **Countries other than the U.S. and the EU.** The UK, Singapore, Japan, South Korea, Hong Kong, Dubai and others
  each have their own rules, and an exchange based there will apply them. Proof of work and proof of stake coins with
  no issuer sales are usually treated like Bitcoin in those places, but that has not been checked here.
* **State securities and money transmission laws** in each U.S. state, including New York, where an exchange needs
  state approval to list a coin.
* **Tax** for the project or for anyone who owns THC.
* **The game (Bud Empire).** Its credits are play credits, not THC, and it is limited to ages 21 and up. If credits
  could ever be bought or cashed out, it would need its own gambling and consumer law review.

## J.14 Sources

* SEC, "SEC Clarifies the Application of Federal Securities Laws to Crypto Assets", press release 2026-30, March 17,
  2026: sec.gov/newsroom/press-releases/2026-30-sec-clarifies-application-federal-securities-laws-crypto-assets
* SEC, Commission interpretation, Release No. 33-11412, file S7-2026-09: sec.gov/files/rules/interp/2026/33-11412.pdf
* SEC Division of Corporation Finance, Statement on Protocol Staking Activities, May 29, 2025, and Commissioner
  Peirce's statement: sec.gov/newsroom/speeches-statements/peirce-statement-protocol-staking-052925
* SEC v. W.J. Howey Co., 328 U.S. 293 (1946)
* DLA Piper, "Senate fails to advance the CLARITY Act", September 22, 2026
* Orrick, "The CLARITY Act Stalls in the Senate", October 2, 2026, and "SEC Issues Interpretive Guidance on Crypto
  Asset Classification", April 3, 2026
* Davis Polk via Columbia Law School Blue Sky Blog, April 6, 2026
* FinCEN, FIN-2019-G001, "Application of FinCEN's Regulations to Certain Business Models Involving Convertible Virtual
  Currencies", May 9, 2019
* Regulation (EU) 2023/1114 (MiCA), Articles 5, 6 and 8, and ESMA questions and answers on white papers
  (esma.europa.eu)
* Coinbase, "Asset legal review" (help.coinbase.com)
* Federal Register 91 FR 22714 (April 28, 2026), DEA final rule on the Schedule III move; American Bar Association, rescheduling status update
* Vicente LLP, note on the federal hemp definition change (effective dates
  November 12 and December 11, 2026); Congressional Research Service Insight IN12620
* Axios, "Crypto customers leave money on the table in Bittrex bankruptcy", September 15, 2023; The Block, "Bittrex
  Global to wind down operations", November 20, 2023
* Project records: whitepaper, snapshot data, Appendices A to I of this audit


## Appendix K. Listing fact sheet

Part of the HempCoin (THC) chain audit, December 17, 2026. One place for the answers an exchange's listing form asks
for. Mainnet figures are the rules in the code; mainnet has not launched yet.

## K.1 The asset

| Item | Answer |
|---|---|
| Name and ticker | HempCoin, THC |
| Type | Native coin of its own layer 1 chain (not a token on another chain) |
| History | Fair launched by mining in March 2014; moved to its own layer 1 in 2026 with every address carried over one to one |
| Consensus | Proof of stake, open to anyone; 32 second blocks |
| Code base | Fork of Qtum 30.3, built on Bitcoin Core 30; open source, GPLv3 as distributed |
| Repository | github.com/hempcoin-THC-project/hempcoin |
| Explorer and API | explorer.hempcoin.org |
| Smart contracts | Yes (Ethereum style, from Qtum). Tokens others issue there are not THC |
| Privacy features | None. Fully public ledger (Appendix C) |
| Admin key, freeze, blacklist | None. Only the published rule based freeze of unmoved old style coins (Appendix A.4) |
| Contact | info@hempcoin.org; security reports with the subject "Security" |

## K.2 Supply

| Item | Answer |
|---|---|
| Maximum supply | 300,000,000 THC, enforced by every node. No vote, key or person can ever raise the 300M cap. |
| Supply at launch | 273,345,514.07657541 THC (the snapshot), in blocks 1 to 229 |
| Expected final supply | About 298.5M THC with the per period jackpot caps counted (298.77M if the caps are ignored, the figure in section 1). Rewards halve every 8 years, so issuance approaches about 25.2M on top of the snapshot. In 2,000 simulated futures of the jackpot draws none reached the cap; the highest reached 25.72M of the room, which is now 26.65M with the new snapshot |
| New coins | Block rewards to stakers only, from block 730 |
| Team, investor, foundation or treasury allocation | None |
| Vesting or unlock schedule | None. No locked allocations exist |
| Coins burned by the protocol | None. Fees go to the block maker |
| Total supply API | explorer.hempcoin.org/api/supply/total (plain number) |
| Circulating supply API | explorer.hempcoin.org/api/supply/circulating (plain number) |

**Issuance schedule.** Expected values, from the reward rules: 0.9 THC per block, lucky blocks (1 in 200) pay 3 times,
wild blocks (1 in 2,700) add 1,000 THC, mega blocks (1 in 27,000) add 9,000 THC, all halving together every 7,884,000
blocks (about 8 years), with caps per period. Expected reward per block in the first era: 1.596 THC.

| Year after launch | Expected supply at year end | Issued that year | Yearly inflation |
|---|---|---|---|
| 1 | 275.72M | 1.57M | 0.57% |
| 2 | 277.29M | 1.57M | 0.57% |
| 4 | 280.44M | 1.57M | 0.57% |
| 8 | 286.73M | 1.57M | 0.55% |
| 10 | 288.31M | 0.79M | 0.27% |
| 16 | 293.02M | 0.78M | 0.27% |
| 24 | 296.17M | 0.39M | 0.13% |
| 32 | 297.74M | 0.20M | 0.07% |
| 40 | 298.53M | 0.10M | 0.03% |

Actual issuance in any year varies with the jackpot draws. On the live testnet the minted total matched the rules to
the coin (Appendix E).

**Circulating supply method, to fix before mainnet.** Today both endpoints return the same number: everything ever
minted. That is right until old style coins can freeze. From the backstop (block 2,960,000 and never before January 1,
2030), or earlier if the canary coin is ever spent, frozen coins can only move again through the rescue path, into vaults, and should be left out of circulating supply until they do. The endpoint should subtract them then, and the method should be published.

## K.3 Distribution at launch

| Balance range | Addresses | THC |
|---|---|---|
| Over 1M | 41 | 120.6M |
| 100K to 1M | 367 | 104.0M |
| 10K to 100K | 912 | 43.0M |
| 1K to 10K | 1,036 | 3.57M |
| 100 to 1K | 949 | 0.337M |
| 1 to 100 | 685,296 | 1.82M |
| Under 1 | 1,526 | 420 THC |

The largest 10 addresses hold 25.40% and the largest 100 hold 58.06%. 8,896 addresses holding 64.0M THC (23.41%) have
not moved since 2019. One address is not one person: many small addresses can belong to one owner, and one exchange
address can hold coins for many people. Details: Appendix A.

**The old exchange wallet.** The 55.8M THC in the old Bittrex exchange wallet is spread to every other carried over
address in proportion to its balance, so no single unknown address holds about 20% of supply (Appendix J.10).

## K.4 Deposits and withdrawals

| Item | Answer |
|---|---|
| Recommended confirmations | 60 (about 32 minutes); 200 for very large deposits |
| Deepest possible reorganization | 2,000 blocks, enforced by every node |
| Coin maturity for staked rewards | 500 blocks |
| Replace by fee | On, as in Bitcoin Core: never credit unconfirmed deposits (Appendix I) |
| Address formats | Legacy (T...), script (b...) and post quantum vaults (thc1z, thc1r, thc1y, thc19). Exchanges can use vaults for hot and cold storage |
| Custody without the node wallet | Byte level signing spec, worked example and 38 address test vectors (Appendix D) |
| Node requirements | Appendix I |
| Integration guide | Exchange integration guide, on the website under Developers |

## K.5 Security and review

| Item | Answer |
|---|---|
| Audit | In house audit published (this report, Appendices A to K). Self audited; the audit continues with each build |
| Bug bounty | Live since December 18, 2026: rules, scope and rewards at hempcoin.org/bounty.html. Rewards in THC, set case by case, paid after mainnet |
| Known open findings | Listed in the findings table, each marked fixed or open |
| Incident and upgrade policy | Appendix B |
| Release process | Built only on GitHub from public source; checksums published; actions pinned (Appendix G) |
| Analytics coverage | Chainalysis, Elliptic and TRM Labs not yet contacted (Appendix C.5) |

## K.6 Legal and compliance

| Item | Answer |
|---|---|
| Securities classification | Project's own analysis: fits the SEC's March 2026 description of a digital commodity. Not a legal opinion (Appendix J) |
| Sale of THC by the project | None, ever, according to the project's records |
| Legal entity | None today |
| EU (MiCA) white paper | Not yet drafted |
| Terms of use and privacy policy | Not yet published |
| Listing fees or market maker agreements | None. The project has no budget for listing fees and no market maker agreement |
| Known legal risks | Appendix J.10 |


## Appendix L. Platform readiness and the audit plan after launch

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
| Never before January 1, 2030 | Backstop freeze at block 2,960,000; circulating supply leaves frozen coins out (K-1). The canary coin is watched all along | Upgrade report |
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


## Appendix M. Proof of the old chain at the snapshot

Part of the HempCoin (THC) chain audit. First published December 18, 2026, and rewritten the same evening, when the
snapshot was moved to a block Komodo itself notarized. This appendix sets out what anyone can check without trusting
the project: records written by Komodo's notaries into the KMD chain, which no one can change, and published copies of
the old chain's data.

> **Why this snapshot.** The launch balances come from the THC chain that Komodo's notaries recorded. Komodo's notaries regularly wrote the fingerprint of a recent THC block into the KMD chain, a public record that nobody, this project included, can change. That record is what lets anyone check the snapshot.
>
> In March 2025 the THC network split in two. Most of the mining moved to a branch that Komodo never recorded. The recorded chain kept going but slowed sharply: about 1,440 blocks a day before the split, about 200 a day after it, and under 100 a day in its last two months, until Komodo's final record on January 7, 2026. The project's old node had followed the unrecorded branch without anyone noticing, so its snapshot was replaced.
>
> The copy used is the public dexstats THC bootstrap, published by the team that ran THC's explorer and Komodo Wallet servers next to Komodo's notaries. Anyone can download the same file and rebuild every balance with the Verify Genesis kit. The snapshot block, 3,031,022, is the last block in that copy that Komodo recorded. The project's own old node and the bootstrap agree to the satoshi at the last block they share, and no balance was set by hand.

## M.1 What is claimed

The 229 opening blocks of the new chain pay out exactly the coins that existed on the old Komodo era THC chain at
block 3,031,022 (hash 01be54d10337c4516a081e999bf7be3b2e60ee61349b12951d9b325ce8b6de54, December 20, 2025), a block
that Komodo's notaries wrote into the KMD chain. Every address is carried over one to one. Nothing was added, dropped
or changed, except that the coins in the old pool wallets were spread across every carried over address in proportion
to its balance and the 7 rewards contract locks went back to the addresses that made them (Appendix A).

## M.2 Why the snapshot moved (finding P-8, closed)

The first snapshot, at block 3,296,715, came from the project's own old node. On December 18 the node's block files
were compared with Komodo's records. Every one of the 9,384 notary records up to THC block 2,974,010 (March 13, 2025)
matches the node's blocks; every one of the 333 records after it names a different block. KMD transaction
46efc80ec3582582a2f16dee999b0d259304c78ef85381e2a6fca7d92dc08173 (KMD block 4,349,550) records block 2,974,010 as
0327b2e2...d527, the node's block. Thirty minutes later, KMD transaction
fb928daaaed5f41c638c4cd1b4141c3a1072f8d83149fefd5e8da11abcbfe2c6 (KMD block 4,349,577) records block 2,974,014 as
060648a9...fc9a; the node has 07793b6b...68f8 there.

So the node had followed a side branch for ten months. Komodo never recorded anything on it after March 13, 2025:
322,705 blocks, about 290,000 THC of block rewards paid to fresh addresses by whoever ran it, and the transfers made
on it. A snapshot built on that branch could not be backed by any outside record. The snapshot was therefore moved to
the chain Komodo notarized. Nobody chose the side branch on purpose; the node followed the longer branch when it synced.

## M.3 The new source and the snapshot block

* **Source.** The public dexstats THC bootstrap (https://eu.bootstrap.dexstats.info/THC-bootstrap.tar.gz; the copy
  downloaded on December 18, 2026 has SHA256 A068309A5E3C9ADEF19A68EAE4F9F6B434BE3D834C4894B1F708B09EC757BE4F;
  the listing on dexstats.info describes an older build of the file). dexstats ran THC's explorer and Komodo Wallet
  servers next to Komodo's notaries.
* **It is the notarized chain.** Its main chain runs to block 3,031,030 (December 21, 2025). Of the 7,773 notary
  records in its block files, 7,772 name exactly its blocks. The one exception is block 2,974,010, which Komodo first
  recorded on the side branch and left thirty minutes later. Eleven notarizations fetched live from the KMD chain, from
  February to December 2025, also match.
* **The snapshot block.** The last block in it that Komodo notarized is 3,031,022: KMD transaction
  c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b, KMD block 4,749,596, December 21, 2025, 15:54 UTC.
  Its OP_RETURN holds that block's hash, the height and "THC".
* **The last 8 blocks.** Blocks 3,031,023 to 3,031,030 were undone with the bootstrap's own undo file: 129 outputs
  removed, 90 restored, net 7.2 THC, which is 8 block rewards of 0.9. They held only block rewards, notary bookkeeping
  and staking.
* **After the snapshot.** Komodo's notaries recorded THC for the last time on January 7, 2026, at block 3,031,350
  (KMD transaction 4d2374a7c7e7750f2dd2986622a14f604d7e91cf452a55e6cc1e5ba1f9dcda54). The 328 blocks between the
  snapshot and that date are in no copy the project could find; any transfers made in them are not carried over.

## M.4 Checks, all passed

| Check | Result |
|---|---|
| Two independent sources: the project's old node and the dexstats bootstrap, at the last block both branches share (2,974,009) | Total supply 273,174,502.3771454 THC from both, a difference of 0 satoshis |
| Address by address, the two sources | 93.36% of all coins sit in identical balances; every large difference is a holder moving coins after the split, and the amounts add up exactly |
| The chain rules | After that block both copies grow by exactly 0.9 THC per block plus the founders contract payment every 150th block, to the satoshi |
| Komodo, fetched live | 11 of 11 notarizations name exactly the bootstrap's blocks |
| Founders reward | 6,145 payments (blocks 2,109,300 to 3,030,900), all 6,145 unspent at the snapshot, 2,482,724.99 THC, all in the returned pool |
| Transfers made only on the side branch (would a holder lose a payment?) | Of 332,877 ordinary transactions on the side branch after the split, 10,155 are also on the notarized chain and 313,003 only move coins between the sender's own addresses. The other 9,719 pay someone else: 19,803 THC in all, the largest 141 THC, 9 over 100 THC, none over 500 THC. No holder sent or received a large payment that exists only on the side branch |
| Addresses that drop out | 360,728 addresses exist only on the side branch, almost all holding a single 0.9 THC block reward from a side branch block (566,180.64 THC in all) |
| Rebuild with the Verify Genesis kit from the published coin database | Snapshot fingerprint b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a, total 273,345,514.07657541 THC and 229 of 229 payouts: MATCH |

Launch test, December 18: build 20 (seedling-build-20) on a private mainnet node minted blocks 1 to 229 from the snapshot file; verify_genesis.py --rpc gave 229 of 229 MATCH, the coin total was 273,345,514.07657541 THC in 690,127 outputs, blocks 230 to 729 added no coins, and a proof of work block at 730 was refused, as designed (launch_test_build20_dec18.txt in the proof files). Not covered: a full replay of every block since the chain began.

## M.5 What the snapshot holds

| Item | Result |
|---|---|
| Total at launch | 273,345,514.07657541 THC (27,334,551,407,657,541 satoshis) |
| Carried over addresses | 690,127, in 229 snapshot blocks |
| Rewards contract locks | 7, all returned to the addresses that made them (3,700,010 THC) |
| Pool spread | 71,553,543.69 THC spread across 201,791,970.38 THC of ordinary balances, a factor of 1.3545906389 |
| Founders reward | in the pool, shared with every address; nobody keeps it |

**The largest transfer before the snapshot.** On August 6, 2025, at block 3,016,047, address
RUGkaVv5ifAxBQwidy7AYEY5KpmGm96qqH sent its whole balance, 800,000.50 THC in five coins it had held since late 2024,
to RAEUWNEC5JrrHUJVf2E7asZn1hskKHEaKw: transactions 68a5675cb6fdec7eb3c844650cf84f9f56fb6ce33c5cf723bfd9d82653dd5b1f,
0e7c6919052d616985ec777cfdf2aae60d063b56272fec97b7b66742151aceff and
d29ad81b74e11de136e4891a707c079853f08d73b3728ec4f818c4ff515548b0 (799,979.50 THC plus 11 THC). Every spend is signed
with the holder's own key, on the notarized chain. The new address then staked the coins, which last moved at block
3,031,011. The same signed transactions also appear on the side branch, at block 3,136,747. The project does not know
who holds these addresses, as with any other holder. At launch the address receives 1,083,659.64 THC, the same 1.3546
times every address gets.

## M.6 Proof files (second host)

Published on GitHub, separate from hempcoin.org, in the claude/genesis-proof branch: github.com/hempcoin-THC-project/hempcoin/tree/claude/genesis-proof.
Check downloads with sha256sum -c SHA256SUMS.txt.

| File | What it is | SHA256 |
|---|---|---|
| THC_chainstate_3031030_dexstats.tar.gz | The coin database of the dexstats bootstrap, as downloaded | 663da47124fc5f882dc84f8fa559680c96224abfccce946ede2b0bb684455f68 |
| rollback_3031030_to_3031022.json | Undo of its last 8 blocks, from the bootstrap's undo file | 2909621a2753504fa4131fae593b2cf0130647ad65a1816edba6b348cc8c7eb7 |
| thc_snapshot.txt | Every opening balance on the new chain (block, satoshis, script) | b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a |
| snapshot_summary.json | Totals, pool, multiplier and the 7 lock refunds | 690ebb71bf36d39d0932ae848d6a64870f018cbdf1ef1c677635c1a915f1bce9 |
| kmd_records_notarized_snapshot.json | The KMD transactions above, the split evidence and the live checks | d96032250dffe2eac0183c4d60fe9fba1336a10ca874471b52181249c655dd86 |
| kmd_thc_notarizations.json | THC notarizations found in the KMD chain in January 2026 and in monthly samples | 923b3a896338461c35ef0dd8b50eb0dacf7948376e12b78108d6b64111e0cfe2 |
| stress_test_dec18.txt | The checks in M.4, with figures | acaca2c0e9fa757a0ce7970da27823ba3430fc6c23a9f79cbdb6f5aa2028c2db |
| side_branch_superseded/ | The earlier snapshot's files, kept for the record and not used | listed in its own SHA256SUMS.txt |

The tools are in the repository under tools/verify-genesis/ and tools/verify-genesis/kmd_check/: the genesis checker
(which refuses any coin database that is not at block 3,031,022 or the bootstrap tip), a LevelDB reader with its own
Snappy decoder, and the analysis scripts.

## M.7 How to check it yourself

1. Download the coin database and the undo file and confirm their SHA256.
2. Run python3 tools/verify-genesis/verify_genesis.py --chainstate /path/to/chainstate and confirm the three MATCH
   lines. The kit undoes the last 8 blocks for you.
3. Open KMD transaction c7e2ef4a...051b on any KMD explorer and read the THC height and hash in its OP_RETURN output.
4. Anyone with their own old THC node on the notarized chain can roll it back to block 3,031,022 (invalidateblock on
   block 3,031,023) and run step 2 on their own coin database: a match proves the same balances independently.

## M.8 The largest wallet and why it is spread

The largest single balance in the old coin database, 55,816,211.39 THC, sat in the wallet of Bittrex, the exchange
where THC traded from March 2014. Bittrex has since wound down, and according to the project's records the wallet has
not moved since. Rather than carry over one address holding about 20% of all THC with no owner anyone can identify or
reach, the project spreads those coins across every carried over address in proportion to its balance, together with
the old rewards pool, reserve wallet and contract balances. Bittrex's estates were notified in writing on December
17, 2026, with replies requested by January 8, 2027, before mainnet starts (Appendix J.10).

## M.9 Why trackers show a different total

CoinMarketCap shows about 267.6M THC for the old chain, the same figure as the dexstats richlist; that figure stopped
updating when THC left its last exchange, so it predates the snapshot. The launch total above comes from the chain
data itself. Finding P-7 is closed with this note, and the migration notice to the trackers (Appendix L.3) gives the
final total.
