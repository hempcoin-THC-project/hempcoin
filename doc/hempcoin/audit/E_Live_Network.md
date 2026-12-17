# Appendix E. The live test network, measured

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
