// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.
//
// THC vault staking. Stakes coins held in quantum vaults (ML-DSA-44, NIST FIPS 204).
// The coinstake input is signed with the vault key and the block header carries an
// ML-DSA-44 block signature, so no elliptic curve key is involved anywhere.

#ifndef BITCOIN_NODE_VAULTSTAKER_H
#define BITCOIN_NODE_VAULTSTAKER_H

#include <consensus/amount.h>

#include <string>
#include <vector>

class ChainstateManager;
class CTxMemPool;
class UniValue;

namespace node {

struct VaultStakerStatus {
    bool running{false};
    int vaults{0};
    int coins{0};
    int mature_coins{0};
    CAmount weight{0};
    int blocks_staked{0};
    int64_t last_attempt_time{0};
    std::string last_block_hash;
    std::string last_error;
    std::vector<std::string> addresses;
};

//! Start or extend vault staking with the given 32 byte seeds. Seeds are held in memory only.
//! Returns false and fills error on a bad seed. Thread safe.
bool StartVaultStaking(ChainstateManager& chainman, const CTxMemPool* mempool, const std::vector<std::vector<unsigned char>>& seeds, std::string& error);

//! Stop staking and wipe every key from memory. Safe to call when not running.
void StopVaultStaking();

//! Current state for RPC and the GUI.
VaultStakerStatus GetVaultStakerStatus();

//! Load seeds from a file with one 64 character hex seed per line (# comments allowed).
bool ReadVaultSeedFile(const std::string& path, std::vector<std::vector<unsigned char>>& seeds, std::string& error);

} // namespace node

#endif // BITCOIN_NODE_VAULTSTAKER_H
