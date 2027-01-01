<p align="center"><img src="brand/coin256.png" width="128" alt="HempCoin"></p>

<h1 align="center">HempCoin (THC)</h1>

<p align="center"><b>Since 2014. Now its own layer 1, post quantum from block 0.</b><br>
<a href="https://hempcoin.org">hempcoin.org</a> · <a href="https://hempcoin.org/thc-whitepaper.html">Whitepaper</a> · <a href="https://hempcoin.org/security.html">Security</a> · <a href="https://x.com/thehempcoin">X</a> · <a href="https://t.me/HempCoinOfficial">Telegram</a></p>

---

## Quantum Harvest

Quantum Harvest is the HempCoin upgrade: THC moves from a Komodo asset chain to its own proof of stake layer 1 with smart contracts, built on Qtum 30.3 and Bitcoin Core 30. NIST standard post quantum signatures run from the very first block, and every holder's balance carries over, opened by the same old keys.

| | |
| --- | --- |
| Supply cap | 300,000,000 THC. No vote, key or person can ever raise the 300M cap. |
| Consensus | Proof of stake, 32 second blocks, 8 decimals |
| Post quantum | ML DSA (FIPS 204) vaults by default, SLH DSA (FIPS 205) hash vaults, script and cold staking vaults |
| Smart contracts | Ethereum compatible engine, with an on chain ML DSA verifier |
| Launch | Zero premine, presale, treasury or admin keys. Every Komodo chain balance carries over. |

## Networks

| Network | Name | Status |
| --- | --- | --- |
| Devnet | **Sprout** | Private, used for development and attack testing |
| Testnet | **Seedling** | Public testnet with a bug bounty, live since December 11, 2026 |
| Mainnet | **Harvest** | Bootstrap January 20, 2027; staking from block 730 |

## What is in this repository

| Path | What |
| --- | --- |
| `src/` | The HempCoin node and Qt wallet (Bitcoin Core 30 and Qtum 30.3 base, HempCoin consensus and wallet) |
| `doc/hempcoin/` | [Quantum upgrade notes](doc/hempcoin/QUANTUM_UPGRADE.md), [exchange integration guide](doc/hempcoin/EXCHANGE_INTEGRATION_GUIDE.md), [whitepaper](doc/hempcoin/whitepaper/thc-whitepaper.html) |
| `bridge/base/` | THC on Base: the token contract, the relayer and cosigner services, tests, proofs, [security review](bridge/base/THC_Bridge_Security_Review.md) and [threat model](bridge/base/THC_Bridge_Threat_Model.md) |
| `explorer/` | Block explorer and indexer that runs next to a node |
| `agents/` | MCP server so AI assistants can read the chain, and x402 pay per request in THC |
| `tools/` | Verify Genesis kit, Get Private Keys tool source, Bitcoin anchoring, OG badges, web wallet, Telegram bot |
| `test/thc/` | HempCoin vault, staking, canary and stress tests (the Bitcoin and Qtum suites live in `test/functional/`) |

## Highlights

* **Vaults by default.** New addresses are thc1z post quantum vaults. Old coins move into vaults on their first spend and stay protected after that.
* **Quantum Canary.** A coin at block 729 locked to a public key nobody holds. If it is ever spent, elliptic curve keys have fallen and every old style coin freezes from the next block. Vault coins keep moving.
* **Guarded vaults.** Everyday spending needs an approver, and if keys are lost a set of guardians recovers the coins after a wait. No seed phrase panic, with post quantum keys.
* **Encrypted messaging.** Wallet to wallet messages with ML KEM (FIPS 203), relayed by nodes, never stored on chain, with anti spam proof of work.
* **Scam shield, payment links, sign in with THC, document notary, AI agent payments.**
* **THC on Base.** One for one backed THC on Base, so it works in the Coinbase app, MetaMask, Phantom and Uniswap. Two keys to mint, two signers to release, public proof of reserves.

## Build

The build is the Bitcoin Core CMake build. On Ubuntu 24.04:

```sh
sudo apt install build-essential cmake pkgconf python3 libevent-dev libboost-dev libsqlite3-dev libgmp-dev
cmake -B build
cmake --build build -j$(nproc)
build/bin/qtumd -regtest -daemon        # program names move to hempcoind before the Seedling testnet
```

Add `-DBUILD_GUI=ON` (with Qt 6) for the desktop wallet. Full options: [doc/build-unix.md](doc/build-unix.md).

Run the HempCoin tests:

```sh
build/test/functional/feature_thc_guarded.py
build/test/functional/feature_thc_messaging.py
cd bridge/base && npm ci && npx hardhat test
```

## Security

Read [SECURITY.md](SECURITY.md) to report a problem privately. Every review, finding and fix is published at [hempcoin.org/security.html](https://hempcoin.org/security.html). The code is self audited, with every test and finding published. It has had no outside review yet; independent reviewers are welcome, and real findings earn the bug bounty.

## History

| Year | |
| --- | --- |
| 2014 | HempCoin launches on BitcoinTalk: fair launch, no premine, no ICO. The original code, with its full history, is kept untouched on the [`master`](https://github.com/hempcoin-THC-project/hempcoin/tree/master) branch and the [`genesis-2014`](https://github.com/hempcoin-THC-project/hempcoin/tree/genesis-2014) tag, and still lives at [hempcoin-project/THC](https://github.com/hempcoin-project/THC). |
| Before 2019 | THC moves to a PIVX based proof of stake chain, carrying the supply over |
| 2019 | THC moves to a Komodo asset chain, holders import their keys ([KMD-THC](https://github.com/hempcoin-THC-project/KMD-THC)) |
| 2026 | Quantum Harvest: THC's own post quantum layer 1 |

## Credits and license

HempCoin builds on [Bitcoin Core](https://github.com/bitcoin/bitcoin) and [Qtum](https://github.com/qtumproject/qtum), whose full history is kept in this branch ([Qtum's README](doc/README.qtum.md)), with post quantum code from [PQClean](https://github.com/PQClean/PQClean) and contracts from [OpenZeppelin](https://github.com/OpenZeppelin/openzeppelin-contracts). The Bitcoin Core code is under the MIT license, see [COPYING](COPYING). Qtum is GPLv3 licensed, and the Ethereum engine in `src/eth_client` is under the GNU General Public License version 3, so HempCoin as distributed (the node and wallet programs) is GPLv3. The full source for every release is published here. Other bundled libraries carry their own licenses in their folders: PQClean ML-DSA and ML-KEM (public domain, CC0), slhdsa-c (ISC), libsecp256k1 (MIT), LevelDB (BSD), blst (Apache 2.0) and Crypto++ (Boost style).
