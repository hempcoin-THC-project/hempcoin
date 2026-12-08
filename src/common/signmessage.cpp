// Copyright (c) 2009-2010 Satoshi Nakamoto
// Copyright (c) 2009-2022 The Bitcoin Core developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <common/signmessage.h>
#include <crypto/mldsa.h>
#include <crypto/sha256.h>
#include <hash.h>
#include <key.h>
#include <key_io.h>
#include <pubkey.h>
#include <uint256.h>
#include <util/strencodings.h>
#include <util/signstr.h>

#include <cassert>
#include <optional>
#include <string>
#include <variant>
#include <vector>

/**
 * Text used to signify that a signed message follows and to prevent
 * inadvertently signing a transaction.
 */
const std::string MESSAGE_MAGIC = SignStr::strMessageMagic;
const char* const VAULT_MESSAGE_CONTEXT = "THC signed message v1";

MessageVerificationResult MessageVerify(
    const std::string& address,
    const std::string& signature,
    const std::string& message)
{
    CTxDestination destination = DecodeDestination(address);
    if (!IsValidDestination(destination)) {
        return MessageVerificationResult::ERR_INVALID_ADDRESS;
    }

    // THC: a vault address (thc1z) is the SHA256 of an ML-DSA-44 public key. The signature carries
    // the public key followed by the FIPS 204 signature of the message hash.
    if (const auto* wu = std::get_if<WitnessUnknown>(&destination); wu && wu->GetWitnessVersion() == 2) {
        auto blob = DecodeBase64(signature);
        if (!blob || blob->size() != mldsa44::PUBKEY_SIZE + mldsa44::SIG_SIZE) return MessageVerificationResult::ERR_MALFORMED_SIGNATURE;
        std::span<const unsigned char> pub(blob->data(), mldsa44::PUBKEY_SIZE);
        std::span<const unsigned char> sig(blob->data() + mldsa44::PUBKEY_SIZE, mldsa44::SIG_SIZE);
        uint256 program;
        CSHA256().Write(pub.data(), pub.size()).Finalize(program.begin());
        const auto& prog = wu->GetWitnessProgram();
        if (prog.size() != 32 || !std::equal(prog.begin(), prog.end(), program.begin())) return MessageVerificationResult::ERR_NOT_SIGNED;
        const uint256 h = MessageHash(message);
        if (!mldsa44::VerifyWith(VAULT_MESSAGE_CONTEXT, sig, std::span<const unsigned char>(h.begin(), 32), pub)) return MessageVerificationResult::ERR_NOT_SIGNED;
        return MessageVerificationResult::OK;
    }

    if (std::get_if<PKHash>(&destination) == nullptr) {
        return MessageVerificationResult::ERR_ADDRESS_NO_KEY;
    }

    auto signature_bytes = DecodeBase64(signature);
    if (!signature_bytes) {
        return MessageVerificationResult::ERR_MALFORMED_SIGNATURE;
    }

    CPubKey pubkey;
    if (!pubkey.RecoverCompact(MessageHash(message), *signature_bytes)) {
        return MessageVerificationResult::ERR_PUBKEY_NOT_RECOVERED;
    }

    if (!(PKHash(pubkey) == *std::get_if<PKHash>(&destination))) {
        return MessageVerificationResult::ERR_NOT_SIGNED;
    }

    return MessageVerificationResult::OK;
}

bool MessageSign(
    const CKey& privkey,
    const std::string& message,
    std::string& signature)
{
    std::vector<unsigned char> signature_bytes;

    if (!privkey.SignCompact(MessageHash(message), signature_bytes)) {
        return false;
    }

    signature = EncodeBase64(signature_bytes);

    return true;
}

uint256 MessageHash(const std::string& message)
{
    HashWriter hasher{};
    hasher << MESSAGE_MAGIC << message;

    return hasher.GetHash();
}

std::string SigningResultString(const SigningResult res)
{
    switch (res) {
        case SigningResult::OK:
            return "No error";
        case SigningResult::PRIVATE_KEY_NOT_AVAILABLE:
            return "Private key not available";
        case SigningResult::SIGNING_FAILED:
            return "Sign failed";
        // no default case, so the compiler can warn about missing cases
    }
    assert(false);
}
