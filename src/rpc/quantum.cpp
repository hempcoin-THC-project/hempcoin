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
#include <consensus/tx_verify.h>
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

#include <map>
#include <set>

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

std::vector<unsigned char> ColdStakeProgram(const std::vector<unsigned char>& stake_hash, const std::vector<unsigned char>& spend_hash)
{
    std::vector<unsigned char> program(32);
    const unsigned char tag = THC_COLDSTAKE_TAG;
    CSHA256().Write(&tag, 1).Write(stake_hash.data(), 32).Write(spend_hash.data(), 32).Finalize(program.data());
    return program;
}

std::vector<unsigned char> ParseKeyHash(const UniValue& v, const std::string& name)
{
    std::vector<unsigned char> h = ParseHexV(v, name);
    if (h.size() != 32) throw JSONRPCError(RPC_INVALID_PARAMETER, name + " must be a 32 byte vault key hash (pubkey_hash from createquantumvault)");
    return h;
}

UniValue ScriptVaultResult(const CScript& script, const std::string& kind)
{
    if (script.size() > THC_QSCRIPT_MAX_SCRIPT_SIZE) throw JSONRPCError(RPC_INVALID_PARAMETER, "vault script too large");
    std::vector<unsigned char> program(32);
    CSHA256().Write(script.data(), script.size()).Finalize(program.data());
    UniValue r(UniValue::VOBJ);
    r.pushKV("address", EncodeDestination(WitnessUnknown{4, program}));
    r.pushKV("script", HexStr(script));
    r.pushKV("asm", ScriptToAsmStr(script));
    r.pushKV("template", kind);
    return r;
}

//! Read the key hashes and threshold from a multisig script made by createscriptvault.
bool ParseMultisigVaultScript(const CScript& script, int& required, std::vector<std::vector<unsigned char>>& keyhashes)
{
    CScript::const_iterator pc = script.begin();
    opcodetype op;
    std::vector<unsigned char> data;
    keyhashes.clear();
    while (true) {
        if (!script.GetOp(pc, op, data)) return false;
        if (data.size() == 32) {
            keyhashes.push_back(data);
            if (!script.GetOp(pc, op, data)) return false;
            if (op != (keyhashes.size() == 1 ? OP_CHECKQSIG : OP_CHECKQSIGADD)) return false;
            continue;
        }
        // threshold then OP_NUMEQUAL, end of script
        CScriptNum n(0);
        if (op >= OP_1 && op <= OP_16) n = CScriptNum(CScript::DecodeOP_N(op));
        else if (!data.empty() && data.size() <= 4) n = CScriptNum(data, true);
        else return false;
        required = n.getint();
        if (!script.GetOp(pc, op, data) || op != OP_NUMEQUAL || pc != script.end()) return false;
        return !keyhashes.empty();
    }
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
                            {"type", RPCArg::Type::STR, RPCArg::Default{"quantum"}, "\"quantum\" for a thc1z ML-DSA vault, \"hash\" for a thc1r SLH-DSA hash vault, \"cold\" to spend a cold staking vault with its spend key"},
                            {"stake_key_hash", RPCArg::Type::STR_HEX, RPCArg::Optional::OMITTED, "For type cold: the stake key hash of the cold staking vault"},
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
        const std::string type_str = type.isNull() ? "quantum" : type.get_str();
        if (type_str != "hash" && type_str != "quantum" && type_str != "cold") throw JSONRPCError(RPC_INVALID_PARAMETER, "type must be quantum, hash or cold");
        const bool hash = type_str == "hash";
        Vault v;
        MakeVault(seed, v, hash);
        memory_cleanse(seed.data(), seed.size());
        if (type_str == "cold") {
            const std::vector<unsigned char> stake_hash = ParseHexO(p, "stake_key_hash");
            if (stake_hash.size() != 32) throw JSONRPCError(RPC_INVALID_PARAMETER, "stake_key_hash must be 32 bytes");
            const std::vector<unsigned char> program = ColdStakeProgram(stake_hash, v.program);
            const CScript vault_script = CScript() << OP_5 << program;
            bool found = false;
            for (unsigned int i = 0; i < mtx.vin.size(); ++i) {
                if (mtx.vin[i].prevout != out) continue;
                found = true;
                const uint256 sighash = SignatureHash(vault_script, mtx, i, SIGHASH_ALL, amount, SigVersion::WITNESS_V0);
                std::vector<unsigned char> sig;
                if (!mldsa44::Sign(v.seckey, sighash, sig)) throw JSONRPCError(RPC_INTERNAL_ERROR, "ML-DSA signing failed");
                mtx.vin[i].scriptWitness.stack = {sig, v.pubkey, stake_hash, {0x00}};
                ++signed_count;
            }
            if (!found) throw JSONRPCError(RPC_INVALID_PARAMETER, strprintf("Input %s:%d is not in the transaction", out.hash.GetHex(), out.n));
            continue;
        }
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

static RPCHelpMan createscriptvault()
{
    return RPCHelpMan{"createscriptvault",
        "Create a THC script vault address (thc1y). The coins are locked by a small script that can only check\n"
        "ML-DSA-44 post quantum signatures, so shared and timed vaults stay quantum safe.\n"
        "Key hashes are the pubkey_hash values from createquantumvault.\n"
        "\nTemplates:\n"
        "  multisig     {\"required\":m, \"keys\":[keyhash,...]}  m of n signers (up to 15 keys)\n"
        "  inheritance  {\"owner\":keyhash, \"heir\":keyhash, \"after_blocks\":n}  owner any time, heir once the coins sat\n"
        "               unmoved for n blocks. The owner keeps it alive by moving the coins to a fresh copy now and then.\n"
        "  htlc         {\"receiver\":keyhash, \"sender\":keyhash, \"hash\":sha256 hex, \"timeout_height\":h}  receiver with the\n"
        "               SHA256 preimage, or sender after block h. Works with Bitcoin and Ethereum style atomic swaps.\n"
        "  custom       {\"script\":hex}  any script using OP_CHECKQSIG / OP_CHECKQSIGADD\n"
        "\nWitness layouts for finalizescriptvault items (bottom first, the script is added last automatically):\n"
        "  inheritance owner: sig pubkey 01      heir: sig pubkey \"\" (input sequence >= after_blocks, tx version 2)\n"
        "  htlc receiver: sig pubkey preimage 01      sender refund: sig pubkey \"\" (tx locktime >= timeout_height)\n",
        {
            {"template", RPCArg::Type::STR, RPCArg::Optional::NO, "multisig, inheritance, htlc or custom"},
            {"options", RPCArg::Type::OBJ_USER_KEYS, RPCArg::Optional::NO, "Template options, see above",
                {{"option", RPCArg::Type::STR, RPCArg::Optional::OMITTED, "Template option (see above)"}}},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "The script vault address (starts with thc1y)"},
            {RPCResult::Type::STR_HEX, "script", "The vault script. Every signer needs it to spend, so keep a copy with the seeds."},
            {RPCResult::Type::STR, "asm", "The script in readable form"},
            {RPCResult::Type::STR, "template", "Template used"},
        }},
        RPCExamples{HelpExampleCli("createscriptvault", "multisig '{\"required\":2,\"keys\":[\"<hash1>\",\"<hash2>\",\"<hash3>\"]}'")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    const std::string kind = request.params[0].get_str();
    const UniValue& o = request.params[1].get_obj();
    CScript script;
    if (kind == "multisig") {
        const UniValue& keys = o.find_value("keys").get_array();
        const int required = o.find_value("required").getInt<int>();
        if (keys.size() < 1 || keys.size() > 15) throw JSONRPCError(RPC_INVALID_PARAMETER, "multisig needs 1 to 15 keys");
        if (required < 1 || required > (int)keys.size()) throw JSONRPCError(RPC_INVALID_PARAMETER, "required must be between 1 and the number of keys");
        std::set<std::vector<unsigned char>> seen;
        for (size_t i = 0; i < keys.size(); ++i) {
            const auto h = ParseKeyHash(keys[i], "keys");
            if (!seen.insert(h).second) throw JSONRPCError(RPC_INVALID_PARAMETER, "duplicate key hash");
            script << h << (i == 0 ? OP_CHECKQSIG : OP_CHECKQSIGADD);
        }
        script << required << OP_NUMEQUAL;
    } else if (kind == "inheritance") {
        const auto owner = ParseKeyHash(o.find_value("owner"), "owner");
        const auto heir = ParseKeyHash(o.find_value("heir"), "heir");
        const int64_t n = o.find_value("after_blocks").getInt<int64_t>();
        if (n < 1 || n > 65535) throw JSONRPCError(RPC_INVALID_PARAMETER, "after_blocks must be 1 to 65535 (relative lock limit, about 24 days at 32 seconds)");
        script << OP_IF << owner << OP_CHECKQSIG << OP_ELSE << n << OP_CHECKSEQUENCEVERIFY << OP_DROP << heir << OP_CHECKQSIG << OP_ENDIF;
    } else if (kind == "htlc") {
        const auto receiver = ParseKeyHash(o.find_value("receiver"), "receiver");
        const auto sender = ParseKeyHash(o.find_value("sender"), "sender");
        const std::vector<unsigned char> h = ParseHexV(o.find_value("hash"), "hash");
        if (h.size() != 32) throw JSONRPCError(RPC_INVALID_PARAMETER, "hash must be a 32 byte SHA256");
        const int64_t t = o.find_value("timeout_height").getInt<int64_t>();
        if (t < 1 || t >= LOCKTIME_THRESHOLD) throw JSONRPCError(RPC_INVALID_PARAMETER, "timeout_height must be a block height");
        script << OP_IF << OP_SIZE << 32 << OP_EQUALVERIFY << OP_SHA256 << h << OP_EQUALVERIFY << receiver << OP_CHECKQSIG
               << OP_ELSE << t << OP_CHECKLOCKTIMEVERIFY << OP_DROP << sender << OP_CHECKQSIG << OP_ENDIF;
    } else if (kind == "custom") {
        const std::vector<unsigned char> raw = ParseHexV(o.find_value("script"), "script");
        script = CScript(raw.begin(), raw.end());
        // Every opcode must be known, the THC quantum checks included (they sit above Bitcoin's MAX_OPCODE).
        CScript::const_iterator pc = script.begin();
        opcodetype op;
        std::vector<unsigned char> data;
        while (pc < script.end()) {
            if (!script.GetOp(pc, op, data) || (op > MAX_OPCODE && op != OP_CHECKQSIG && op != OP_CHECKQSIGADD))
                throw JSONRPCError(RPC_INVALID_PARAMETER, "script has invalid opcodes");
        }
        if (script.empty()) throw JSONRPCError(RPC_INVALID_PARAMETER, "script is empty");
    } else {
        throw JSONRPCError(RPC_INVALID_PARAMETER, "template must be multisig, inheritance, htlc or custom");
    }
    return ScriptVaultResult(script, kind);
},
    };
}

static RPCHelpMan signscriptvault()
{
    return RPCHelpMan{"signscriptvault",
        "Make one signer's ML-DSA-44 signature for a script vault input. Each signer runs this with their own seed\n"
        "and passes the result on. Nothing secret leaves this call. Combine with finalizescriptvault.\n",
        {
            {"hexstring", RPCArg::Type::STR, RPCArg::Optional::NO, "The raw transaction hex (complete except the vault witness)"},
            {"txid", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "Vault input txid"},
            {"vout", RPCArg::Type::NUM, RPCArg::Optional::NO, "Vault input output number"},
            {"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "Amount held by the vault output"},
            {"script", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "The vault script from createscriptvault"},
            {"seed", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "This signer's vault seed"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_HEX, "key_hash", "This signer's key hash"},
            {RPCResult::Type::STR_HEX, "pubkey", "This signer's ML-DSA-44 public key"},
            {RPCResult::Type::STR_HEX, "signature", "The signature"},
        }},
        RPCExamples{HelpExampleCli("signscriptvault", "\"<hex>\" \"<txid>\" 0 10 \"<script>\" \"<seed>\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    CMutableTransaction mtx;
    if (!DecodeHexTx(mtx, request.params[0].get_str())) throw JSONRPCError(RPC_DESERIALIZATION_ERROR, "TX decode failed");
    const COutPoint out{Txid::FromUint256(ParseHashV(request.params[1], "txid")), (uint32_t)request.params[2].getInt<int>()};
    const CAmount amount = AmountFromValue(request.params[3]);
    const std::vector<unsigned char> raw = ParseHexV(request.params[4], "script");
    const CScript script(raw.begin(), raw.end());
    std::vector<unsigned char> seed = ParseSeed(request.params[5]);
    Vault v;
    MakeVault(seed, v);
    memory_cleanse(seed.data(), seed.size());
    int idx = -1;
    for (unsigned int i = 0; i < mtx.vin.size(); ++i) if (mtx.vin[i].prevout == out) idx = i;
    if (idx < 0) throw JSONRPCError(RPC_INVALID_PARAMETER, "Input is not in the transaction");
    const uint256 sighash = SignatureHash(script, mtx, idx, SIGHASH_ALL, amount, SigVersion::WITNESS_V0);
    std::vector<unsigned char> sig;
    if (!mldsa44::Sign(v.seckey, sighash, sig)) throw JSONRPCError(RPC_INTERNAL_ERROR, "ML-DSA signing failed");
    UniValue r(UniValue::VOBJ);
    r.pushKV("key_hash", HexStr(v.program));
    r.pushKV("pubkey", HexStr(v.pubkey));
    r.pushKV("signature", HexStr(sig));
    return r;
},
    };
}

static RPCHelpMan finalizescriptvault()
{
    return RPCHelpMan{"finalizescriptvault",
        "Put the witness on a script vault input. For multisig vaults pass the signatures from signscriptvault\n"
        "and they are put in the right order. For other templates pass the witness items yourself\n"
        "(see createscriptvault help). The script is added as the last item.\n",
        {
            {"hexstring", RPCArg::Type::STR, RPCArg::Optional::NO, "The raw transaction hex"},
            {"txid", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "Vault input txid"},
            {"vout", RPCArg::Type::NUM, RPCArg::Optional::NO, "Vault input output number"},
            {"script", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "The vault script"},
            {"signatures", RPCArg::Type::ARR, RPCArg::Default{UniValue::VARR}, "Multisig: results of signscriptvault",
                {{"", RPCArg::Type::OBJ, RPCArg::Optional::OMITTED, "",
                    {{"pubkey", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, ""}, {"signature", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, ""}}}}},
            {"items", RPCArg::Type::ARR, RPCArg::Default{UniValue::VARR}, "Other templates: witness items in hex, bottom first",
                {{"item", RPCArg::Type::STR_HEX, RPCArg::Optional::OMITTED, ""}}},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_HEX, "hex", "The transaction with the vault witness"},
        }},
        RPCExamples{HelpExampleCli("finalizescriptvault", "\"<hex>\" \"<txid>\" 0 \"<script>\" '[{\"pubkey\":\"..\",\"signature\":\"..\"}]'")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    CMutableTransaction mtx;
    if (!DecodeHexTx(mtx, request.params[0].get_str())) throw JSONRPCError(RPC_DESERIALIZATION_ERROR, "TX decode failed");
    const COutPoint out{Txid::FromUint256(ParseHashV(request.params[1], "txid")), (uint32_t)request.params[2].getInt<int>()};
    const std::vector<unsigned char> raw = ParseHexV(request.params[3], "script");
    const CScript script(raw.begin(), raw.end());
    int idx = -1;
    for (unsigned int i = 0; i < mtx.vin.size(); ++i) if (mtx.vin[i].prevout == out) idx = i;
    if (idx < 0) throw JSONRPCError(RPC_INVALID_PARAMETER, "Input is not in the transaction");
    std::vector<std::vector<unsigned char>> stack;
    const UniValue sigs = request.params[4].isNull() ? UniValue(UniValue::VARR) : request.params[4].get_array();
    const UniValue items = request.params[5].isNull() ? UniValue(UniValue::VARR) : request.params[5].get_array();
    if (!sigs.empty() && !items.empty()) throw JSONRPCError(RPC_INVALID_PARAMETER, "Pass signatures or items, not both");
    if (!sigs.empty()) {
        int required = 0;
        std::vector<std::vector<unsigned char>> keyhashes;
        if (!ParseMultisigVaultScript(script, required, keyhashes)) throw JSONRPCError(RPC_INVALID_PARAMETER, "signatures only work with multisig vault scripts, use items");
        std::map<std::vector<unsigned char>, std::pair<std::vector<unsigned char>, std::vector<unsigned char>>> by_hash;
        for (const UniValue& s : sigs.getValues()) {
            const auto pk = ParseHexO(s, "pubkey");
            const auto sg = ParseHexO(s, "signature");
            if (pk.size() != mldsa44::PUBKEY_SIZE || sg.size() != mldsa44::SIG_SIZE) throw JSONRPCError(RPC_INVALID_PARAMETER, "bad pubkey or signature size");
            std::vector<unsigned char> h(32);
            CSHA256().Write(pk.data(), pk.size()).Finalize(h.data());
            by_hash[h] = {sg, pk};
        }
        int have = 0;
        // The first key is checked first, so its signature sits on top: push the last key's pair first.
        for (auto it = keyhashes.rbegin(); it != keyhashes.rend(); ++it) {
            auto f = by_hash.find(*it);
            if (f != by_hash.end() && have < required) {
                stack.push_back(f->second.first);
                stack.push_back(f->second.second);
                ++have;
            } else {
                stack.emplace_back();
                stack.emplace_back();
            }
        }
        if (have < required) throw JSONRPCError(RPC_INVALID_PARAMETER, strprintf("need %d signatures from the vault's keys, got %d", required, have));
    } else {
        for (const UniValue& it : items.getValues()) {
            // An empty string is an empty item (a "not signed" slot or the false branch of an IF).
            if (it.isStr() && it.get_str().empty()) stack.emplace_back();
            else stack.push_back(ParseHexV(it, "item"));
        }
    }
    stack.emplace_back(script.begin(), script.end());
    mtx.vin[idx].scriptWitness.stack = std::move(stack);
    UniValue r(UniValue::VOBJ);
    r.pushKV("hex", EncodeHexTx(CTransaction(mtx)));
    return r;
},
    };
}

static RPCHelpMan createcoldstakingvault()
{
    return RPCHelpMan{"createcoldstakingvault",
        "Create a THC cold staking vault address (thc19). A staking node holds only the stake key seed: it can\n"
        "stake the coins but can never send them anywhere except back into the same vault. The spend key stays\n"
        "offline and is the only key that can move the coins. Both keys are ML-DSA-44 (NIST FIPS 204).\n"
        "Stake with startvaultstaking \"<stake seed>:<spend key hash>\". Spend with signquantumtransaction type cold.\n",
        {
            {"stake_key_hash", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "pubkey_hash of the stake vault key (createquantumvault)"},
            {"spend_key_hash", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "pubkey_hash of the offline spend key (createquantumvault)"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "The cold staking vault address (starts with thc19)"},
            {RPCResult::Type::STR_HEX, "program", "The witness program"},
        }},
        RPCExamples{HelpExampleCli("createcoldstakingvault", "\"<stake hash>\" \"<spend hash>\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    const auto stake = ParseKeyHash(request.params[0], "stake_key_hash");
    const auto spend = ParseKeyHash(request.params[1], "spend_key_hash");
    if (stake == spend) throw JSONRPCError(RPC_INVALID_PARAMETER, "use two different keys, the point is that the staking key cannot spend");
    const auto program = ColdStakeProgram(stake, spend);
    UniValue r(UniValue::VOBJ);
    r.pushKV("address", EncodeDestination(WitnessUnknown{5, program}));
    r.pushKV("program", HexStr(program));
    return r;
},
    };
}

static RPCHelpMan getquantumstatus()
{
    return RPCHelpMan{"getquantumstatus",
        "Show the THC quantum migration state: the canary, Phase A and the old style coin freeze.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::NUM, "height", "Current height"},
            {RPCResult::Type::NUM, "legacy_outputs_end_height", "Height where new old style single key outputs stop (0 = off)"},
            {RPCResult::Type::BOOL, "legacy_outputs_ended", "Phase A in force"},
            {RPCResult::Type::NUM, "backstop_freeze_height", "Height where old style coins freeze at the latest (0 = off)"},
            {RPCResult::Type::NUM_TIME, "backstop_not_before", "Unix time the backstop freeze can never come before, whatever the height (0 = no floor)"},
            {RPCResult::Type::NUM, "canary_height", "Block holding the canary (0 = off)"},
            {RPCResult::Type::STR, "canary_outpoint", /*optional=*/true, "txid:vout of the canary"},
            {RPCResult::Type::STR_HEX, "canary_script", "Canary output script (anyone can add to the bounty by paying it)"},
            {RPCResult::Type::STR, "canary_state", "waiting (before its block), alive, or spent"},
            {RPCResult::Type::NUM, "canary_spent_height", /*optional=*/true, "Block that spent the canary; old style coins are frozen after it"},
            {RPCResult::Type::BOOL, "legacy_frozen", "Old style coins can no longer move"},
        }},
        RPCExamples{HelpExampleCli("getquantumstatus", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    NodeContext& node = EnsureAnyNodeContext(request.context);
    ChainstateManager& chainman = EnsureChainman(node);
    LOCK(cs_main);
    const Consensus::Params& p = chainman.GetConsensus();
    const int height = chainman.ActiveChain().Height();
    const int next = height + 1;
    UniValue r(UniValue::VOBJ);
    r.pushKV("height", height);
    r.pushKV("legacy_outputs_end_height", p.nThcLegacyOutputsEndHeight);
    r.pushKV("legacy_outputs_ended", p.nThcLegacyOutputsEndHeight > 0 && next >= p.nThcLegacyOutputsEndHeight);
    r.pushKV("backstop_freeze_height", p.nThcLegacySunsetHeight);
    r.pushKV("canary_height", p.nThcCanaryHeight);
    r.pushKV("canary_script", HexStr(ThcCanaryScript()));
    std::string state = "off";
    r.pushKV("backstop_not_before", p.nThcLegacySunsetTimeFloor);
    bool frozen = p.nThcLegacySunsetHeight > 0 && next >= p.nThcLegacySunsetHeight && (p.nThcLegacySunsetTimeFloor <= 0 || ThcBackstopTimeReached());
    if (p.nThcCanaryHeight > 0) {
        const COutPoint c = ThcCanaryOutpoint(p.nThcCanaryHeight);
        r.pushKV("canary_outpoint", strprintf("%s:%d", c.hash.GetHex(), c.n));
        if (height < p.nThcCanaryHeight) state = "waiting";
        else if (chainman.ActiveChainstate().CoinsTip().HaveCoin(c)) state = "alive";
        else {
            state = "spent";
            frozen = true;
            r.pushKV("canary_spent_height", ThcCanarySpentHeight());
        }
    }
    r.pushKV("canary_state", state);
    r.pushKV("legacy_frozen", frozen);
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
                {{"seed", RPCArg::Type::STR, RPCArg::Optional::OMITTED, "32 byte thc1z vault seed, or \"<stake seed>:<spend key hash>\" for a cold staking vault"}}},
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
    for (const UniValue& v : request.params[0].get_array().getValues()) {
        std::vector<unsigned char> entry;
        if (!node::ParseVaultStakeEntry(v.get_str(), entry)) throw JSONRPCError(RPC_INVALID_PARAMETER, "each entry must be a 64 hex seed, or seed:spend_key_hash");
        seeds.push_back(std::move(entry));
    }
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
            {RPCResult::Type::NUM, "full_scans", "Full coin set scans since start (between them the list follows each new block)"},
            {RPCResult::Type::STR_AMOUNT, "weight", "THC in mature coins"},
            {RPCResult::Type::NUM, "blocks_staked", "Blocks staked since start"},
            {RPCResult::Type::STR, "last_block", "Last staked block hash"},
            {RPCResult::Type::STR, "last_error", "Last problem, if any"},
            {RPCResult::Type::ARR, "addresses", "Vault addresses", {{RPCResult::Type::STR, "", ""}}},
            {RPCResult::Type::NUM, "maturity", "Blocks a coin waits before it can stake (and a winning coin before it can be spent)"},
            {RPCResult::Type::NUM, "target_spacing", "Seconds per block the chain aims for"},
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
    r.pushKV("full_scans", st.full_scans);
    r.pushKV("weight", ValueFromAmount(st.weight));
    r.pushKV("blocks_staked", st.blocks_staked);
    r.pushKV("last_block", st.last_block_hash);
    r.pushKV("last_error", st.last_error);
    UniValue a(UniValue::VARR);
    for (const auto& addr : st.addresses) a.push_back(addr);
    r.pushKV("addresses", a);
    {
        ChainstateManager& chainman = EnsureAnyChainman(request.context);
        const int next = WITH_LOCK(cs_main, return chainman.ActiveChain().Height()) + 1;
        r.pushKV("maturity", chainman.GetConsensus().CoinbaseMaturity(next));
        r.pushKV("target_spacing", (int64_t)chainman.GetConsensus().TargetSpacing(next));
    }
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
        {"quantum", &createscriptvault},
        {"quantum", &signscriptvault},
        {"quantum", &finalizescriptvault},
        {"quantum", &createcoldstakingvault},
        {"quantum", &getquantumstatus},
    };
    for (const auto& c : commands) t.appendCommand(c.name, &c);
}
