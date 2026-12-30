# Appendix K. Listing fact sheet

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
