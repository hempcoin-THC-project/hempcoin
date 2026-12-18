# HempCoin OG badges

Free, soulbound badges on the THC chain for the people who carried THC forward.

**Genesis Holder** goes to every address paid in the THC genesis snapshot (690,127 addresses). **Old Guard** goes to every address that held coins untouched since 2019 or earlier (8,896 addresses). Any badge claimed before the Day One block also shows "Day One".

Badges can never be sold or moved (ERC-5192). Eligibility is fixed at deployment by a Merkle root built from the public genesis list, so nobody, including the deployer, can add or remove anyone afterward. Artwork and metadata live fully on chain.

## Files

`THCBadges.sol` is the contract. `compile.js` compiles it (`npm install solc@0.8.28`, then `node compile.js`). `THCBadges.json` is the compiled ABI and bytecode. `badge_tree.py` builds the tree and proofs. `badge_tree.bin` is the built tree.

Merkle root: `0x363a42d97dc2c574a2d8c3e948b82813f49693aca840e22c6da227ddbef19d08` (699,023 leaves, rebuilt December 18, 2026 for the notarized chain snapshot)

Anyone can rebuild it from the published genesis list:

```
python3 badge_tree.py build genesis_balances.csv dormant_since_2019.txt badge_tree.bin
```

## Deploy (after launch, once)

Constructor arguments are the root and the last Day One block (for example launch block + 81,000, about 30 days of staking).

```
createcontract <bytecode><root 32 bytes><day one end block as 32 bytes> 4000000 0.0000004 <your T address>
```

Then start the explorer with `--badge-contract <contract address>`. The migration checker then shows every eligible holder the exact command to claim.

## Claim

Look up your old R or new T address in the explorer's migration checker and copy the command. It runs from your own wallet, so the badge goes to the address that held the coins.
