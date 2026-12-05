// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.
//
// THC quantum vault: ML-DSA-44 (NIST FIPS 204) signatures.

#ifndef BITCOIN_CRYPTO_MLDSA_H
#define BITCOIN_CRYPTO_MLDSA_H

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace mldsa44 {
static constexpr size_t PUBKEY_SIZE = 1312;
static constexpr size_t SECKEY_SIZE = 2560;
static constexpr size_t SIG_SIZE = 2420;
static constexpr size_t SEED_SIZE = 32;

//! Domain separation context bound into every vault signature.
extern const char* const CONTEXT;

//! Verify a signature over msg with the vault context. Never throws.
bool Verify(std::span<const unsigned char> sig, std::span<const unsigned char> msg, std::span<const unsigned char> pubkey);

//! Deterministically derive a key pair from a 32 byte seed (FIPS 204 KeyGen_internal).
bool KeyFromSeed(std::span<const unsigned char> seed, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey);

//! Deterministic signing (FIPS 204, rnd = 0) with the vault context.
bool Sign(std::span<const unsigned char> seckey, std::span<const unsigned char> msg, std::vector<unsigned char>& sig);

//! Context bound into quantum block signatures (vault staking). Distinct from CONTEXT so a
//! transaction signature can never be replayed as a block signature or the other way round.
extern const char* const BLOCK_CONTEXT;

//! Verify or sign with an explicit FIPS 204 context string (at most 255 bytes).
bool VerifyCtx(std::span<const unsigned char> sig, std::span<const unsigned char> msg, std::span<const unsigned char> pubkey, std::span<const unsigned char> ctx);
bool SignCtx(std::span<const unsigned char> seckey, std::span<const unsigned char> msg, std::span<const unsigned char> ctx, std::vector<unsigned char>& sig);

//! Convenience: the same calls with a C string context.
bool VerifyWith(const char* ctx, std::span<const unsigned char> sig, std::span<const unsigned char> msg, std::span<const unsigned char> pubkey);
bool SignWith(const char* ctx, std::span<const unsigned char> seckey, std::span<const unsigned char> msg, std::vector<unsigned char>& sig);
} // namespace mldsa44

#endif // BITCOIN_CRYPTO_MLDSA_H
