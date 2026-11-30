// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.

#include <crypto/mldsa.h>

#include <cstring>

extern "C" {
#include <crypto/mldsa44/api.h>
}

namespace mldsa44 {
const char* const CONTEXT = "THC quantum vault v1";

static_assert(PUBKEY_SIZE == PQCLEAN_MLDSA44_CLEAN_CRYPTO_PUBLICKEYBYTES);
static_assert(SECKEY_SIZE == PQCLEAN_MLDSA44_CLEAN_CRYPTO_SECRETKEYBYTES);
static_assert(SIG_SIZE == PQCLEAN_MLDSA44_CLEAN_CRYPTO_BYTES);

bool Verify(std::span<const unsigned char> sig, std::span<const unsigned char> msg, std::span<const unsigned char> pubkey)
{
    if (sig.size() != SIG_SIZE || pubkey.size() != PUBKEY_SIZE) return false;
    return PQCLEAN_MLDSA44_CLEAN_crypto_sign_verify_ctx(sig.data(), sig.size(), msg.data(), msg.size(),
        reinterpret_cast<const uint8_t*>(CONTEXT), std::strlen(CONTEXT), pubkey.data()) == 0;
}

bool KeyFromSeed(std::span<const unsigned char> seed, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey)
{
    if (seed.size() != SEED_SIZE) return false;
    pubkey.assign(PUBKEY_SIZE, 0);
    seckey.assign(SECKEY_SIZE, 0);
    return PQCLEAN_MLDSA44_CLEAN_crypto_sign_keypair_seed(pubkey.data(), seckey.data(), seed.data()) == 0;
}

bool Sign(std::span<const unsigned char> seckey, std::span<const unsigned char> msg, std::vector<unsigned char>& sig)
{
    if (seckey.size() != SECKEY_SIZE) return false;
    sig.assign(SIG_SIZE, 0);
    size_t siglen = 0;
    int r = PQCLEAN_MLDSA44_CLEAN_crypto_sign_signature_ctx(sig.data(), &siglen, msg.data(), msg.size(),
        reinterpret_cast<const uint8_t*>(CONTEXT), std::strlen(CONTEXT), seckey.data());
    return r == 0 && siglen == SIG_SIZE;
}
} // namespace mldsa44
