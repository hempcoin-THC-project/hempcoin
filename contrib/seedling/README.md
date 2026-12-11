# Seedling: the HempCoin public testnet

Practice coins, worthless on purpose. Same rules as mainnet (Harvest): post quantum vaults, the claim rule, the canary, vault staking and jackpots.

- Start any HempCoin wallet or node with `-testnet`. Data folder `seedling`, P2P port 36877, RPC port 36878.
- Addresses: vaults start with `tthc1`, old style addresses with `t`.
- Explorer and faucet: https://explorer.hempcoin.org
- Genesis: 00002aa64c2365705c67077ff5475f5f50453d112ed1e378ca3324b6d5254f0e
- Snapshot: block 1 holds the launch coins that seed the staking nodes and the faucet. Block 2 holds 20 practice balances of 10,000 test THC.

## Practice the upgrade
`practice_keys.json` lists 20 published old style keys in the Komodo format, exactly like a real holder's key. Anyone can import one (Import Old Keys, or `importoldkeys`) and claim it into a vault (Claim Old Coins). First come, first served. Once a practice key is claimed it is empty, so use the faucet for more coins.

## Run a node on Ubuntu 24.04
    curl -fsSL https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/seedling/contrib/seedling/install.sh | sudo bash -s -- node

Use `seed` instead of `node` to stake (after `createquantumvault`, fund the vault, then `startvaultstaking`). Then `thc getblockchaininfo`.

## Files
- install.sh: the installer (roles node, seed, explorer). It checks the download against SHA256SUMS.txt.
- seedling_snapshot.txt: the snapshot outputs, used once to mine blocks 1 and 2.
- make_seedling_snapshot.py: rebuilds the snapshot header src/kernel/thc_seedling.h.
- launch_split.py: launch helper that pays many equal coins to one vault, since a coin that stakes then rests 500 blocks.
