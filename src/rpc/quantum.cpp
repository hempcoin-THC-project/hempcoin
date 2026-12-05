// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.
//
// THC quantum vault RPCs. A vault is a witness version 2 output that commits to
// SHA256 of an ML-DSA-44 (NIST FIPS 204) public key. The key pair is derived
// deterministically from a 32 byte seed, so the seed is the only backup needed.

#include <addresstype.h>
#include <chain.h>
#include <coins.h>
#include <consensus/amount.h>
#include <core_io.h>
#include <crypto/mldsa.h>
#include <crypto/slhdsa.h>
#include <crypto/sha256.h>
#include <key_io.h>
#include <node/context.h>
#include <node/transaction.h>
#include <node/types.h>
#include <node/vaultstaker.h>
#include <policy/feerate.h>
#include <primitives/transaction.h>
#include <random.h>
#include <rpc/register.h>
#include <rpc/server.h>
#include <rpc/server_util.h>
#include <rpc/util.h>
#include <script/interpreter.h>
#include <script/script.h>
#include <support/cleanse.h>
#include <txdb.h>
#include <univalue.h>
#include <util/strencodings.h>
#include <validation.h>

using node::NodeContext;

namespace {

struct Vault {
    std::vector<unsigned char> pubkey;
    std::vector<unsigned char> seckey;
    std::vector<unsigned char> program;
    CScript script;
    std::string address;
    bool hash{false}; // true: SLH-DSA-SHA2-128s hash vault (FIPS 205), false: ML-DSA-44 vault (FIPS 204)
    ~Vault() { memory_cleanse(seckey.data(), seckey.size()); }
};

std::vector<unsigned char> ParseSeed(const UniValue& v)
{
    std::vector<unsigned char> seed = ParseHexV(v, "seed");
    if (seed.size() != mldsa44::SEED_SIZE) throw JSONRPCError(RPC_INVALID_PARAMETER, "seed must be 32 bytes (64 hex characters)");
    return seed;
}

void MakeVault(const std::vector<unsigned char>& seed, Vault& out, bool hash = false)
{
    out.hash = hash;
    if (hash) {
        if (!slhdsa128s::KeyFromSeed(seed, out.pubkey, out.seckey)) throw JSONRPCError(RPC_INTERNAL_ERROR, "SLH-DSA key generation failed");
    } else {
        if (!mldsa44::KeyFromSeed(seed, out.pubkey, out.seckey)) throw JSONRPCError(RPC_INTERNAL_ERROR, "ML-DSA key generation failed");
    }
    out.program.resize(32);
    CSHA256().Write(out.pubkey.data(), out.pubkey.size()).Finalize(out.program.data());
    const int version = hash ? 3 : 2;
    out.script = CScript() << (hash ? OP_3 : OP_2) << out.program;
    out.address = EncodeDestination(WitnessUnknown{(unsigned)version, out.program});
}

bool SignVaultInput(CMutableTransaction& mtx, unsigned int nIn, CAmount amount, const Vault& v)
{
    const CScript script_code = CScript() << (v.hash ? OP_3 : OP_2) << v.program;
    const uint256 sighash = SignatureHash(script_code, mtx, nIn, SIGHASH_ALL, amount, SigVersion::WITNESS_V0);
    std::vector<unsigned char> sig;
    if (v.hash) {
        if (!slhdsa128s::Sign(v.seckey, sighash, sig)) return false;
    } else if (!mldsa44::Sign(v.seckey, sighash, sig)) return false;
    mtx.vin[nIn].scriptWitness.stack = {sig, v.pubkey};
    return true;
}

} // namespace

static RPCHelpMan createquantumvault()
{
    return RPCHelpMan{"createquantumvault",
        "Create a THC quantum vault address protected by ML-DSA-44 (NIST FIPS 204) post quantum signatures.\n"
        "The seed is the only secret. Anyone with the seed can spend the vault, and losing it loses the coins.\n"
        "Send coins to the address with sendtoaddress. Spend with sweepquantumvault or signquantumtransaction.\n",
        {
            {"seed", RPCArg::Type::STR_HEX, RPCArg::Optional::OMITTED, "Existing 32 byte vault seed to show its address again. Omit to make a new random vault."},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "The vault address (starts with thc1z)"},
            {RPCResult::Type::STR_HEX, "seed", "The secret vault seed. Back it up offline."},
            {RPCResult::Type::STR_HEX, "pubkey_hash", "SHA256 of the ML-DSA-44 public key (the witness program)"},
            {RPCResult::Type::STR, "algorithm", "Signature algorithm"},
        }},
        RPCExamples{HelpExampleCli("createquantumvault", "") + HelpExampleCli("createquantumvault", "\"<64 hex seed>\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::vector<unsigned char> seed;
    if (request.params[0].isNull()) {
        seed.resize(mldsa44::SEED_SIZE);
        GetStrongRandBytes(seed);
    } else {
        seed = ParseSeed(request.params[0]);
    }
    Vault v;
    MakeVault(seed, v);
    UniValue r(UniValue::VOBJ);
    r.pushKV("address", v.address);
    r.pushKV("seed", HexStr(seed));
    r.pushKV("pubkey_hash", HexStr(v.program));
    r.pushKV("algorithm", "ML-DSA-44 (NIST FIPS 204)");
    memory_cleanse(seed.data(), seed.size());
    return r;
},
    };
}

static RPCHelpMan createhashvault()
{
    return RPCHelpMan{"createhashvault",
        "Create a THC hash vault address protected by SLH-DSA-SHA2-128s (NIST FIPS 205) hash based signatures.\n"
        "Its security rests on SHA-256 alone. Signatures are 7856 bytes, so spending costs more than a thc1z vault.\n"
        "The seed is the only secret. Anyone with the seed can spend the vault, and losing it loses the coins.\n"
        "Send coins to the address with sendtoaddress. Spend with sweephashvault or signquantumtransaction with type hash.\n",
        {
            {"seed", RPCArg::Type::STR_HEX, RPCArg::Optional::OMITTED, "Existing 32 byte vault seed to show its address again. Omit to make a new random vault."},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "The hash vault address (starts with thc1r)"},
            {RPCResult::Type::STR_HEX, "seed", "The secret vault seed. Back it up offline."},
            {RPCResult::Type::STR_HEX, "pubkey_hash", "SHA256 of the SLH-DSA public key (the witness program)"},
            {RPCResult::Type::STR, "algorithm", "Signature algorithm"},
        }},
        RPCExamples{HelpExampleCli("createhashvault", "") + HelpExampleCli("createhashvault", "\"<64 hex seed>\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::vector<unsigned char> seed;
    if (request.params[0].isNull()) {
        seed.resize(mldsa44::SEED_SIZE);
        GetStrongRandBytes(seed);
    } else {
        seed = ParseSeed(request.params[0]);
    }
    Vault v;
    MakeVault(seed, v, true);
    UniValue r(UniValue::VOBJ);
    r.pushKV("address", v.address);
    r.pushKV("seed", HexStr(seed));
    r.pushKV("pubkey_hash", HexStr(v.program));
    r.pushKV("algorithm", "SLH-DSA-SHA2-128s (NIST FIPS 205)");
    memory_cleanse(seed.data(), seed.size());
    return r;
},
    };
}

static RPCHelpMan signquantumtransaction()
{
    return RPCHelpMan{"signquantumtransaction",
        "Sign the quantum vault inputs of a raw transaction. Other inputs are left alone, so sign them\n"
        "with signrawtransactionwithwallet before or after this call.\n",
        {
            {"hexstring", RPCArg::Type::STR, RPCArg::Optional::NO, "The raw transaction hex"},
            {"prevtxs", RPCArg::Type::ARR, RPCArg::Optional::NO, "The vault inputs to sign",
                {
                    {"", RPCArg::Type::OBJ, RPCArg::Optional::OMITTED, "",
                        {
                            {"txid", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "The transaction id"},
                            {"vout", RPCArg::Type::NUM, RPCArg::Optional::NO, "The output number"},
                            {"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "The amount of the vault output"},
                            {"seed", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "The vault seed"},
                            {"type", RPCArg::Type::STR, RPCArg::Default{"quantum"}, "\"quantum\" for a thc1z ML-DSA vault, \"hash\" for a thc1r SLH-DSA hash vault"},
                        },
                    },
                },
            },
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_HEX, "hex", "The signed transaction"},
            {RPCResult::Type::NUM, "signed", "Number of vault inputs signed"},
        }},
        RPCExamples{HelpExampleCli("signquantumtransaction", "\"<hex>\" '[{\"txid\":\"<txid>\",\"vout\":0,\"amount\":10,\"seed\":\"<seed>\"}]'")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    CMutableTransaction mtx;
    if (!DecodeHexTx(mtx, request.params[0].get_str())) throw JSONRPCError(RPC_DESERIALIZATION_ERROR, "TX decode failed");
    const UniValue& prevs = request.params[1].get_array();
    int signed_count = 0;
    for (size_t k = 0; k < prevs.size(); ++k) {
        const UniValue& p = prevs[k].get_obj();
        RPCTypeCheckObj(p, {{"txid", UniValueType(UniValue::VSTR)}, {"vout", UniValueType(UniValue::VNUM)}, {"seed", UniValueType(UniValue::VSTR)}});
        const COutPoint out{Txid::FromUint256(ParseHashO(p, "txid")), (uint32_t)p.find_value("vout").getInt<int>()};
        const CAmount amount = AmountFromValue(p.find_value("amount"));
        std::vector<unsigned char> seed = ParseSeed(p.find_value("seed"));
        const UniValue& type = p.find_value("type");
        const bool hash = !type.isNull() && type.get_str() == "hash";
        if (!type.isNull() && type.get_str() != "hash" && type.get_str() != "quantum") throw JSONRPCError(RPC_INVALID_PARAMETER, "type must be quantum or hash");
        Vault v;
        MakeVault(seed, v, hash);
        memory_cleanse(seed.data(), seed.size());
        bool found = false;
        for (unsigned int i = 0; i < mtx.vin.size(); ++i) {
            if (mtx.vin[i].prevout != out) continue;
            found = true;
            if (!SignVaultInput(mtx, i, amount, v)) throw JSONRPCError(RPC_INTERNAL_ERROR, "ML-DSA signing failed");
            ++signed_count;
        }
        if (!found) throw JSONRPCError(RPC_INVALID_PARAMETER, strprintf("Input %s:%d is not in the transaction", out.hash.GetHex(), out.n));
    }
    UniValue r(UniValue::VOBJ);
    r.pushKV("hex", EncodeHexTx(CTransaction(mtx)));
    r.pushKV("signed", signed_count);
    return r;
},
    };
}

static RPCHelpMan sweepquantumvault()
{
    return RPCHelpMan{"sweepquantumvault",
        "Send everything in a quantum vault to an address in one step. Scans the UTXO set for the vault,\n"
        "builds the transaction, signs it with ML-DSA-44 and broadcasts it.\n",
        {
            {"seed", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "The vault seed"},
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Where to send the coins (any THC address, including another vault)"},
            {"fee_rate", RPCArg::Type::AMOUNT, RPCArg::Default{"0.01"}, "Fee rate in THC per kvB"},
            {"broadcast", RPCArg::Type::BOOL, RPCArg::Default{true}, "Broadcast the transaction"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_HEX, "txid", "The transaction id"},
            {RPCResult::Type::STR_HEX, "hex", "The signed transaction"},
            {RPCResult::Type::NUM, "inputs", "Vault coins spent"},
            {RPCResult::Type::STR_AMOUNT, "amount", "Amount sent"},
            {RPCResult::Type::STR_AMOUNT, "fee", "Fee paid"},
        }},
        RPCExamples{HelpExampleCli("sweepquantumvault", "\"<seed>\" \"T...\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::vector<unsigned char> seed = ParseSeed(request.params[0]);
    Vault v;
    MakeVault(seed, v);
    memory_cleanse(seed.data(), seed.size());

    const CTxDestination dest = DecodeDestination(request.params[1].get_str());
    if (!IsValidDestination(dest)) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Invalid destination address");
    const CFeeRate fee_rate{request.params[2].isNull() ? COIN / 100 : AmountFromValue(request.params[2])};
    const bool broadcast = request.params[3].isNull() ? true : request.params[3].get_bool();

    NodeContext& node = EnsureAnyNodeContext(request.context);
    ChainstateManager& chainman = EnsureChainman(node);
    std::unique_ptr<CCoinsViewCursor> cursor;
    int tip_height;
    {
        LOCK(cs_main);
        Chainstate& cs = chainman.ActiveChainstate();
        cs.ForceFlushStateToDisk();
        cursor = CHECK_NONFATAL(cs.CoinsDB().Cursor());
        tip_height = cs.m_chain.Height();
    }
    std::vector<std::pair<COutPoint, Coin>> coins;
    for (; cursor->Valid(); cursor->Next()) {
        COutPoint key;
        Coin coin;
        if (!cursor->GetKey(key) || !cursor->GetValue(coin)) continue;
        if (coin.out.scriptPubKey != v.script) continue;
        if ((coin.IsCoinBase() || coin.IsCoinStake()) && tip_height + 1 - (int)coin.nHeight < chainman.GetConsensus().CoinbaseMaturity(tip_height + 1)) continue;
        coins.emplace_back(key, coin);
    }
    if (coins.empty()) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "No spendable coins found in this vault");

    CMutableTransaction mtx;
    mtx.version = 2;
    CAmount total = 0;
    for (const auto& [op, coin] : coins) {
        mtx.vin.emplace_back(op, CScript(), uint32_t{CTxIn::MAX_SEQUENCE_NONFINAL});
        total += coin.out.nValue;
    }
    mtx.vout.emplace_back(total, GetScriptForDestination(dest));
    // Size estimate: base input 41 vB + witness (1 + 3 + 2420 + 3 + 1312) / 4.
    const int64_t vsize = 11 + 43 + (int64_t)coins.size() * (41 + (1 + 3 + 2420 + 3 + 1312 + 3) / 4);
    const CAmount fee = fee_rate.GetFee(vsize);
    if (total - fee <= 0) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "Vault balance does not cover the fee");
    mtx.vout[0].nValue = total - fee;
    for (unsigned int i = 0; i < mtx.vin.size(); ++i) {
        if (!SignVaultInput(mtx, i, coins[i].second.out.nValue, v)) throw JSONRPCError(RPC_INTERNAL_ERROR, "ML-DSA signing failed");
    }
    CTransactionRef tx = MakeTransactionRef(std::move(mtx));
    if (broadcast) {
        std::string err;
        const auto e = node::BroadcastTransaction(node, tx, err, /*max_tx_fee=*/0, /*relay=*/true, /*wait_callback=*/true);
        if (e != node::TransactionError::OK) throw JSONRPCTransactionError(e, err);
    }
    UniValue r(UniValue::VOBJ);
    r.pushKV("txid", tx->GetHash().GetHex());
    r.pushKV("hex", EncodeHexTx(*tx));
    r.pushKV("inputs", (int)coins.size());
    r.pushKV("amount", ValueFromAmount(total - fee));
    r.pushKV("fee", ValueFromAmount(fee));
    return r;
},
    };
}

static RPCHelpMan sweephashvault()
{
    return RPCHelpMan{"sweephashvault",
        "Send everything in a quantum vault to an address in one step. Scans the UTXO set for the vault,\n"
        "builds the transaction, signs it with ML-DSA-44 and broadcasts it.\n",
        {
            {"seed", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "The vault seed"},
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Where to send the coins (any THC address, including another vault)"},
            {"fee_rate", RPCArg::Type::AMOUNT, RPCArg::Default{"0.01"}, "Fee rate in THC per kvB"},
            {"broadcast", RPCArg::Type::BOOL, RPCArg::Default{true}, "Broadcast the transaction"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_HEX, "txid", "The transaction id"},
            {RPCResult::Type::STR_HEX, "hex", "The signed transaction"},
            {RPCResult::Type::NUM, "inputs", "Vault coins spent"},
            {RPCResult::Type::STR_AMOUNT, "amount", "Amount sent"},
            {RPCResult::Type::STR_AMOUNT, "fee", "Fee paid"},
        }},
        RPCExamples{HelpExampleCli("sweephashvault", "\"<seed>\" \"T...\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::vector<unsigned char> seed = ParseSeed(request.params[0]);
    Vault v;
    MakeVault(seed, v, true);
    memory_cleanse(seed.data(), seed.size());

    const CTxDestination dest = DecodeDestination(request.params[1].get_str());
    if (!IsValidDestination(dest)) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Invalid destination address");
    const CFeeRate fee_rate{request.params[2].isNull() ? COIN / 100 : AmountFromValue(request.params[2])};
    const bool broadcast = request.params[3].isNull() ? true : request.params[3].get_bool();

    NodeContext& node = EnsureAnyNodeContext(request.context);
    ChainstateManager& chainman = EnsureChainman(node);
    std::unique_ptr<CCoinsViewCursor> cursor;
    int tip_height;
    {
        LOCK(cs_main);
        Chainstate& cs = chainman.ActiveChainstate();
        cs.ForceFlushStateToDisk();
        cursor = CHECK_NONFATAL(cs.CoinsDB().Cursor());
        tip_height = cs.m_chain.Height();
    }
    std::vector<std::pair<COutPoint, Coin>> coins;
    for (; cursor->Valid(); cursor->Next()) {
        COutPoint key;
        Coin coin;
        if (!cursor->GetKey(key) || !cursor->GetValue(coin)) continue;
        if (coin.out.scriptPubKey != v.script) continue;
        if ((coin.IsCoinBase() || coin.IsCoinStake()) && tip_height + 1 - (int)coin.nHeight < chainman.GetConsensus().CoinbaseMaturity(tip_height + 1)) continue;
        coins.emplace_back(key, coin);
    }
    if (coins.empty()) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "No spendable coins found in this hash vault");

    CMutableTransaction mtx;
    mtx.version = 2;
    CAmount total = 0;
    for (const auto& [op, coin] : coins) {
        mtx.vin.emplace_back(op, CScript(), uint32_t{CTxIn::MAX_SEQUENCE_NONFINAL});
        total += coin.out.nValue;
    }
    mtx.vout.emplace_back(total, GetScriptForDestination(dest));
    // Size estimate: base input 41 vB + witness (1 + 3 + 2420 + 3 + 1312) / 4.
    const int64_t vsize = 11 + 43 + (int64_t)coins.size() * (41 + (1 + 3 + 7856 + 1 + 32 + 3) / 4);
    const CAmount fee = fee_rate.GetFee(vsize);
    if (total - fee <= 0) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "Vault balance does not cover the fee");
    mtx.vout[0].nValue = total - fee;
    for (unsigned int i = 0; i < mtx.vin.size(); ++i) {
        if (!SignVaultInput(mtx, i, coins[i].second.out.nValue, v)) throw JSONRPCError(RPC_INTERNAL_ERROR, "ML-DSA signing failed");
    }
    CTransactionRef tx = MakeTransactionRef(std::move(mtx));
    if (broadcast) {
        std::string err;
        const auto e = node::BroadcastTransaction(node, tx, err, /*max_tx_fee=*/0, /*relay=*/true, /*wait_callback=*/true);
        if (e != node::TransactionError::OK) throw JSONRPCTransactionError(e, err);
    }
    UniValue r(UniValue::VOBJ);
    r.pushKV("txid", tx->GetHash().GetHex());
    r.pushKV("hex", EncodeHexTx(*tx));
    r.pushKV("inputs", (int)coins.size());
    r.pushKV("amount", ValueFromAmount(total - fee));
    r.pushKV("fee", ValueFromAmount(fee));
    return r;
},
    };
}

static RPCHelpMan startvaultstaking()
{
    return RPCHelpMan{"startvaultstaking",
        "Stake THC held in quantum vaults. Blocks are signed with the vault's ML-DSA-44 key (NIST FIPS 204).\n"
        "Seeds stay in memory only and are wiped by stopvaultstaking or shutdown. Calling again adds vaults.\n",
        {
            {"seeds", RPCArg::Type::ARR, RPCArg::Optional::NO, "Vault seeds",
                {{"seed", RPCArg::Type::STR_HEX, RPCArg::Optional::OMITTED, "32 byte vault seed"}}},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::NUM, "vaults", "Vaults now staking"},
            {RPCResult::Type::ARR, "addresses", "Vault addresses", {{RPCResult::Type::STR, "", ""}}},
        }},
        RPCExamples{HelpExampleCli("startvaultstaking", "'[\"<64 hex seed>\"]'")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    NodeContext& node = EnsureAnyNodeContext(request.context);
    ChainstateManager& chainman = EnsureChainman(node);
    std::vector<std::vector<unsigned char>> seeds;
    for (const UniValue& v : request.params[0].get_array().getValues()) seeds.push_back(ParseSeed(v));
    if (seeds.empty()) throw JSONRPCError(RPC_INVALID_PARAMETER, "No seeds given");
    std::string err;
    const bool ok = node::StartVaultStaking(chainman, node.mempool.get(), seeds, err);
    for (auto& sd : seeds) memory_cleanse(sd.data(), sd.size());
    if (!ok) throw JSONRPCError(RPC_INVALID_PARAMETER, err);
    const node::VaultStakerStatus st = node::GetVaultStakerStatus();
    UniValue r(UniValue::VOBJ);
    r.pushKV("vaults", st.vaults);
    UniValue a(UniValue::VARR);
    for (const auto& addr : st.addresses) a.push_back(addr);
    r.pushKV("addresses", a);
    return r;
},
    };
}

static RPCHelpMan stopvaultstaking()
{
    return RPCHelpMan{"stopvaultstaking",
        "Stop vault staking and wipe every vault key from memory.\n",
        {},
        RPCResult{RPCResult::Type::BOOL, "", "true"},
        RPCExamples{HelpExampleCli("stopvaultstaking", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    node::StopVaultStaking();
    return true;
},
    };
}

static RPCHelpMan getvaultstakinginfo()
{
    return RPCHelpMan{"getvaultstakinginfo",
        "Show the state of vault staking.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::BOOL, "running", "Whether the vault staker runs"},
            {RPCResult::Type::NUM, "vaults", "Vaults loaded"},
            {RPCResult::Type::NUM, "coins", "Coins found in those vaults"},
            {RPCResult::Type::NUM, "mature_coins", "Coins old enough to stake"},
            {RPCResult::Type::STR_AMOUNT, "weight", "THC in mature coins"},
            {RPCResult::Type::NUM, "blocks_staked", "Blocks staked since start"},
            {RPCResult::Type::STR, "last_block", "Last staked block hash"},
            {RPCResult::Type::STR, "last_error", "Last problem, if any"},
            {RPCResult::Type::ARR, "addresses", "Vault addresses", {{RPCResult::Type::STR, "", ""}}},
        }},
        RPCExamples{HelpExampleCli("getvaultstakinginfo", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    const node::VaultStakerStatus st = node::GetVaultStakerStatus();
    UniValue r(UniValue::VOBJ);
    r.pushKV("running", st.running);
    r.pushKV("vaults", st.vaults);
    r.pushKV("coins", st.coins);
    r.pushKV("mature_coins", st.mature_coins);
    r.pushKV("weight", ValueFromAmount(st.weight));
    r.pushKV("blocks_staked", st.blocks_staked);
    r.pushKV("last_block", st.last_block_hash);
    r.pushKV("last_error", st.last_error);
    UniValue a(UniValue::VARR);
    for (const auto& addr : st.addresses) a.push_back(addr);
    r.pushKV("addresses", a);
    return r;
},
    };
}

static RPCHelpMan addanchor()
{
    return RPCHelpMan{"addanchor",
        "Add a Bitcoin anchored checkpoint. From then on the node rejects any other block at that height.\n"
        "Only add anchors you verified on Bitcoin (verify_anchors.py does this).\n",
        {
            {"height", RPCArg::Type::NUM, RPCArg::Optional::NO, "THC block height"},
            {"blockhash", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "THC block hash at that height"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::NUM, "anchors", "Anchors loaded"},
            {RPCResult::Type::BOOL, "matches_active_chain", "Whether the active chain has this block at that height (false if not reached yet or different)"},
        }},
        RPCExamples{HelpExampleCli("addanchor", "1000 \"<hash>\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    const int height = request.params[0].getInt<int>();
    const uint256 hash = ParseHashV(request.params[1], "blockhash");
    if (height <= 0) throw JSONRPCError(RPC_INVALID_PARAMETER, "height must be positive");
    std::string err;
    if (!AddAnchorCheckpoint(height, hash, err)) throw JSONRPCError(RPC_INVALID_PARAMETER, err);
    NodeContext& node = EnsureAnyNodeContext(request.context);
    ChainstateManager& chainman = EnsureChainman(node);
    bool match = WITH_LOCK(cs_main, { const CBlockIndex* p = chainman.ActiveChain()[height]; return p && p->GetBlockHash() == hash; });
    UniValue r(UniValue::VOBJ);
    r.pushKV("anchors", (int)GetAnchorCheckpoints().size());
    r.pushKV("matches_active_chain", match);
    return r;
},
    };
}

static RPCHelpMan getanchors()
{
    return RPCHelpMan{"getanchors",
        "List the Bitcoin anchored checkpoints this node enforces.\n",
        {},
        RPCResult{RPCResult::Type::ARR, "", "", {{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::NUM, "height", ""},
            {RPCResult::Type::STR_HEX, "blockhash", ""},
            {RPCResult::Type::BOOL, "matches_active_chain", ""},
        }}}},
        RPCExamples{HelpExampleCli("getanchors", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    NodeContext& node = EnsureAnyNodeContext(request.context);
    ChainstateManager& chainman = EnsureChainman(node);
    UniValue a(UniValue::VARR);
    for (const auto& [h, hash] : GetAnchorCheckpoints()) {
        bool match = WITH_LOCK(cs_main, { const CBlockIndex* p = chainman.ActiveChain()[h]; return p && p->GetBlockHash() == hash; });
        UniValue o(UniValue::VOBJ);
        o.pushKV("height", h);
        o.pushKV("blockhash", hash.GetHex());
        o.pushKV("matches_active_chain", match);
        a.push_back(o);
    }
    return a;
},
    };
}

void RegisterQuantumRPCCommands(CRPCTable& t)
{
    static const CRPCCommand commands[]{
        {"quantum", &createquantumvault},
        {"quantum", &signquantumtransaction},
        {"quantum", &sweepquantumvault},
        {"quantum", &createhashvault},
        {"quantum", &sweephashvault},
        {"quantum", &startvaultstaking},
        {"quantum", &stopvaultstaking},
        {"quantum", &getvaultstakinginfo},
        {"quantum", &addanchor},
        {"quantum", &getanchors},
    };
    for (const auto& c : commands) t.appendCommand(c.name, &c);
}
