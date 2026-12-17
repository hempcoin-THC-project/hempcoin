# Appendix G. Software supply chain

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
| G-1 | The release branch (claude/seedling) has no protection rule: any push to it publishes new wallets with no second approval | OPEN. The owner adds a rule in GitHub that requires his approval for every change to that branch |
| G-2 | GitHub actions were referenced by version label, which their publisher can move | FIXED: pinned to exact commits |
| G-3 | Linux downloads carried the node with full debug information and left it out of the inner checksum list (finding A-5) | FIXED in the release workflow |
| G-4 | Two libraries in the Linux wallet's window toolkit are old: expat 2.4.8 and FreeType 2.11.0 (FreeType before 2.13.1 has CVE-2025-27363). They only read the computer's own font settings and font files, are not in the node, and are not used by the Windows or macOS builds | OPEN, low: upgrade both before mainnet |
| G-5 | Builds can not yet be reproduced byte for byte by outsiders; Windows builds are not code signed and macOS builds are not notarized | OPEN: planned for mainnet |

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
