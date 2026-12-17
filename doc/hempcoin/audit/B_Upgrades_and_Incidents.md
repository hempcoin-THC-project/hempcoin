# Appendix B. How rules change and what happens when something goes wrong

Part of the HempCoin (THC) chain audit, December 2026. DRAFT. Lines marked PROPOSED are policy choices waiting for
the project's sign off.

## B.1 What can never change

* No vote, key or person can ever raise the 300M cap. The cap is in the consensus code and proved for every block
  (audit report section 1).
* There are no admin keys. No person can freeze, move or reverse anyone's coins, and no contract on the chain can
  change block size, gas or fee rules (audit report section 4).
* The only freeze in the rules applies to everyone the same way and is published years ahead: unmoved old style coins
  freeze at the backstop (block 9,860,000 and never before January 1, 2037), or earlier only if the public quantum
  canary coin is spent (appendix A.4).

## B.2 How a rule change happens

A change to the consensus rules needs every node operator to run new software. Nobody can switch it on remotely.

1. The change is written in the open code repository with tests, and described in plain words.
2. It runs first on the Seedling test network, switched on at a fixed future block height so the test network never
   splits.
3. A release is published with checksums. Each rule change switches on at a block height written into that release.
4. Notice before the switch height:
   * test network: at least 48 hours (PROPOSED);
   * main network: at least 30 days, sent to exchanges, pools and node operators by email and posted on the website
     and social channels (PROPOSED).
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
