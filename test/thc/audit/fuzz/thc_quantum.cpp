// HempCoin audit fuzz targets: post quantum signatures and quantum block signatures.
#include <crypto/mldsa.h>
#include <crypto/slhdsa.h>
#include <primitives/block.h>
#include <test/fuzz/FuzzedDataProvider.h>
#include <test/fuzz/fuzz.h>
#include <test/fuzz/util.h>
#include <validation.h>
#include <script/script.h>

#include <cassert>
#include <vector>

// Any bytes as signature, message and key: must never crash, must reject wrong sizes.
FUZZ_TARGET(thc_pq_verify_any)
{
    FuzzedDataProvider fdp(buffer.data(), buffer.size());
    const bool use_slh = fdp.ConsumeBool();
    const bool exact = fdp.ConsumeBool();
    const size_t sig_len = exact ? (use_slh ? slhdsa128s::SIG_SIZE : mldsa44::SIG_SIZE) : fdp.ConsumeIntegralInRange<size_t>(0, 9000);
    const size_t pk_len = exact ? (use_slh ? slhdsa128s::PUBKEY_SIZE : mldsa44::PUBKEY_SIZE) : fdp.ConsumeIntegralInRange<size_t>(0, 2000);
    std::vector<unsigned char> sig = fdp.ConsumeBytes<unsigned char>(sig_len);
    sig.resize(sig_len);
    std::vector<unsigned char> pk = fdp.ConsumeBytes<unsigned char>(pk_len);
    pk.resize(pk_len);
    std::vector<unsigned char> msg = fdp.ConsumeRemainingBytes<unsigned char>();
    bool ok;
    if (use_slh) {
        ok = slhdsa128s::Verify(sig, msg, pk);
        if (sig_len != slhdsa128s::SIG_SIZE || pk_len != slhdsa128s::PUBKEY_SIZE) assert(!ok);
    } else {
        ok = mldsa44::Verify(sig, msg, pk);
        if (sig_len != mldsa44::SIG_SIZE || pk_len != mldsa44::PUBKEY_SIZE) assert(!ok);
        const bool ok_block = mldsa44::VerifyWith(mldsa44::BLOCK_CONTEXT, sig, msg, pk);
        if (sig_len != mldsa44::SIG_SIZE || pk_len != mldsa44::PUBKEY_SIZE) assert(!ok_block);
    }
    // Random bytes passing a real signature check would mean the scheme is broken.
    assert(!ok);
}

// A real ML-DSA signature, then one change: the changed signature, message or key must never verify,
// and a transaction signature must never pass as a block signature (domain separation).
FUZZ_TARGET(thc_pq_no_forgery)
{
    FuzzedDataProvider fdp(buffer.data(), buffer.size());
    std::vector<unsigned char> seed = fdp.ConsumeBytes<unsigned char>(mldsa44::SEED_SIZE);
    seed.resize(mldsa44::SEED_SIZE);
    std::vector<unsigned char> pk, sk, sig;
    assert(mldsa44::KeyFromSeed(seed, pk, sk));
    std::vector<unsigned char> msg = fdp.ConsumeBytes<unsigned char>(32);
    msg.resize(32);
    assert(mldsa44::Sign(sk, msg, sig));
    assert(mldsa44::Verify(sig, msg, pk));
    assert(!mldsa44::VerifyWith(mldsa44::BLOCK_CONTEXT, sig, msg, pk));
    const int what = fdp.ConsumeIntegralInRange<int>(0, 2);
    std::vector<unsigned char>& target = what == 0 ? sig : what == 1 ? msg : pk;
    const size_t pos = fdp.ConsumeIntegralInRange<size_t>(0, target.size() - 1);
    const unsigned char flip = fdp.ConsumeIntegralInRange<unsigned char>(1, 255);
    target[pos] ^= flip;
    assert(!mldsa44::Verify(sig, msg, pk));
}

// Any block signature field: the size and marker checks and the block signature path must never crash.
FUZZ_TARGET(thc_block_sig)
{
    FuzzedDataProvider fdp(buffer.data(), buffer.size());
    CBlockHeader h;
    h.nVersion = fdp.ConsumeIntegral<int32_t>();
    h.nTime = fdp.ConsumeIntegral<uint32_t>();
    h.nBits = fdp.ConsumeIntegral<uint32_t>();
    h.nNonce = fdp.ConsumeIntegral<uint32_t>();
    const bool shaped = fdp.ConsumeBool();
    size_t len = fdp.ConsumeIntegralInRange<size_t>(0, 6000);
    std::vector<unsigned char> v = fdp.ConsumeBytes<unsigned char>(len);
    if (shaped) {
        const bool cold = fdp.ConsumeBool();
        v.resize(cold ? QUANTUM_COLD_BLOCK_SIG_SIZE : QUANTUM_BLOCK_SIG_SIZE);
        v[0] = cold ? QUANTUM_COLD_BLOCK_SIG_MARKER : QUANTUM_BLOCK_SIG_MARKER;
    }
    h.vchBlockSigDlgt = v;
    (void)h.GetBlockSignature();
    (void)h.GetHashWithoutSign();
    if (h.IsQuantumBlockSig()) {
        CScript out;
        // Random data must never pass as a valid block signature.
        assert(!CheckQuantumBlockSignature(h, &out));
    }
}
