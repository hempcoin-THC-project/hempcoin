// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <crypto/mlkem.h>

#include <cstdint>

extern "C" {
#include <crypto/mlkem768/api.h>
}

namespace mlkem768 {
static_assert(PUBKEY_SIZE == PQCLEAN_MLKEM768_CLEAN_CRYPTO_PUBLICKEYBYTES);
static_assert(SECKEY_SIZE == PQCLEAN_MLKEM768_CLEAN_CRYPTO_SECRETKEYBYTES);
static_assert(CIPHERTEXT_SIZE == PQCLEAN_MLKEM768_CLEAN_CRYPTO_CIPHERTEXTBYTES);
static_assert(SHARED_SIZE == PQCLEAN_MLKEM768_CLEAN_CRYPTO_BYTES);

bool KeyFromSeed(std::span<const unsigned char> seed, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey)
{
    if (seed.size() != KEYGEN_SEED_SIZE) return false;
    pubkey.assign(PUBKEY_SIZE, 0);
    seckey.assign(SECKEY_SIZE, 0);
    return PQCLEAN_MLKEM768_CLEAN_crypto_kem_keypair_derand(pubkey.data(), seckey.data(), seed.data()) == 0;
}

bool Encaps(std::span<const unsigned char> pubkey, std::span<const unsigned char> coins, std::vector<unsigned char>& ciphertext, std::vector<unsigned char>& shared)
{
    if (pubkey.size() != PUBKEY_SIZE || coins.size() != ENCAPS_SEED_SIZE) return false;
    ciphertext.assign(CIPHERTEXT_SIZE, 0);
    shared.assign(SHARED_SIZE, 0);
    return PQCLEAN_MLKEM768_CLEAN_crypto_kem_enc_derand(ciphertext.data(), shared.data(), pubkey.data(), coins.data()) == 0;
}

bool Decaps(std::span<const unsigned char> seckey, std::span<const unsigned char> ciphertext, std::vector<unsigned char>& shared)
{
    if (seckey.size() != SECKEY_SIZE || ciphertext.size() != CIPHERTEXT_SIZE) return false;
    shared.assign(SHARED_SIZE, 0);
    return PQCLEAN_MLKEM768_CLEAN_crypto_kem_dec(shared.data(), ciphertext.data(), seckey.data()) == 0;
}
} // namespace mlkem768
