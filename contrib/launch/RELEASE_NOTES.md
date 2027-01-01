**HempCoin Quantum Harvest mainnet.** The upgrade of HempCoin (THC), live since 2014 with no premine and no ICO, to its own post quantum layer 1.

Every coin moves into a post quantum vault (NIST FIPS 204 and FIPS 205 signatures). Every block is signed with FIPS 204. No vote, key or person can ever raise the 300M cap.

**Launch schedule (UTC)**
* Tuesday January 19, 2027, 16:00: blocks 1 to 229 carry the balances from the old chain, and claiming opens.
* Wednesday January 20, 2027, 16:00: block 230. The rules allow no bootstrap block before this time, and one every 32 seconds after it.
* About 20:26 the same day: block 729, the last bootstrap block. Staking starts at block 730.

**Downloads**
* Windows: HempCoin-mainnet-win64.zip, open hempcoin-qt.exe
* macOS (Apple Silicon, macOS 13 or newer): HempCoin-mainnet-macos.tar.gz. The first time, right click hempcoin-qt and choose Open.
* Linux: HempCoin-mainnet-linux64.tar.gz

Check every download against SHA256SUMS.txt. The builds are reproducible, so anyone can rebuild them from this tag and compare. Windows builds are not code signed yet (signing through SignPath Foundation is being set up): if Windows says it protected your PC, choose More info, then Run anyway, after checking the file. The wallet keeps its files in a "mainnet" folder, so an old 2014 wallet.dat in the HempCoin folder is never touched.

**Security**
* Built on Qtum Core and Bitcoin Core, with the Bitcoin Core 30.4 to 30.6 fixes applied.
* Self audited, every test and finding published: https://hempcoin.org/audit.html. No outside review yet; independent reviewers are welcome, and real findings earn the bug bounty (https://hempcoin.org/bounty.html).
* Nobody from HempCoin will ever ask for your wallet file, keys or 24 words. Get the wallet only from this page or hempcoin.org.

Old style coins freeze at block 2,960,000, and never before January 1, 2030, or earlier if the public quantum canary coin is ever spent. Move them into a vault before then. Details: https://hempcoin.org/readiness.html
