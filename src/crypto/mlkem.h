// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_CRYPTO_MLKEM_H
#define BITCOIN_CRYPTO_MLKEM_H

#include <cstddef>
#include <span>
#include <vector>

/** ML-KEM-768 (NIST FIPS 203) key encapsulation. All randomness comes from the caller. */
namespace mlkem768 {
static constexpr size_t PUBKEY_SIZE = 1184;
static constexpr size_t SECKEY_SIZE = 2400;
static constexpr size_t CIPHERTEXT_SIZE = 1088;
static constexpr size_t SHARED_SIZE = 32;
static constexpr size_t KEYGEN_SEED_SIZE = 64;
static constexpr size_t ENCAPS_SEED_SIZE = 32;

//! Deterministic key pair from 64 secret bytes.
bool KeyFromSeed(std::span<const unsigned char> seed, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey);
//! Make a shared secret for pubkey using 32 fresh random bytes.
bool Encaps(std::span<const unsigned char> pubkey, std::span<const unsigned char> coins, std::vector<unsigned char>& ciphertext, std::vector<unsigned char>& shared);
//! Recover the shared secret. A bad ciphertext gives a random looking secret (implicit rejection), never an error.
bool Decaps(std::span<const unsigned char> seckey, std::span<const unsigned char> ciphertext, std::vector<unsigned char>& shared);
} // namespace mlkem768

#endif // BITCOIN_CRYPTO_MLKEM_H
