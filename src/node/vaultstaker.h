// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.
//
// THC vault staking. Stakes coins held in quantum vaults (ML-DSA-44, NIST FIPS 204).
// The coinstake input is signed with the vault key and the block header carries an
// ML-DSA-44 block signature, so no elliptic curve key is involved anywhere.

#ifndef BITCOIN_NODE_VAULTSTAKER_H
#define BITCOIN_NODE_VAULTSTAKER_H

#include <consensus/amount.h>

#include <cstddef>
#include <functional>
#include <string>
#include <vector>

class ChainstateManager;
class CTxMemPool;
class UniValue;

namespace node {
/** THC stake splitting: aim for vault coins of about this many THC, and split at most this many pieces per win. */
static constexpr int64_t DEFAULT_STAKE_SPLIT_TARGET{10000};
static constexpr int64_t DEFAULT_STAKE_SPLIT_MAX{100};


struct VaultStakerStatus {
    bool running{false};
    int vaults{0};
    int coins{0};
    int mature_coins{0};
    CAmount weight{0};
    int blocks_staked{0};
    uint64_t full_scans{0};   //!< full UTXO scans since start (between them the coin list follows new blocks)
    int64_t last_attempt_time{0};
    std::string last_block_hash;
    std::string last_error;
    std::vector<std::string> addresses;
};

//! Start or extend vault staking. Each entry is either a 32 byte vault seed (thc1z vault) or a 32 byte
//! stake key seed followed by the 32 byte spend key hash of a cold staking vault (64 bytes in all).
//! Seeds are held in memory only.
//! Returns false and fills error on a bad seed. Thread safe.
//! THC: how many peers the node has. Set by init once the connection manager exists. The vault staker and the
//! rescue miner make no blocks while it returns 0 (regtest excepted), so a node that lost its connection does not
//! build a private chain, and only connected nodes that keep the network going earn rewards.
void SetThcPeerCounter(std::function<size_t()> counter);
//! True when the node may make blocks: it has at least one peer, or it runs on regtest.
bool ThcHasPeersForBlockMaking();

bool StartVaultStaking(ChainstateManager& chainman, const CTxMemPool* mempool, const std::vector<std::vector<unsigned char>>& seeds, std::string& error);

//! Stop staking and wipe every key from memory. Safe to call when not running.
void StopVaultStaking();

//! Current state for RPC and the GUI.
VaultStakerStatus GetVaultStakerStatus();

//! Parse "<seed hex>" or "<stake seed hex>:<spend key hash hex>" into a staking entry.
bool ParseVaultStakeEntry(const std::string& text, std::vector<unsigned char>& out);

//! Load seeds from a file with one entry per line in the format above (# comments allowed).
bool ReadVaultSeedFile(const std::string& path, std::vector<std::vector<unsigned char>>& seeds, std::string& error);

} // namespace node

#endif // BITCOIN_NODE_VAULTSTAKER_H
