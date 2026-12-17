# Appendix F. Security fixes inherited from Bitcoin Core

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
| CVE-2026-117346 | Undo file positions stored in 32 bits (fixed in Core 30.4); on Windows the limit is 2 GiB | Low | **Affected; OPEN.** To be fixed with the rest of the Bitcoin Core 30.4 and 30.5 patches before mainnet |

Plan: bring in all Bitcoin Core 30.x security patches with every HempCoin release from now on, and recheck this table
before mainnet. Problems found in inherited Qtum code are reported to the Qtum developers privately first (one so far,
X-1 in the findings table).
