Genesis proof files for Appendix M of the HempCoin (THC) chain audit (hempcoin.org/audit.html#appendix-m). This is not a
software release.

* KMD_THC_chainstate_3296715.zip: the old Komodo era THC coin database (LevelDB chainstate) the new chain's opening
  balances were built from. Its best block is 06f9370f7341ba109ae5503385d776c1c52036ba5f0585b009a980df852aea2f and its
  highest coin height is 3,296,715.
* thc_snapshot.txt: every opening balance on the new chain. Its SHA256 is the value the chain's code is built from.
* kmd_thc_notarizations.json: THC notarizations found on the KMD chain, with KMD transaction ids. The last one found is
  KMD block 4,772,345 (January 7, 2026), recording THC block 3,031,350.
* out_*.txt: results of the analysis scripts in tools/verify-genesis/kmd_check/ on this coin database.
* SHA256SUMS.txt: fingerprints of all files.

Known open finding (P-8): the coin database continues about 265,000 blocks past the last KMD notarization. See
Appendix M.4.

Tools to rerun every check: tools/verify-genesis/ and tools/verify-genesis/kmd_check/ on the claude/next-build branch
of this repository. Check downloads with: sha256sum -c SHA256SUMS.txt

## Supply check between the two copies

THC_chainstate_3011716.zip is a second copy of the old coin database at block 3,011,716. Dump each copy with the reader in tools/verify-genesis/kmd_check on branch claude/next-build, then run supply_total.py from that folder on each dump. Result: out_supply_between_copies.txt (growth equals the chain rules to the satoshi).
