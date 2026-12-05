// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.

#include <crypto/slhdsa.h>

#include <crypto/sha512.h>
#include <support/cleanse.h>

#include <cstring>

extern "C" {
#include <crypto/slhdsa/slh_dsa.h>
}

namespace slhdsa128s {
const char* const CONTEXT = "THC hash vault v1";
static const char* const KEYGEN_TAG = "THC hash vault keygen v1";

static const uint8_t* Ctx() { return reinterpret_cast<const uint8_t*>(CONTEXT); }

bool Verify(std::span<const unsigned char> sig, std::span<const unsigned char> msg, std::span<const unsigned char> pubkey)
{
    if (sig.size() != SIG_SIZE || pubkey.size() != PUBKEY_SIZE) return false;
    return slh_verify(msg.data(), msg.size(), sig.data(), sig.size(), Ctx(), std::strlen(CONTEXT), pubkey.data(), &slh_dsa_sha2_128s) == 1;
}

bool KeyFromSeed(std::span<const unsigned char> seed, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey)
{
    if (seed.size() != SEED_SIZE) return false;
    unsigned char expanded[CSHA512::OUTPUT_SIZE];
    CSHA512().Write(seed.data(), seed.size()).Write(reinterpret_cast<const unsigned char*>(KEYGEN_TAG), std::strlen(KEYGEN_TAG)).Finalize(expanded);
    pubkey.assign(PUBKEY_SIZE, 0);
    seckey.assign(SECKEY_SIZE, 0);
    // FIPS 205 Algorithm 18 with n = 16: SK.seed, SK.prf, PK.seed.
    const int r = slh_keygen_internal(seckey.data(), pubkey.data(), expanded, expanded + 16, expanded + 32, &slh_dsa_sha2_128s);
    memory_cleanse(expanded, sizeof(expanded));
    return r == 0;
}

bool Sign(std::span<const unsigned char> seckey, std::span<const unsigned char> msg, std::vector<unsigned char>& sig)
{
    if (seckey.size() != SECKEY_SIZE) return false;
    sig.assign(SIG_SIZE, 0);
    const size_t n = slh_sign(sig.data(), msg.data(), msg.size(), Ctx(), std::strlen(CONTEXT), seckey.data(), nullptr, &slh_dsa_sha2_128s);
    return n == SIG_SIZE;
}
} // namespace slhdsa128s
