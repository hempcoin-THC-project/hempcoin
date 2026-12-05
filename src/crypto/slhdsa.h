// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.
//
// THC hash vault: SLH-DSA-SHA2-128s (NIST FIPS 205). Security rests on SHA-256 alone.

#ifndef BITCOIN_CRYPTO_SLHDSA_H
#define BITCOIN_CRYPTO_SLHDSA_H

#include <cstddef>
#include <span>
#include <vector>

namespace slhdsa128s {
static constexpr size_t PUBKEY_SIZE = 32;
static constexpr size_t SECKEY_SIZE = 64;
static constexpr size_t SIG_SIZE = 7856;
static constexpr size_t SEED_SIZE = 32;

//! Domain separation context bound into every hash vault signature.
extern const char* const CONTEXT;

//! Verify a FIPS 205 signature with the hash vault context. Never throws.
bool Verify(std::span<const unsigned char> sig, std::span<const unsigned char> msg, std::span<const unsigned char> pubkey);

//! Deterministic key pair from a 32 byte seed. The three FIPS 205 key seeds come from SHA-512 of the seed.
bool KeyFromSeed(std::span<const unsigned char> seed, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey);

//! Deterministic FIPS 205 signing (opt_rand = PK.seed) with the hash vault context.
bool Sign(std::span<const unsigned char> seckey, std::span<const unsigned char> msg, std::vector<unsigned char>& sig);
} // namespace slhdsa128s

#endif // BITCOIN_CRYPTO_SLHDSA_H
