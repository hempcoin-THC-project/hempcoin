// Copyright (c) 2017-2021 The Bitcoin Core developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <consensus/tx_verify.h>

#include <chain.h>
#include <coins.h>
#include <consensus/amount.h>
#include <consensus/consensus.h>
#include <consensus/validation.h>
#include <primitives/transaction.h>
#include <script/interpreter.h>
#include <util/check.h>
#include <util/moneystr.h>
#include <chainparams.h>
#include <util/strencodings.h>
#include <crypto/sha256.h>
#include <hash.h>
#include <script/solver.h>
#include <sync.h>

#include <atomic>
#include <optional>

static Mutex g_canary_mutex;
static std::vector<unsigned char> g_canary_pubkey GUARDED_BY(g_canary_mutex) = ParseHex(THC_CANARY_PUBKEY_HEX);

void SetThcCanaryPubkeyForTesting(const std::vector<unsigned char>& pubkey)
{
    LOCK(g_canary_mutex);
    g_canary_pubkey = pubkey;
}

CScript ThcCanaryScript()
{
    LOCK(g_canary_mutex);
    return CScript() << g_canary_pubkey << OP_CHECKSIG;
}

CMutableTransaction ThcCanaryCoinbase(int height)
{
    CMutableTransaction tx;
    tx.version = 2;  // fixed here so the canary outpoint never depends on a code default
    tx.vin.resize(1);
    tx.vin[0].prevout.SetNull();
    tx.vin[0].scriptSig = CScript() << height << OP_0;
    tx.vout.emplace_back(0, ThcCanaryScript());
    tx.nLockTime = static_cast<uint32_t>(height - 1);
    return tx;
}

COutPoint ThcCanaryOutpoint(int height)
{
    static int cached_height = -1;
    static CScript cached_script;
    static COutPoint cached;
    static Mutex cs;
    const CScript script = ThcCanaryScript();
    LOCK(cs);
    if (cached_height != height || cached_script != script) {
        cached = COutPoint(CTransaction(ThcCanaryCoinbase(height)).GetHash(), 0);
        cached_height = height;
        cached_script = script;
    }
    return cached;
}

static std::atomic<int> g_canary_spent_height{-1};
void ThcSetCanarySpentHeight(int height) { g_canary_spent_height = height; }
int ThcCanarySpentHeight() { return g_canary_spent_height; }
static std::atomic<bool> g_backstop_time_reached{true};
void ThcSetBackstopTimeReached(bool reached) { g_backstop_time_reached = reached; }
bool ThcBackstopTimeReached() { return g_backstop_time_reached; }

bool IsThcLegacySingleKeyOutput(const CScript& s)
{
    if (s.size() == 25 && s[0] == OP_DUP && s[1] == OP_HASH160 && s[2] == 0x14 && s[23] == OP_EQUALVERIFY && s[24] == OP_CHECKSIG) return true;
    if (s.size() == 35 && s[0] == 33 && s[34] == OP_CHECKSIG) return true;
    if (s.size() == 67 && s[0] == 65 && s[66] == OP_CHECKSIG) return true;
    if (s.size() == 22 && s[0] == OP_0 && s[1] == 0x14) return true;
    // Taproot (P2TR) puts the elliptic curve public key itself in the output, the most exposed kind of all.
    if (s.size() == 34 && s[0] == OP_1 && s[1] == 0x20) return true;
    return false;
}

bool IsFinalTx(const CTransaction &tx, int nBlockHeight, int64_t nBlockTime)
{
    if (tx.nLockTime == 0)
        return true;
    if ((int64_t)tx.nLockTime < ((int64_t)tx.nLockTime < LOCKTIME_THRESHOLD ? (int64_t)nBlockHeight : nBlockTime))
        return true;

    // Even if tx.nLockTime isn't satisfied by nBlockHeight/nBlockTime, a
    // transaction is still considered final if all inputs' nSequence ==
    // SEQUENCE_FINAL (0xffffffff), in which case nLockTime is ignored.
    //
    // Because of this behavior OP_CHECKLOCKTIMEVERIFY/CheckLockTime() will
    // also check that the spending input's nSequence != SEQUENCE_FINAL,
    // ensuring that an unsatisfied nLockTime value will actually cause
    // IsFinalTx() to return false here:
    for (const auto& txin : tx.vin) {
        if (!(txin.nSequence == CTxIn::SEQUENCE_FINAL))
            return false;
    }
    return true;
}

std::pair<int, int64_t> CalculateSequenceLocks(const CTransaction &tx, int flags, std::vector<int>& prevHeights, const CBlockIndex& block)
{
    assert(prevHeights.size() == tx.vin.size());

    // Will be set to the equivalent height- and time-based nLockTime
    // values that would be necessary to satisfy all relative lock-
    // time constraints given our view of block chain history.
    // The semantics of nLockTime are the last invalid height/time, so
    // use -1 to have the effect of any height or time being valid.
    int nMinHeight = -1;
    int64_t nMinTime = -1;

    bool fEnforceBIP68 = tx.version >= 2 && flags & LOCKTIME_VERIFY_SEQUENCE;

    // Do not enforce sequence numbers as a relative lock time
    // unless we have been instructed to
    if (!fEnforceBIP68) {
        return std::make_pair(nMinHeight, nMinTime);
    }

    for (size_t txinIndex = 0; txinIndex < tx.vin.size(); txinIndex++) {
        const CTxIn& txin = tx.vin[txinIndex];

        // Sequence numbers with the most significant bit set are not
        // treated as relative lock-times, nor are they given any
        // consensus-enforced meaning at this point.
        if (txin.nSequence & CTxIn::SEQUENCE_LOCKTIME_DISABLE_FLAG) {
            // The height of this input is not relevant for sequence locks
            prevHeights[txinIndex] = 0;
            continue;
        }

        int nCoinHeight = prevHeights[txinIndex];

        if (txin.nSequence & CTxIn::SEQUENCE_LOCKTIME_TYPE_FLAG) {
            const int64_t nCoinTime{Assert(block.GetAncestor(std::max(nCoinHeight - 1, 0)))->GetMedianTimePast()};
            // NOTE: Subtract 1 to maintain nLockTime semantics
            // BIP 68 relative lock times have the semantics of calculating
            // the first block or time at which the transaction would be
            // valid. When calculating the effective block time or height
            // for the entire transaction, we switch to using the
            // semantics of nLockTime which is the last invalid block
            // time or height.  Thus we subtract 1 from the calculated
            // time or height.

            // Time-based relative lock-times are measured from the
            // smallest allowed timestamp of the block containing the
            // txout being spent, which is the median time past of the
            // block prior.
            nMinTime = std::max(nMinTime, nCoinTime + (int64_t)((txin.nSequence & CTxIn::SEQUENCE_LOCKTIME_MASK) << CTxIn::SEQUENCE_LOCKTIME_GRANULARITY) - 1);
        } else {
            nMinHeight = std::max(nMinHeight, nCoinHeight + (int)(txin.nSequence & CTxIn::SEQUENCE_LOCKTIME_MASK) - 1);
        }
    }

    return std::make_pair(nMinHeight, nMinTime);
}

bool EvaluateSequenceLocks(const CBlockIndex& block, std::pair<int, int64_t> lockPair)
{
    assert(block.pprev);
    int64_t nBlockTime = block.pprev->GetMedianTimePast();
    if (lockPair.first >= block.nHeight || lockPair.second >= nBlockTime)
        return false;

    return true;
}

bool SequenceLocks(const CTransaction &tx, int flags, std::vector<int>& prevHeights, const CBlockIndex& block)
{
    return EvaluateSequenceLocks(block, CalculateSequenceLocks(tx, flags, prevHeights, block));
}

unsigned int GetLegacySigOpCount(const CTransaction& tx)
{
    unsigned int nSigOps = 0;
    for (const auto& txin : tx.vin)
    {
        nSigOps += txin.scriptSig.GetSigOpCount(false);
    }
    for (const auto& txout : tx.vout)
    {
        nSigOps += txout.scriptPubKey.GetSigOpCount(false);
    }
    return nSigOps;
}

unsigned int GetP2SHSigOpCount(const CTransaction& tx, const CCoinsViewCache& inputs)
{
    if (tx.IsCoinBase())
        return 0;

    unsigned int nSigOps = 0;
    for (unsigned int i = 0; i < tx.vin.size(); i++)
    {
        const Coin& coin = inputs.AccessCoin(tx.vin[i].prevout);
        assert(!coin.IsSpent());
        const CTxOut &prevout = coin.out;
        if (prevout.scriptPubKey.IsPayToScriptHash())
            nSigOps += prevout.scriptPubKey.GetSigOpCount(tx.vin[i].scriptSig);
    }
    return nSigOps;
}

int64_t GetTransactionSigOpCost(const CTransaction& tx, const CCoinsViewCache& inputs, uint32_t flags)
{
    int64_t nSigOps = GetLegacySigOpCount(tx) * WITNESS_SCALE_FACTOR;

    if (tx.IsCoinBase())
        return nSigOps;

    if (flags & SCRIPT_VERIFY_P2SH) {
        nSigOps += GetP2SHSigOpCount(tx, inputs) * WITNESS_SCALE_FACTOR;
    }

    for (unsigned int i = 0; i < tx.vin.size(); i++)
    {
        const Coin& coin = inputs.AccessCoin(tx.vin[i].prevout);
        assert(!coin.IsSpent());
        const CTxOut &prevout = coin.out;
        nSigOps += CountWitnessSigOps(tx.vin[i].scriptSig, prevout.scriptPubKey, &tx.vin[i].scriptWitness, flags);
    }
    return nSigOps;
}


uint256 ThcRescueOutputsHash(const CTransaction& tx)
{
    HashWriter hw{};
    for (const CTxOut& out : tx.vout) hw << out;
    return hw.GetSHA256();
}

uint256 ThcRescueCommitment(const std::vector<unsigned char>& pubkey, const uint256& outputs_hash)
{
    static const std::string tag = "THC rescue v1";
    uint256 out;
    CSHA256().Write((const unsigned char*)tag.data(), tag.size()).Write(pubkey.data(), pubkey.size())
        .Write(outputs_hash.begin(), 32).Finalize(out.begin());
    return out;
}

bool IsThcRescueCommitScript(const CScript& script)
{
    return script.size() == 34 && script[0] == OP_16 && script[1] == 0x20;
}

//! The public key an old style input reveals: the last push of a P2PKH input script, or the second witness item of
//! a P2WPKH input. Empty if the input is not one of those, or the key does not match the coin's key hash.
static std::vector<unsigned char> ThcRevealedLegacyKey(const CTxIn& in, const CScript& prev_script)
{
    std::vector<std::vector<unsigned char>> sol;
    const TxoutType type = Solver(prev_script, sol);
    std::vector<unsigned char> key;
    if (type == TxoutType::PUBKEYHASH) {
        CScript::const_iterator pc = in.scriptSig.begin();
        opcodetype op;
        std::vector<unsigned char> data;
        while (pc < in.scriptSig.end()) {
            if (!in.scriptSig.GetOp(pc, op, data)) return {};
            if (op > OP_PUSHDATA4) return {};
            key = data;
        }
    } else if (type == TxoutType::WITNESS_V0_KEYHASH) {
        if (in.scriptWitness.stack.size() != 2) return {};
        key = in.scriptWitness.stack[1];
    } else {
        return {};
    }
    if (key.size() != 33 && key.size() != 65) return {};
    const uint160 id = Hash160(key);
    if (sol.empty() || sol[0].size() != 20 || memcmp(id.begin(), sol[0].data(), 20) != 0) return {};
    return key;
}

bool Consensus::CheckTxInputs(const CTransaction& tx, TxValidationState& state, const CCoinsViewCache& inputs, int nSpendHeight, CAmount& txfee)
{
    // are the actual inputs available?
    if (!inputs.HaveInputs(tx)) {
        return state.Invalid(TxValidationResult::TX_MISSING_INPUTS, "bad-txns-inputs-missingorspent",
                         strprintf("%s: inputs missing/spent", __func__));
    }

    const Consensus::Params& thc_params = ::Params().GetConsensus();
    // Old style coins freeze at the backstop height, or as soon as the canary has been spent.
    bool sunset_active = thc_params.nThcLegacySunsetHeight > 0 && nSpendHeight >= thc_params.nThcLegacySunsetHeight &&
                         (thc_params.nThcLegacySunsetTimeFloor <= 0 || ThcBackstopTimeReached());
    // The freeze starts with the first block after the one that spent the canary.
    std::optional<COutPoint> canary;
    if (thc_params.nThcCanaryHeight > 0 && nSpendHeight > thc_params.nThcCanaryHeight) {
        canary = ThcCanaryOutpoint(thc_params.nThcCanaryHeight);
        const int spent_at = ThcCanarySpentHeight();
        if (spent_at >= 0 && nSpendHeight > spent_at) sunset_active = true;
    }
    // THC (audit M-2): OP_SENDER proves a contract identity with an elliptic curve signature. Once the freeze is on,
    // such signatures can no longer be trusted, so no transaction may carry one.
    if (sunset_active && tx.HasOpSender()) {
        return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-sender-after-freeze",
            strprintf("%s: old style signatures have ended, OP_SENDER can no longer be used", __func__));
    }
    bool spends_migrated_coin = false;
    bool spends_canary = false;
    bool spends_canary_bounty = false;
    // THC rescue path: frozen old style coins this transaction moves by commit and reveal, and the commitments it spends.
    const bool rescue_active = thc_params.nThcLegacyRescueHeight > 0 && nSpendHeight >= thc_params.nThcLegacyRescueHeight;
    // Upgrade hook: future vault types (witness versions 6 to 15) count as vaults for every rule below.
    const bool future_vaults = thc_params.nThcFutureVaultHeight > 0 && nSpendHeight >= thc_params.nThcFutureVaultHeight;
    auto vault_like = [&](const CScript& s) { return s.IsThcVault() || (future_vaults && s.IsThcFutureVault()); };
    std::vector<std::vector<unsigned char>> rescue_keys;
    std::vector<std::pair<uint256, int>> rescue_commits; // commitment, height it was made

    CAmount nValueIn = 0;
    for (unsigned int i = 0; i < tx.vin.size(); ++i) {
        const COutPoint &prevout = tx.vin[i].prevout;
        const Coin& coin = inputs.AccessCoin(prevout);
        assert(!coin.IsSpent());

        // THC quantum migration rules.
        const CScript& prev_script = coin.out.scriptPubKey;
        const bool contract_owned = prev_script.HasOpCreate() || prev_script.HasOpCall();
        if (rescue_active && IsThcRescueCommitScript(prev_script)) {
            rescue_commits.emplace_back(uint256(std::span<const unsigned char>(prev_script.data() + 2, 32)), (int)coin.nHeight);
        } else if (sunset_active && !contract_owned && !vault_like(prev_script)) {
            std::vector<unsigned char> key;
            if (rescue_active) key = ThcRevealedLegacyKey(tx.vin[i], prev_script);
            if (key.empty()) {
                return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-legacy-sunset",
                    strprintf("%s: old style signatures have ended (canary spent or backstop height %d reached), only quantum vault coins can move", __func__, thc_params.nThcLegacySunsetHeight));
            }
            rescue_keys.push_back(std::move(key));
        }
        if (canary) {
            if (prevout == *canary) spends_canary = true;
            else if (prev_script == ThcCanaryScript()) spends_canary_bounty = true;
        }
        if (thc_params.nThcClaimLastBlock > 0 && coin.nHeight >= 1 && coin.nHeight <= thc_params.nThcClaimLastBlock) {
            spends_migrated_coin = true;
        }

        // If prev is coinbase, check that it's matured
        if ((coin.IsCoinBase() || coin.IsCoinStake()) && !thc_params.IsThcSnapshotHeight(coin.nHeight) &&
            nSpendHeight - coin.nHeight < ::Params().GetConsensus().CoinbaseMaturity(nSpendHeight)) {
            return state.Invalid(TxValidationResult::TX_PREMATURE_SPEND, "bad-txns-premature-spend-of-coinbase",
                strprintf("tried to spend coinbase at depth %d", nSpendHeight - coin.nHeight));
        }

        // Check for negative or overflow input values
        nValueIn += coin.out.nValue;
        if (!MoneyRange(coin.out.nValue) || !MoneyRange(nValueIn)) {
            return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-inputvalues-outofrange");
        }
    }

    if (rescue_active && (!rescue_keys.empty() || !rescue_commits.empty())) {
        // A rescue commitment can only be spent by the rescue it was made for, and a rescue pays only vaults.
        if (rescue_keys.empty()) {
            return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-rescue-commit-unused",
                strprintf("%s: a rescue commitment can only be spent together with the frozen coin it rescues", __func__));
        }
        for (const CTxOut& out : tx.vout) {
            if (!vault_like(out.scriptPubKey)) {
                return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-rescue-not-vault",
                    strprintf("%s: a rescued old style coin can only move into quantum vaults", __func__));
            }
        }
        const uint256 outputs_hash = ThcRescueOutputsHash(tx);
        // Every commitment spent here must belong to a key this transaction reveals, so nobody can take or spoil
        // someone else's commitment by adding it to their own rescue.
        for (const auto& [c, h] : rescue_commits) {
            bool mine = false;
            for (const auto& key : rescue_keys) if (ThcRescueCommitment(key, outputs_hash) == c) { mine = true; break; }
            if (!mine) {
                return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-rescue-commit-unused",
                    strprintf("%s: a rescue commitment can only be spent by the rescue it was made for", __func__));
            }
        }
        for (const auto& key : rescue_keys) {
            const uint256 want = ThcRescueCommitment(key, outputs_hash);
            bool found = false, too_young = false;
            for (const auto& [c, h] : rescue_commits) {
                if (c != want) continue;
                if (nSpendHeight - h >= thc_params.nThcLegacyRescueWait) { found = true; break; }
                too_young = true;
            }
            if (!found) {
                return state.Invalid(TxValidationResult::TX_CONSENSUS, too_young ? "bad-txns-rescue-too-early" : "bad-txns-rescue-no-commitment",
                    too_young ? strprintf("%s: the rescue commitment must be %d blocks old before the coin can move", __func__, thc_params.nThcLegacyRescueWait)
                              : strprintf("%s: this frozen coin needs a matching rescue commitment (commit and reveal)", __func__));
            }
        }
    }

    if (spends_canary_bounty && !spends_canary) {
        // Bounty paid to the canary key can only be taken by the same transaction that spends the canary,
        // so nobody can collect it quietly without triggering the freeze.
        return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-canary-bounty",
            strprintf("%s: canary bounty outputs can only be spent together with the canary", __func__));
    }

    if (thc_params.nThcLegacyOutputsEndHeight > 0 && nSpendHeight >= thc_params.nThcLegacyOutputsEndHeight &&
        !tx.IsCoinStake() && !tx.HasOpSpend()) {
        // Phase A: no new single key elliptic curve outputs. Paying the canary (adding to its bounty) is allowed.
        for (const CTxOut& out : tx.vout) {
            if (IsThcLegacySingleKeyOutput(out.scriptPubKey) && out.scriptPubKey != ThcCanaryScript()) {
                return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-legacy-output",
                    strprintf("%s: new old style single key outputs ended at height %d, pay a quantum vault instead", __func__, thc_params.nThcLegacyOutputsEndHeight));
            }
        }
    }

    if (spends_migrated_coin) {
        // Claim rule: a migrated coin moves only into quantum vaults. A zero value OP_RETURN note is allowed.
        for (const CTxOut& out : tx.vout) {
            if (vault_like(out.scriptPubKey)) continue;
            if (out.nValue == 0 && !out.scriptPubKey.empty() && out.scriptPubKey[0] == OP_RETURN && !tx.IsCoinStake()) continue;
            return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-claim-not-vault",
                strprintf("%s: migrated coins can only be claimed into quantum vault (thc1z) addresses", __func__));
        }
    }

    if (!tx.IsCoinStake())
    {
        const CAmount value_out = tx.GetValueOut();
        if (nValueIn < value_out) {
            return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-in-belowout",
                strprintf("value in (%s) < value out (%s)", FormatMoney(nValueIn), FormatMoney(value_out)));
        }

        // Tally transaction fees
        const CAmount txfee_aux = nValueIn - value_out;
        if (!MoneyRange(txfee_aux)) {
            return state.Invalid(TxValidationResult::TX_CONSENSUS, "bad-txns-fee-outofrange");
        }

        txfee = txfee_aux;
    }
    return true;
}
