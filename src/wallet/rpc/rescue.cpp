// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

// Rescue path for old style coins held by the freeze: commit, wait, reveal (see Consensus::CheckTxInputs).

#include <chainparams.h>
#include <consensus/tx_verify.h>
#include <consensus/validation.h>
#include <core_io.h>
#include <key_io.h>
#include <policy/policy.h>
#include <rpc/util.h>
#include <script/solver.h>
#include <util/moneystr.h>
#include <wallet/coincontrol.h>
#include <wallet/fees.h>
#include <wallet/receive.h>
#include <wallet/rpc/util.h>
#include <wallet/spend.h>
#include <wallet/vaultspkm.h>
#include <wallet/wallet.h>

#include <univalue.h>

#include <map>
#include <optional>
#include <set>

namespace wallet {

namespace {

//! At most this many old coins per rescue, so the reveal stays a normal sized transaction.
constexpr size_t MAX_RESCUE_COINS = 100;

struct LegacyCoin {
    COutPoint outpoint;
    CTxOut out;
    std::vector<unsigned char> pubkey;
    bool witness{false};
    int height{0};
};

//! The wallet's old style single key coins (P2PKH and P2WPKH) with a known public key, oldest first.
std::vector<LegacyCoin> WalletLegacyCoins(const CWallet& wallet, int max_height, const CScript* only = nullptr) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    std::vector<LegacyCoin> coins;
    CoinFilterParams fp;
    fp.skip_locked = true;
    for (const COutput& o : AvailableCoins(wallet, nullptr, std::nullopt, fp).All()) {
        if (o.depth < 1) continue;
        const int h = wallet.GetLastBlockHeight() - o.depth + 1;
        if (max_height >= 0 && h > max_height) continue;
        if (only && o.txout.scriptPubKey != *only) continue;
        std::vector<std::vector<unsigned char>> sol;
        const TxoutType type = Solver(o.txout.scriptPubKey, sol);
        if (type != TxoutType::PUBKEYHASH && type != TxoutType::WITNESS_V0_KEYHASH) continue;
        CPubKey pk;
        if (!wallet.GetPubKey(PKHash(uint160(sol[0])), pk)) {
            auto provider = wallet.GetSolvingProvider(o.txout.scriptPubKey);
            if (!provider || !provider->GetPubKey(CKeyID(uint160(sol[0])), pk)) continue;
        }
        coins.push_back({o.outpoint, o.txout, std::vector<unsigned char>(pk.begin(), pk.end()), type == TxoutType::WITNESS_V0_KEYHASH, h});
    }
    std::sort(coins.begin(), coins.end(), [](const LegacyCoin& a, const LegacyCoin& b) { return a.height < b.height; });
    if (coins.size() > MAX_RESCUE_COINS) coins.resize(MAX_RESCUE_COINS);
    return coins;
}

CScript CommitScript(const uint256& c)
{
    return CScript() << OP_16 << std::vector<unsigned char>(c.begin(), c.end());
}

//! Virtual size of the reveal: old inputs, one commitment input per key, one vault output.
int64_t RevealVsize(const std::vector<LegacyCoin>& coins, size_t n_commits)
{
    int64_t weight = 4 * (10 + 1 + 1) + 2; // version, counts, lock time, segwit marker
    for (const auto& c : coins) weight += c.witness ? (4 * 41 + 108) : (4 * 148);
    weight += (int64_t)n_commits * (4 * 41 + 1);
    weight += 4 * 43; // one vault output
    return (weight + 3) / 4;
}

} // namespace

RPCHelpMan rescuelegacycoins()
{
    return RPCHelpMan{"rescuelegacycoins",
        "Move this wallet's old style coins (P2PKH and P2WPKH) into a quantum vault after the freeze, by commit and reveal.\n"
        "Step 1 (no commit_txid): publishes one rescue commitment per old key, paid from vault coins, and returns the\n"
        "commit txid and the exact amount the vault will get. The commitment hides the public key, so nobody else can\n"
        "rescue these coins. Step 2, once the commitment is old enough: run again with commit_txid and amount; the\n"
        "wallet signs the old coins together with the commitments and sends everything to the vault.\n"
        "Works before the freeze too (step 1), but the old coins can simply be claimed then.\n",
        {
            {"vault", RPCArg::Type::STR, RPCArg::Optional::NO, "The thc1z vault address that receives the coins"},
            {"commit_txid", RPCArg::Type::STR_HEX, RPCArg::Optional::OMITTED, "Step 2: the txid step 1 returned"},
            {"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::OMITTED, "Step 2: the amount step 1 returned"},
            {"from_address", RPCArg::Type::STR, RPCArg::Optional::OMITTED, "Only rescue the coins of this one old address (one old address to one vault address). Use the same value in both steps."},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "step", "commit or reveal"},
            {RPCResult::Type::STR_HEX, "txid", "The transaction sent"},
            {RPCResult::Type::STR_AMOUNT, "amount", "What the vault receives (keep it for step 2)"},
            {RPCResult::Type::NUM, "coins", "Old coins in this rescue"},
            {RPCResult::Type::NUM, "keys", "Old keys (one commitment each)"},
            {RPCResult::Type::NUM, "reveal_from_height", /*optional=*/true, "Step 1: first block height where step 2 can be mined"},
        }},
        RPCExamples{HelpExampleCli("rescuelegacycoins", "\"thc1z...\"") + HelpExampleCli("rescuelegacycoins", "\"thc1z...\" \"<commit txid>\" 123.45")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    CWallet& wallet = *pwallet;
    pwallet->BlockUntilSyncedToCurrentChain();
    const Consensus::Params& cp = Params().GetConsensus();
    if (cp.nThcLegacyRescueHeight <= 0) throw JSONRPCError(RPC_MISC_ERROR, "The rescue path is not on for this network");

    const CTxDestination dest = DecodeDestination(request.params[0].get_str());
    const CScript vault_script = GetScriptForDestination(dest);
    if (!IsValidDestination(dest) || !vault_script.IsThcVault()) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "vault must be a thc1 vault address");

    std::optional<CScript> only;
    if (!request.params[3].isNull()) {
        const CTxDestination from = DecodeDestination(request.params[3].get_str());
        if (!IsValidDestination(from)) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "from_address is not a valid address");
        only = GetScriptForDestination(from);
    }
    const CScript* only_ptr = only ? &*only : nullptr;

    LOCK(wallet.cs_wallet);
    EnsureWalletIsUnlocked(wallet);
    const int tip = wallet.GetLastBlockHeight();

    if (request.params[1].isNull()) {
        // ---- Step 1: commit ----
        std::vector<LegacyCoin> coins = WalletLegacyCoins(wallet, -1, only_ptr);
        if (coins.empty()) throw JSONRPCError(RPC_WALLET_ERROR, "This wallet has no old style coins (P2PKH or P2WPKH) to rescue");
        std::set<std::vector<unsigned char>> keys;
        CAmount in = 0;
        for (const auto& c : coins) { keys.insert(c.pubkey); in += c.out.nValue; }
        const CAmount commit_value = GetDustThreshold(CTxOut(0, CommitScript(uint256::ONE)), wallet.chain().relayDustFee());
        CCoinControl cc;
        const CFeeRate rate = GetMinimumFeeRate(wallet, cc, nullptr);
        const CAmount fee = rate.GetFee(RevealVsize(coins, keys.size()));
        const CAmount amount = in + commit_value * (CAmount)keys.size() - fee;
        if (amount <= 0) throw JSONRPCError(RPC_WALLET_ERROR, "These old coins are worth less than the fee to rescue them");

        CMutableTransaction plan;
        plan.vout.emplace_back(amount, vault_script);
        const uint256 outputs_hash = ThcRescueOutputsHash(CTransaction(plan));

        std::vector<CRecipient> recipients;
        for (const auto& k : keys) {
            const uint256 c = ThcRescueCommitment(k, outputs_hash);
            recipients.push_back(CRecipient{WitnessUnknown{16, std::vector<unsigned char>(c.begin(), c.end())}, commit_value, false});
        }
        // Pay for the commitments with vault coins only (old coins may already be frozen), change into a vault.
        CAmount have = 0;
        const CAmount need = commit_value * (CAmount)keys.size() + 2 * COIN;
        for (const COutput& o : AvailableCoins(wallet).All()) {
            if (!o.txout.scriptPubKey.IsThcVault() || o.depth < 1) continue;
            cc.Select(o.outpoint);
            have += o.txout.nValue;
            if (have >= need) break;
        }
        if (have < need) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "Step 1 needs a few THC in a vault to pay for the commitments");
        cc.m_allow_other_inputs = false;
        if (VaultScriptPubKeyMan* v = wallet.GetVaultSPKM()) {
            if (auto change = v->GetNewVaultDestination(/*internal=*/true)) cc.destChange = *change;
        }
        auto res = CreateTransaction(wallet, recipients, std::nullopt, cc, /*sign=*/true);
        if (!res) throw JSONRPCError(RPC_WALLET_ERROR, "Could not make the commitment: " + util::ErrorString(res).original);
        wallet.CommitTransaction(res->tx, {}, {});
        UniValue r(UniValue::VOBJ);
        r.pushKV("step", "commit");
        r.pushKV("txid", res->tx->GetHash().GetHex());
        r.pushKV("amount", ValueFromAmount(amount));
        r.pushKV("coins", (int)coins.size());
        r.pushKV("keys", (int)keys.size());
        r.pushKV("reveal_from_height", tip + 1 + cp.nThcLegacyRescueWait);
        return r;
    }

    // ---- Step 2: reveal ----
    const Txid commit_txid = Txid::FromUint256(ParseHashV(request.params[1], "commit_txid"));
    if (request.params[2].isNull()) throw JSONRPCError(RPC_INVALID_PARAMETER, "Step 2 needs the amount step 1 returned");
    const CAmount amount = AmountFromValue(request.params[2]);
    const CWalletTx* wtx = wallet.GetWalletTx(commit_txid);
    if (!wtx) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "This wallet does not know that commit transaction");
    const int depth = wallet.GetTxDepthInMainChain(*wtx);
    if (depth < 1) throw JSONRPCError(RPC_WALLET_ERROR, "The commit transaction is not in a block yet");
    const int commit_height = tip - depth + 1;
    if (tip + 1 - commit_height < cp.nThcLegacyRescueWait) {
        throw JSONRPCError(RPC_WALLET_ERROR, strprintf("Too early: the commitment can be used from block %d (%d blocks to go)",
            commit_height + cp.nThcLegacyRescueWait, commit_height + cp.nThcLegacyRescueWait - tip - 1));
    }
    CMutableTransaction mtx;
    mtx.version = 2;
    mtx.vout.emplace_back(amount, vault_script);
    const uint256 outputs_hash = ThcRescueOutputsHash(CTransaction(mtx));
    std::map<uint256, std::pair<COutPoint, CTxOut>> commits;
    for (size_t i = 0; i < wtx->tx->vout.size(); ++i) {
        const CTxOut& o = wtx->tx->vout[i];
        if (IsThcRescueCommitScript(o.scriptPubKey)) commits[uint256(std::span<const unsigned char>(o.scriptPubKey.data() + 2, 32))] = {COutPoint(commit_txid, i), o};
    }
    std::map<COutPoint, Coin> spent;
    std::set<uint256> used;
    size_t n_coins = 0;
    for (const auto& c : WalletLegacyCoins(wallet, commit_height, only_ptr)) {
        const uint256 want = ThcRescueCommitment(c.pubkey, outputs_hash);
        if (!commits.count(want)) continue;
        mtx.vin.emplace_back(c.outpoint);
        spent.emplace(c.outpoint, Coin(c.out, c.height, false, false));
        used.insert(want);
        ++n_coins;
    }
    if (n_coins == 0) throw JSONRPCError(RPC_WALLET_ERROR, "No old coins match this commitment and amount (check the amount step 1 returned)");
    for (const auto& c : used) {
        const auto& [op, out] = commits.at(c);
        mtx.vin.emplace_back(op);
        spent.emplace(op, Coin(out, commit_height, false, false));
    }
    std::map<int, bilingual_str> errors;
    wallet.SignTransaction(mtx, spent, SIGHASH_ALL, errors);
    for (const auto& [i, e] : errors) {
        // Commitment inputs need no signature; every old coin must be signed.
        if (!IsThcRescueCommitScript(spent.at(mtx.vin[i].prevout).out.scriptPubKey)) {
            throw JSONRPCError(RPC_WALLET_ERROR, strprintf("Could not sign old coin %d: %s", i, e.original));
        }
    }
    const CTransactionRef tx = MakeTransactionRef(std::move(mtx));
    std::string err;
    if (!wallet.chain().broadcastTransaction(tx, /*max_tx_fee=*/0, /*relay=*/true, err)) {
        throw JSONRPCError(RPC_TRANSACTION_REJECTED, "The reveal was refused: " + err);
    }
    UniValue r(UniValue::VOBJ);
    r.pushKV("step", "reveal");
    r.pushKV("txid", tx->GetHash().GetHex());
    r.pushKV("amount", ValueFromAmount(amount));
    r.pushKV("coins", (int)n_coins);
    r.pushKV("keys", (int)used.size());
    return r;
},
    };
}

} // namespace wallet
