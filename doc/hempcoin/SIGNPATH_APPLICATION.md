# SignPath Foundation application: answers to paste

Apply at https://signpath.org (Apply). The owner fills in and sends the form himself; these are the answers.

**Project name:** HempCoin

**Repository:** https://github.com/hempcoin-THC-project/hempcoin

**Home page:** https://hempcoin.org

**Download page:** https://hempcoin.org/wallets.html (testnet builds: https://hempcoin.org/testnet.html)

**License:** MIT, for all of the project's own code. No dual licensing, no proprietary parts.

**Short description:**
HempCoin (THC) is an open source cryptocurrency, one of the first 30 layer 1s (2013, fair launch, no premine). The
repository holds the HempCoin node and desktop wallet, built on Qtum Core and Bitcoin Core, with post quantum
signatures (NIST FIPS 204 and 205) for every new coin. The wallet lets people hold, send and stake their own coins;
the project never holds user keys.

**What we want signed:** the Windows programs `hempcoin-qt.exe`, `hempcoind.exe` and `hempcoin-cli.exe`, built by
GitHub Actions from this repository (`.github/workflows/hempcoin-mainnet-release.yml`) for each tagged release.

**Already released:** yes. Windows builds of the public Seedling testnet have been released since December 2026, and
mainnet launches January 20, 2027.

**Build process:** fully automated on GitHub Actions from public source. All dependencies are built from source in the
same workflow. Builds are reproducible (fixed build time, deterministic packaging), and each release publishes
SHA256 checksums.

**Fork of another project:** yes, of Qtum Core, which is a fork of Bitcoin Core. The HempCoin team maintains all of
its source files and build scripts, and builds every binary itself; nothing upstream built is signed. Bitcoin Core
signs its own Windows releases.

**Team and roles:** Tim Renzetti (GitHub: hempcoin-THC-project): author, reviewer and approver. Multi factor authentication is on
for GitHub and will be on for SignPath. Changes prepared with AI assistance are reviewed before merge like any other.

**Code signing policy:** https://hempcoin.org/code-signing.html (also CODE_SIGNING_POLICY.md in the repository)

**Privacy:** the node connects only to the HempCoin peer network to send and receive blocks and transactions. No
telemetry, crash reports or analytics.

**Contact:** info@hempcoin.org
