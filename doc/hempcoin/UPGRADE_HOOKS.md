# THC upgrade hooks

THC mainnet starts with room to grow without a hard fork. Two hooks make that possible.

## 1. Reserved vault versions

Address versions 6 to 15 are kept for future vault types, such as a tree vault or one signature for many coins.

- From block 1 the freeze, claim and rescue rules already count these versions as vaults. A future vault type added by soft fork is never frozen, and old coins can be claimed or rescued into it, with no new rule needed for that.
- Until a soft fork gives one of these versions its rules, an output there could be spent by anyone. So nodes never relay or stake a transaction that pays one, and never relay one that spends one. Wallets do not offer them.
- Version 16 is used only by the 32 byte rescue commitment. Any other version 16 output is never relayed.

## 2. Staker signaling

New rules switch on by staker vote, using version bits in the block header (the same method Bitcoin uses).

- A node that knows a new rule sets its bit in every block it stakes, vault stakers included.
- When enough blocks in one period carry the bit, the rule locks in, and it becomes active one period later.
- Nodes that have not upgraded see a warning that unknown new rules are active, and keep following the chain.

Tests: test/thc/test_upgrade_hooks.py.
