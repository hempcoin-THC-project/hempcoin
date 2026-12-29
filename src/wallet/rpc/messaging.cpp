// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

// THC wallet messaging: post quantum encrypted messages between vault addresses, relayed free by nodes.
// See thcmsg.h for the envelope format and the anti spam rules.

#include <core_io.h>
#include <util/moneystr.h>
#include <util/rbf.h>
#include <crypto/chacha20poly1305.h>
#include <crypto/sha256.h>
#include <script/interpreter.h>
#include <wallet/fees.h>
#include <wallet/coincontrol.h>
#include <wallet/spend.h>
#include <wallet/receive.h>
#include <wallet/walletdb.h>
#include <crypto/mldsa.h>
#include <key_io.h>
#include <random.h>
#include <rpc/util.h>
#include <support/cleanse.h>
#include <thcmsg.h>
#include <util/fs.h>
#include <util/strencodings.h>
#include <util/time.h>
#include <wallet/rpc/util.h>
#include <wallet/vaultspkm.h>
#include <wallet/wallet.h>

#include <univalue.h>

#include <chrono>
#include <fstream>

namespace wallet {

namespace {

Mutex g_store_mutex;

const char* const LETTER_CTX = "THC msg v1";
const char* const KEY_CTX = "THC msg key v1";

std::string AddressOf(const uint256& program)
{
    return EncodeDestination(WitnessUnknown{2, std::vector<unsigned char>(program.begin(), program.end())});
}

uint256 ProgramOf(const std::string& address)
{
    CTxDestination dest = DecodeDestination(address);
    const auto* wu = std::get_if<WitnessUnknown>(&dest);
    if (!wu || wu->GetWitnessVersion() != 2 || wu->GetWitnessProgram().size() != 32) {
        throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Messages go to vault addresses (thc1z...)");
    }
    return uint256{std::span<const unsigned char>(wu->GetWitnessProgram())};
}

struct Keys {
    VaultScriptPubKeyMan::MessagingKeys k;
    thcmsg::Tag tag;
};

Keys GetKeys(const CWallet& wallet)
{
    const VaultScriptPubKeyMan* vault = wallet.GetVaultSPKM();
    if (!vault) throw JSONRPCError(RPC_WALLET_ERROR, "This wallet has no vaults. Run getnewvaultaddress first.");
    Keys keys;
    std::string error;
    if (!vault->GetMessagingKeys(keys.k, error)) throw JSONRPCError(RPC_WALLET_UNLOCK_NEEDED, error);
    keys.tag = thcmsg::TagFor(keys.k.kem_pub);
    return keys;
}

fs::path StorePath(const CWallet& wallet)
{
    return fs::PathFromString(wallet.GetDatabase().Filename()).parent_path() / "thcmessages.dat";
}

//! The local message store: encrypted with a key from the vault seed, so it reads only when unlocked.
UniValue LoadStore(const CWallet& wallet, const Keys& keys) EXCLUSIVE_LOCKS_REQUIRED(g_store_mutex)
{
    UniValue store(UniValue::VOBJ);
    const fs::path path = StorePath(wallet);
    std::ifstream f(path, std::ios::binary);
    if (f) {
        std::vector<unsigned char> data((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        if (data.size() < 12 + AEADChaCha20Poly1305::EXPANSION) throw JSONRPCError(RPC_WALLET_ERROR, "Message store is damaged");
        AEADChaCha20Poly1305 aead{std::as_bytes(std::span{keys.k.store_key})};
        const uint32_t n0 = ReadLE32(data.data());
        const uint64_t n1 = ReadLE64(data.data() + 4);
        std::string plain(data.size() - 12 - AEADChaCha20Poly1305::EXPANSION, '\0');
        if (!aead.Decrypt(std::as_bytes(std::span{data}.subspan(12)), {}, {n0, n1}, std::as_writable_bytes(std::span{plain}))) {
            throw JSONRPCError(RPC_WALLET_ERROR, "Message store does not belong to this wallet's vault seed");
        }
        if (!store.read(plain)) throw JSONRPCError(RPC_WALLET_ERROR, "Message store is damaged");
        memory_cleanse(plain.data(), plain.size());
    }
    for (const char* k : {"messages", "contacts", "blocked", "vaults", "guarding"}) {
        if (!store.exists(k)) store.pushKV(k, UniValue(UniValue::VARR));
    }
    if (!store.exists("seen")) store.pushKV("seen", UniValue(UniValue::VOBJ));
    if (!store.exists("requests")) store.pushKV("requests", UniValue(UniValue::VOBJ));
    if (!store.exists("next_id")) store.pushKV("next_id", 1);
    return store;
}

void SaveStore(const CWallet& wallet, const Keys& keys, const UniValue& store) EXCLUSIVE_LOCKS_REQUIRED(g_store_mutex)
{
    std::string plain = store.write();
    std::vector<unsigned char> out(12 + plain.size() + AEADChaCha20Poly1305::EXPANSION);
    GetStrongRandBytes(std::span<unsigned char>(out.data(), 12));
    AEADChaCha20Poly1305 aead{std::as_bytes(std::span{keys.k.store_key})};
    aead.Encrypt(std::as_bytes(std::span{plain}), {}, {ReadLE32(out.data()), ReadLE64(out.data() + 4)}, std::as_writable_bytes(std::span{out}.subspan(12)));
    memory_cleanse(plain.data(), plain.size());
    const fs::path path = StorePath(wallet);
    const fs::path tmp = path.parent_path() / "thcmessages.dat.new";
    {
        std::ofstream f(tmp, std::ios::binary | std::ios::trunc);
        if (!f) throw JSONRPCError(RPC_WALLET_ERROR, "Cannot write the message store");
        f.write(reinterpret_cast<const char*>(out.data()), out.size());
        if (!f) throw JSONRPCError(RPC_WALLET_ERROR, "Cannot write the message store");
    }
    fs::rename(tmp, path);
}

bool InList(const UniValue& arr, const std::string& v)
{
    for (const auto& e : arr.getValues()) if (e.get_str() == v) return true;
    return false;
}

void SetList(UniValue& store, const char* key, const std::string& v, bool present)
{
    UniValue arr(UniValue::VARR);
    for (const auto& e : store[key].getValues()) if (e.get_str() != v) arr.push_back(e);
    if (present) arr.push_back(v);
    store.pushKV(key, arr);
}

//! Make sure the network knows this wallet's messaging key; refresh a week before it runs out.
bool EnsureAnnounced(const Keys& keys, bool force)
{
    const int64_t now = GetTime();
    auto have = thcmsg::GetPool().KeyFor(keys.k.program);
    if (!force && have && have->first.kem_pub == keys.k.kem_pub && have->second > now + 7 * 86400) return false;
    thcmsg::KeyAnnounce ka;
    ka.sig_pub = keys.k.sig_pub;
    ka.kem_pub = keys.k.kem_pub;
    ka.created = now;
    const int64_t expiry = now + thcmsg::MAX_KEY_TTL;
    const uint256 h = ka.SigningHash(expiry);
    if (!mldsa44::SignWith(KEY_CTX, keys.k.sig_sec, std::span<const unsigned char>(h.begin(), 32), ka.sig)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Could not sign the key announcement");
    }
    thcmsg::Envelope env = thcmsg::MakeKeyEnvelope(ka, expiry);
    thcmsg::Mine(env, now, thcmsg::GetPool().Multiplier());
    std::string reason;
    const auto r = thcmsg::GetPool().Accept(env, now, reason);
    if (r == thcmsg::AcceptResult::INVALID || r == thcmsg::AcceptResult::REJECTED) {
        throw JSONRPCError(RPC_MISC_ERROR, "Key announcement refused: " + reason);
    }
    return true;
}


// ---------------------------------------------------------------------------------------------
// Guarded vaults. A thc1y script vault:
//   IF   <owner> CHECKQSIG VERIFY <a1> CHECKQSIG <a2> CHECKQSIGADD ... 1 NUMEQUAL        owner plus one approver, any time
//   ELSE <delay> CHECKSEQUENCEVERIFY DROP <g1> CHECKQSIG ... <gn> CHECKQSIGADD <k> NUMEQUAL   k guardians once the coins rested
//   ENDIF
// Approval requests and signatures travel as encrypted, signed THC messages whose text starts with "THC/1 ".

const std::string CONTROL_PREFIX = "THC/1 ";
constexpr int64_t BLOCKS_PER_DAY = 86400 / 32;
constexpr size_t MAX_GUARDED_INPUTS = 20;
//! A request nobody answered within this time stops holding its coins.
constexpr int64_t GUARDED_REQUEST_TTL = 3 * 86400;

std::vector<unsigned char> ProgVec(const uint256& p) { return std::vector<unsigned char>(p.begin(), p.end()); }

CScript BuildGuardedScript(const uint256& owner, const std::vector<uint256>& approvers, const std::vector<uint256>& guardians, int required, int64_t delay)
{
    CScript s;
    s << OP_IF << ProgVec(owner) << OP_CHECKQSIG << OP_VERIFY;
    for (size_t i = 0; i < approvers.size(); ++i) s << ProgVec(approvers[i]) << (i == 0 ? OP_CHECKQSIG : OP_CHECKQSIGADD);
    s << 1 << OP_NUMEQUAL << OP_ELSE << delay << OP_CHECKSEQUENCEVERIFY << OP_DROP;
    for (size_t i = 0; i < guardians.size(); ++i) s << ProgVec(guardians[i]) << (i == 0 ? OP_CHECKQSIG : OP_CHECKQSIGADD);
    s << required << OP_NUMEQUAL << OP_ENDIF;
    return s;
}

CScript SpkOf(const CScript& ws)
{
    uint256 program;
    CSHA256().Write(ws.data(), ws.size()).Finalize(program.begin());
    return CScript() << OP_4 << ProgVec(program);
}

std::string VaultAddressOf(const CScript& ws)
{
    uint256 program;
    CSHA256().Write(ws.data(), ws.size()).Finalize(program.begin());
    return EncodeDestination(WitnessUnknown{4, ProgVec(program)});
}

CScript ScriptFromHex(const std::string& hex)
{
    const auto raw = TryParseHex<unsigned char>(hex);
    if (!raw) throw JSONRPCError(RPC_INVALID_PARAMETER, "bad script");
    return CScript(raw->begin(), raw->end());
}

uint256 GuardedSighash(const CMutableTransaction& mtx, unsigned i, const CScript& ws, CAmount amount)
{
    return SignatureHash(ws, mtx, i, SIGHASH_ALL, amount, SigVersion::WITNESS_V0);
}

UniValue StrArray(const std::vector<std::string>& v)
{
    UniValue a(UniValue::VARR);
    for (const auto& x : v) a.push_back(x);
    return a;
}

std::vector<std::string> ArrayStrs(const UniValue& a)
{
    std::vector<std::string> out;
    if (a.isArray()) for (const auto& x : a.getValues()) out.push_back(x.get_str());
    return out;
}

//! Encrypt, sign and relay one message. Throws if the recipient has no messaging key.
void SendText(const Keys& keys, const std::string& to, const std::string& text, int days = 7, const std::string& channel = "")
{
    const uint256 program = ProgramOf(to);
    auto key = thcmsg::GetPool().KeyFor(program);
    if (!key) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, to + " has not turned on messaging yet");
    if (text.size() > thcmsg::MAX_TEXT) throw JSONRPCError(RPC_INVALID_PARAMETER, "message too long");
    const int64_t now = GetTime();
    thcmsg::Letter letter;
    letter.sender_pub = keys.k.sig_pub;
    letter.sent = now;
    letter.text = text;
    const std::vector<unsigned char> secret = ParseHex(channel);
    const thcmsg::Tag tag = secret.size() == 32 ? thcmsg::ChannelTag(secret, key->first.kem_pub) : thcmsg::TagFor(key->first.kem_pub);
    const uint256 h = letter.SigningHash(tag);
    if (!mldsa44::SignWith(LETTER_CTX, keys.k.sig_sec, std::span<const unsigned char>(h.begin(), 32), letter.sig)) throw JSONRPCError(RPC_WALLET_ERROR, "Signing failed");
    unsigned char coins[32];
    GetStrongRandBytes(coins);
    thcmsg::Envelope env;
    const bool ok = thcmsg::Seal(key->first.kem_pub, letter, now + days * 86400LL, coins, env, &tag);
    memory_cleanse(coins, sizeof(coins));
    if (!ok) throw JSONRPCError(RPC_MISC_ERROR, "Encryption failed");
    thcmsg::Mine(env, now, thcmsg::GetPool().Multiplier());
    std::string reason;
    const auto r = thcmsg::GetPool().Accept(env, GetTime(), reason);
    if (r == thcmsg::AcceptResult::INVALID || r == thcmsg::AcceptResult::REJECTED) throw JSONRPCError(RPC_MISC_ERROR, "Message refused: " + reason);
}

void SendControl(const Keys& keys, const std::string& to, const UniValue& obj, const std::string& channel = "")
{
    SendText(keys, to, CONTROL_PREFIX + obj.write(), 7, channel);
}

//! The private channel of a vault record, or "" for records made before channels existed.
std::string ChannelOf(const UniValue& vault)
{
    return vault["channel"].isStr() && vault["channel"].get_str().size() == 64 && IsHex(vault["channel"].get_str()) ? vault["channel"].get_str() : "";
}

//! Every input must be an unspent coin of this vault with exactly the amount the request claims.
//! Signatures only commit to their own input's amount, so this is what stops a request that lies about amounts
//! (and so hides its real fee) from being approved.
bool InputsAreVaultCoins(CWallet& wallet, const CMutableTransaction& mtx, const std::vector<CAmount>& amounts, const CScript& vault_spk)
{
    if (amounts.size() != mtx.vin.size() || mtx.vin.empty()) return false;
    std::map<COutPoint, Coin> coins;
    for (const auto& in : mtx.vin) coins[in.prevout];
    if (coins.size() != mtx.vin.size()) return false; // the same coin twice
    wallet.chain().findCoins(coins);
    for (size_t i = 0; i < mtx.vin.size(); ++i) {
        const Coin& c = coins[mtx.vin[i].prevout];
        if (c.IsSpent() || c.out.scriptPubKey != vault_spk || c.out.nValue != amounts[i]) return false;
    }
    return true;
}

//! Outputs a vault payment may have: value outputs, and at most one OP_RETURN that carries no coins.
bool SaneOutputs(const CMutableTransaction& mtx)
{
    int data = 0;
    for (const auto& o : mtx.vout) {
        if (!o.scriptPubKey.empty() && o.scriptPubKey[0] == OP_RETURN) { if (o.nValue != 0 || ++data > 1) return false; }
        else if (o.nValue <= 0) return false;
    }
    return true;
}

UniValue FindIn(const UniValue& arr, const std::string& field, const std::string& value)
{
    if (arr.isArray()) for (const auto& e : arr.getValues()) if (e[field].isStr() && e[field].get_str() == value) return e;
    return UniValue();
}

//! Readable summary of where a transaction sends coins.
UniValue SummarizeOutputs(const CMutableTransaction& mtx, const CScript& vault_spk)
{
    UniValue outs(UniValue::VARR);
    for (const auto& o : mtx.vout) {
        UniValue e(UniValue::VOBJ);
        CTxDestination d;
        e.pushKV("address", ExtractDestination(o.scriptPubKey, d) ? EncodeDestination(d) : HexStr(o.scriptPubKey));
        e.pushKV("amount", ValueFromAmount(o.nValue));
        e.pushKV("back_to_vault", o.scriptPubKey == vault_spk);
        outs.push_back(e);
    }
    return outs;
}

std::vector<CAmount> AmountsOf(const UniValue& a)
{
    std::vector<CAmount> out;
    for (const auto& x : a.getValues()) out.push_back(x.getInt<int64_t>());
    return out;
}

//! Combine the signatures of an outgoing request into a final transaction and broadcast it once complete.
//! Returns true when the request changed.
bool TryFinalize(CWallet& wallet, UniValue& req, const UniValue& vault)
{
    if (req["status"].get_str() != "waiting") return false;
    CMutableTransaction mtx;
    if (!DecodeHexTx(mtx, req["tx"].get_str())) return false;
    const CScript ws = ScriptFromHex(vault["script"].get_str());
    const bool recovery = req["kind"].get_str() == "recovery";
    const auto approvers = ArrayStrs(vault["approvers"]);
    const auto guardians = ArrayStrs(vault["guardians"]);
    const int required = vault["required"].getInt<int>();
    const UniValue& sigs = req["sigs"];   // input index -> {address: {s, p}}
    for (unsigned i = 0; i < mtx.vin.size(); ++i) {
        const UniValue& per = sigs[std::to_string(i)];
        std::vector<std::vector<unsigned char>> stack;
        auto pair_for = [&](const std::string& who, std::vector<unsigned char>& sig, std::vector<unsigned char>& pub) {
            if (!per.isObject() || !per[who].isObject()) return false;
            auto s = DecodeBase64(per[who]["s"].get_str());
            auto p = DecodeBase64(per[who]["p"].get_str());
            if (!s || !p) return false;
            sig = *s;
            pub = *p;
            return true;
        };
        if (!recovery) {
            // Owner plus the first approver (in script order) who signed this input.
            std::vector<unsigned char> osig, opub;
            if (!pair_for("owner", osig, opub)) return false;
            int chosen = -1;
            std::vector<unsigned char> asig, apub;
            for (size_t a = 0; a < approvers.size() && chosen < 0; ++a) if (pair_for(approvers[a], asig, apub)) chosen = a;
            if (chosen < 0) return false;
            for (size_t a = approvers.size(); a-- > 0;) {
                if ((int)a == chosen) { stack.push_back(asig); stack.push_back(apub); }
                else { stack.emplace_back(); stack.emplace_back(); }
            }
            stack.push_back(osig);
            stack.push_back(opub);
            stack.push_back({1});
        } else {
            std::vector<bool> use(guardians.size(), false);
            int have = 0;
            for (size_t g = 0; g < guardians.size() && have < required; ++g) {
                std::vector<unsigned char> t1, t2;
                if (pair_for(guardians[g], t1, t2)) { use[g] = true; ++have; }
            }
            if (have < required) return false;
            for (size_t g = guardians.size(); g-- > 0;) {
                std::vector<unsigned char> sg, pb;
                if (use[g] && pair_for(guardians[g], sg, pb)) { stack.push_back(sg); stack.push_back(pb); }
                else { stack.emplace_back(); stack.emplace_back(); }
            }
            stack.emplace_back();
        }
        stack.emplace_back(ws.begin(), ws.end());
        mtx.vin[i].scriptWitness.stack = std::move(stack);
    }
    const CTransactionRef tx = MakeTransactionRef(mtx);
    std::string err;
    if (!wallet.chain().broadcastTransaction(tx, wallet.m_default_max_tx_fee, /*relay=*/true, err)) {
        req.pushKV("status", "failed");
        req.pushKV("error", err.find("non-BIP68-final") != std::string::npos ? std::string("The coins have not rested long enough yet") : err);
        return true;
    }
    req.pushKV("status", "sent");
    req.pushKV("txid", tx->GetHash().GetHex());
    return true;
}

//! Handle a control message (invite, approval request, signature, decline). Returns true if the store changed.
bool HandleControl(CWallet& wallet, const Keys& keys, UniValue& store, const std::string& from, const std::vector<unsigned char>& from_pub, const std::string& body)
{
    UniValue m;
    if (!m.read(body) || !m.isObject() || !m["t"].isStr()) return false;
    const std::string t = m["t"].get_str();
    const std::string me = AddressOf(keys.k.program);
    if (t == "invite") {
        if (!m["script"].isStr() || !m["address"].isStr()) return false;
        const CScript ws = ScriptFromHex(m["script"].get_str());
        if (VaultAddressOf(ws) != m["address"].get_str() || m["owner"].get_str() != from) return false;
        // Never trust the description: rebuild the script from the rules it claims and require an exact match,
        // so a guardian or approver always sees the vault's real approvers, guardians, threshold and wait.
        if (ws.size() < 34 || ws[0] != OP_IF || ws[1] != 32) return false;
        // The vault's owner key is the owner's messaging key, so the sender of the invite must be the key in the script.
        if (!std::equal(ws.begin() + 2, ws.begin() + 34, ProgramOf(from).begin())) return false;
        const UniValue existing = FindIn(store["guarding"], "address", m["address"].get_str());
        if (!existing.isNull() && existing["owner"].get_str() != from) return false;
        if (!m["approvers"].isArray() || !m["guardians"].isArray() || !m["required"].isNum() || !m["delay_blocks"].isNum()) return false;
        {
            uint256 owner_prog;
            std::copy(ws.begin() + 2, ws.begin() + 34, owner_prog.begin());
            std::vector<uint256> aprog, gprog;
            for (const char* list : {"approvers", "guardians"}) {
                const auto v = ArrayStrs(m[list]);
                if (std::set<std::string>(v.begin(), v.end()).size() != v.size()) return false; // the same key twice
            }
            for (const auto& a : ArrayStrs(m["approvers"])) aprog.push_back(ProgramOf(a));
            for (const auto& a : ArrayStrs(m["guardians"])) gprog.push_back(ProgramOf(a));
            if (aprog.empty() || gprog.empty()) return false;
            if (BuildGuardedScript(owner_prog, aprog, gprog, m["required"].getInt<int>(), m["delay_blocks"].getInt<int64_t>()) != ws) return false;
        }
        UniValue g(UniValue::VOBJ);
        for (const char* k : {"address", "script", "name", "owner", "approvers", "guardians", "required", "delay_blocks", "channel"}) if (!m[k].isNull()) g.pushKV(k, m[k]);
        UniValue roles(UniValue::VARR);
        for (const auto& a : ArrayStrs(m["approvers"])) if (a == me) roles.push_back("approver");
        for (const auto& a : ArrayStrs(m["guardians"])) if (a == me) roles.push_back("guardian");
        if (roles.empty()) return false;
        g.pushKV("roles", roles);
        g.pushKV("added", GetTime());
        UniValue list(UniValue::VARR);
        for (const auto& e : store["guarding"].getValues()) if (e["address"].get_str() != m["address"].get_str()) list.push_back(e);
        list.push_back(g);
        store.pushKV("guarding", list);
        return true;
    }
    if (t == "req") {
        const std::string vaddr = m["vault"].get_str();
        const UniValue g = FindIn(store["guarding"], "address", vaddr);
        if (g.isNull()) return false;
        const bool recovery = m["kind"].get_str() == "recovery";
        const auto approvers = ArrayStrs(g["approvers"]);
        const auto guardians = ArrayStrs(g["guardians"]);
        if (!recovery && (from != g["owner"].get_str() || std::find(approvers.begin(), approvers.end(), me) == approvers.end())) return false;
        if (recovery && (std::find(guardians.begin(), guardians.end(), from) == guardians.end() || std::find(guardians.begin(), guardians.end(), me) == guardians.end())) return false;
        CMutableTransaction mtx;
        if (!DecodeHexTx(mtx, m["tx"].get_str()) || mtx.vin.size() > MAX_GUARDED_INPUTS) return false;
        if (!SaneOutputs(mtx) || !InputsAreVaultCoins(wallet, mtx, AmountsOf(m["amounts"]), SpkOf(ScriptFromHex(g["script"].get_str())))) return false;
        UniValue req(UniValue::VOBJ);
        req.pushKV("id", m["id"].get_str());
        req.pushKV("dir", "in");
        req.pushKV("kind", recovery ? "recovery" : "send");
        req.pushKV("vault", vaddr);
        req.pushKV("vault_name", g["name"]);
        req.pushKV("from", from);
        req.pushKV("tx", m["tx"]);
        req.pushKV("amounts", m["amounts"]);
        req.pushKV("note", m["note"].isStr() ? m["note"].get_str() : "");
        req.pushKV("outputs", SummarizeOutputs(mtx, SpkOf(ScriptFromHex(g["script"].get_str()))));
        {
            // Every signature commits to its input's amount, so amounts that lie only make the payment invalid.
            CAmount in = 0, out = 0;
            const auto amts = AmountsOf(m["amounts"]);
            for (CAmount a : amts) in += a;
            for (const auto& o : mtx.vout) out += o.nValue;
            if (amts.size() == mtx.vin.size() && in >= out) req.pushKV("fee", ValueFromAmount(in - out));
        }
        req.pushKV("status", "pending");
        req.pushKV("created", GetTime());
        UniValue reqs = store["requests"];
        // Write once: a record we may already have signed is evidence and can never be replaced by a new request.
        if (!reqs["in:" + m["id"].get_str()].isNull()) return false;
        reqs.pushKV("in:" + m["id"].get_str(), req);
        store.pushKV("requests", reqs);
        return true;
    }
    if (t == "sig" || t == "no") {
        const std::string key = "out:" + m["id"].get_str();
        UniValue reqs = store["requests"];
        UniValue req = reqs[key];
        if (!req.isObject()) return false;
        // A cancelled or expired request may already have had its coins reused; late answers are ignored.
        if (req["status"].get_str() == "cancelled") return false;
        if (req["status"].get_str() == "waiting" && req["created"].getInt<int64_t>() + GUARDED_REQUEST_TTL < GetTime()) return false;
        UniValue vault = FindIn(store["vaults"], "address", req["vault"].get_str());
        if (vault.isNull()) vault = FindIn(store["guarding"], "address", req["vault"].get_str());
        if (vault.isNull()) return false;
        const bool recovery = req["kind"].get_str() == "recovery";
        const auto allowed = ArrayStrs(vault[recovery ? "guardians" : "approvers"]);
        if (std::find(allowed.begin(), allowed.end(), from) == allowed.end()) return false;
        if (t == "no") {
            UniValue declined = req["declined"].isArray() ? req["declined"] : UniValue(UniValue::VARR);
            const auto already = ArrayStrs(declined);
            if (std::find(already.begin(), already.end(), from) == already.end()) declined.push_back(from);
            req.pushKV("declined", declined);
            // Once too many have said no for it ever to finish, give its coins back so new requests can use them.
            const size_t needed = recovery ? (size_t)vault["required"].getInt<int>() : 1;
            if (req["status"].get_str() == "waiting" && allowed.size() - declined.size() < needed) req.pushKV("status", "declined");
            reqs.pushKV(key, req);
            store.pushKV("requests", reqs);
            return true;
        }
        CMutableTransaction mtx;
        if (!DecodeHexTx(mtx, req["tx"].get_str())) return false;
        const int i = m["i"].getInt<int>();
        const auto amounts = AmountsOf(req["amounts"]);
        if (i < 0 || i >= (int)mtx.vin.size() || i >= (int)amounts.size()) return false;
        const auto sig = DecodeBase64(m["s"].get_str());
        if (!sig) return false;
        const uint256 h = GuardedSighash(mtx, i, ScriptFromHex(vault["script"].get_str()), amounts[i]);
        if (!mldsa44::Verify(*sig, std::span<const unsigned char>(h.begin(), 32), from_pub)) return false;
        UniValue sigs = req["sigs"];
        UniValue per = sigs[std::to_string(i)].isObject() ? sigs[std::to_string(i)] : UniValue(UniValue::VOBJ);
        UniValue pair(UniValue::VOBJ);
        pair.pushKV("s", m["s"].get_str());
        pair.pushKV("p", EncodeBase64(from_pub));
        per.pushKV(from, pair);
        sigs.pushKV(std::to_string(i), per);
        req.pushKV("sigs", sigs);
        TryFinalize(wallet, req, vault);
        reqs.pushKV(key, req);
        store.pushKV("requests", reqs);
        return true;
    }
    return false;
}

//! Pull new envelopes for this wallet out of the pool into the store.
//! Read a guarded vault script back into its parts (the inverse of BuildGuardedScript, checked by rebuilding it).
bool ParseGuardedScript(const CScript& ws, uint256& owner, std::vector<uint256>& approvers, std::vector<uint256>& guardians, int& required, int64_t& delay)
{
    std::vector<uint256> progs_if, progs_else;
    std::vector<int64_t> nums;
    bool in_else = false, seen_owner = false;
    CScript::const_iterator pc = ws.begin();
    opcodetype op;
    std::vector<unsigned char> data;
    while (pc < ws.end()) {
        if (!ws.GetOp(pc, op, data)) return false;
        if (op == OP_ELSE) { in_else = true; continue; }
        if (data.size() == 32) {
            const uint256 prog{std::span<const unsigned char>(data)};
            if (!in_else && !seen_owner) { owner = prog; seen_owner = true; }
            else (in_else ? progs_else : progs_if).push_back(prog);
        } else if (op >= OP_1 && op <= OP_16) {
            nums.push_back(CScript::DecodeOP_N(op));
        } else if (op <= OP_PUSHDATA4 && !data.empty()) {
            try { nums.push_back(CScriptNum(data, false, 5).GetInt64()); } catch (...) { return false; }
        }
    }
    // nums: 1 (one approver), delay, required
    if (!seen_owner || nums.size() != 3) return false;
    approvers = progs_if;
    guardians = progs_else;
    delay = nums[1];
    required = (int)nums[2];
    return BuildGuardedScript(owner, approvers, guardians, required, delay) == ws;
}

//! The recovery record of a guarded vault: 0x01 | channel (32) | name length | name | script. See CWallet::ProcessRecoveryRecord.
std::vector<unsigned char> GuardedRecordPlain(const CScript& ws, const std::string& name, const std::string& channel_hex)
{
    std::vector<unsigned char> p{0x01};
    std::vector<unsigned char> ch = ParseHex(channel_hex);
    ch.resize(32, 0);
    p.insert(p.end(), ch.begin(), ch.end());
    const std::string n = name.substr(0, 60);
    p.push_back((unsigned char)n.size());
    p.insert(p.end(), n.begin(), n.end());
    p.insert(p.end(), ws.begin(), ws.end());
    return p;
}

//! Publish a guarded vault's recovery record (a small transaction paid by this wallet). Returns the txid.
std::string PublishGuardedRecord(CWallet& wallet, const CScript& ws, const std::string& name, const std::string& channel_hex)
{
    LOCK(wallet.cs_wallet);
    VaultScriptPubKeyMan* vault = wallet.GetVaultSPKM();
    if (!vault) throw JSONRPCError(RPC_WALLET_ERROR, "This wallet has no vaults");
    const auto rec = vault->SealRecoveryRecord(GuardedRecordPlain(ws, name, channel_hex));
    if (!rec) throw JSONRPCError(RPC_WALLET_UNLOCK_NEEDED, "Unlock the wallet to write the recovery record");
    CCoinControl cc;
    // Change into a vault, so a wallet restored from the 24 words also keeps this transaction (and can show the record).
    if (auto change = vault->GetNewVaultDestination(/*internal=*/true)) cc.destChange = *change;
    auto res = CreateTransaction(wallet, {CRecipient{CNoDestination(*rec), 0, false}}, std::nullopt, cc, /*sign=*/true);
    if (!res) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "Could not pay for the recovery record: " + util::ErrorString(res).original);
    wallet.CommitTransaction(res->tx, {}, {});
    return res->tx->GetHash().GetHex();
}

//! The wallet transaction holding this guarded vault's recovery record, if any: txid and confirmations.
std::optional<std::pair<std::string, int>> FindGuardedRecord(CWallet& wallet, const CScript& ws)
{
    LOCK(wallet.cs_wallet);
    VaultScriptPubKeyMan* vault = wallet.GetVaultSPKM();
    if (!vault) return std::nullopt;
    std::optional<std::pair<std::string, int>> best;
    for (const auto& [txid, wtx] : wallet.mapWallet) {
        for (const CTxOut& o : wtx.tx->vout) {
            if (!VaultScriptPubKeyMan::IsRecoveryRecord(o.scriptPubKey)) continue;
            const auto plain = vault->OpenRecoveryRecord(o.scriptPubKey);
            if (!plain || plain->size() < 34 || (*plain)[0] != 0x01) continue;
            const size_t nl = (*plain)[33];
            if (plain->size() < 34 + nl) continue;
            if (CScript(plain->begin() + 34 + nl, plain->end()) != ws) continue;
            const int conf = wallet.GetTxDepthInMainChain(wtx);
            if (conf < 0) continue;   // conflicted or abandoned
            if (!best || conf > best->second) best = std::make_pair(txid.GetHex(), conf);
        }
    }
    return best;
}

//! Guarded vaults the wallet knows (its file, a backup, or a recovery record) but the message store does not list
//! (a restore from words or an old backup loses the store): rebuild their entries from the script.
int AdoptGuarded(CWallet& wallet, const Keys& keys, UniValue& store)
{
    std::vector<CScript> scripts;
    {
        LOCK(wallet.cs_wallet);
        if (VaultScriptPubKeyMan* vault = wallet.GetVaultSPKM()) scripts = vault->GetGuardedScripts();
    }
    std::set<std::string> listed;
    for (const auto& v : store["vaults"].getValues()) if (v["script"].isStr()) listed.insert(v["script"].get_str());
    UniValue list = store["vaults"];
    int added = 0;
    for (const CScript& ws : scripts) {
        if (listed.count(HexStr(ws))) continue;
        uint256 owner;
        std::vector<uint256> aprog, gprog;
        int required = 0;
        int64_t delay = 0;
        if (!ParseGuardedScript(ws, owner, aprog, gprog, required, delay)) continue;
        const std::string address = VaultAddressOf(ws);
        std::string name = "Restored vault", channel;
        {
            LOCK(wallet.cs_wallet);
            if (const auto* e = wallet.FindAddressBookEntry(DecodeDestination(address))) {
                if (!e->GetLabel().empty()) name = e->GetLabel();
                auto it = e->receive_requests.find("thc_guarded_channel");
                if (it != e->receive_requests.end()) channel = it->second;
            }
        }
        UniValue appr(UniValue::VARR), guard(UniValue::VARR);
        for (const auto& a : aprog) appr.push_back(AddressOf(a));
        for (const auto& g : gprog) guard.push_back(AddressOf(g));
        UniValue info(UniValue::VOBJ);
        info.pushKV("address", address);
        info.pushKV("script", HexStr(ws));
        info.pushKV("name", name);
        info.pushKV("owner", AddressOf(owner));
        info.pushKV("owner_key", AddressOf(owner));
        info.pushKV("approvers", appr);
        info.pushKV("guardians", guard);
        info.pushKV("required", required);
        info.pushKV("delay_blocks", delay);
        if (!channel.empty()) info.pushKV("channel", channel);
        info.pushKV("created", GetTime());
        info.pushKV("restored", true);
        list.push_back(info);
        for (const auto& a : appr.getValues()) if (!InList(store["contacts"], a.get_str())) SetList(store, "contacts", a.get_str(), true);
        for (const auto& g : guard.getValues()) if (!InList(store["contacts"], g.get_str())) SetList(store, "contacts", g.get_str(), true);
        ++added;
    }
    if (added) store.pushKV("vaults", list);
    return added;
}

int Sync(CWallet& wallet, const Keys& keys, UniValue& store)
{
    int adopted = AdoptGuarded(wallet, keys, store);
    const int64_t now = GetTime();
    UniValue seen = store["seen"];
    UniValue fresh(UniValue::VOBJ);
    for (const auto& k : seen.getKeys()) if (seen[k].getInt<int64_t>() > now) fresh.pushKV(k, seen[k]);
    UniValue messages = store["messages"];
    int64_t next_id = store["next_id"].getInt<int64_t>();
    int added = 0;
    // Open everything new first, then handle it in the order it was written (invites before anything else
    // sent in the same second), so a request is never seen before the invite that explains it.
    struct Opened { std::string hh; thcmsg::Letter letter; std::string from; bool invite; };
    std::vector<Opened> opened;
    std::vector<thcmsg::Tag> tags{keys.tag};
    for (const char* list : {"vaults", "guarding"}) {
        if (!store[list].isArray()) continue;
        for (const auto& v : store[list].getValues()) {
            const std::string ch = ChannelOf(v);
            if (!ch.empty()) tags.push_back(thcmsg::ChannelTag(ParseHex(ch), keys.k.kem_pub));
        }
    }
    std::vector<std::tuple<uint256, thcmsg::Envelope, thcmsg::Tag>> found;
    for (const auto& tag : tags) for (auto& [hash, env] : thcmsg::GetPool().ForTag(tag)) found.emplace_back(hash, env, tag);
    for (const auto& [hash, env, tag] : found) {
        const std::string hh = hash.GetHex();
        if (fresh.exists(hh)) continue;
        fresh.pushKV(hh, env.expiry);
        Opened o;
        o.hh = hh;
        std::string error;
        if (!thcmsg::Open(keys.k.kem_sec, tag, env, o.letter, error)) continue;
        o.from = AddressOf(o.letter.SenderProgram());
        if (InList(store["blocked"], o.from)) continue;
        o.invite = o.letter.text.rfind(CONTROL_PREFIX, 0) == 0 && o.letter.text.find("\"t\":\"invite\"") != std::string::npos;
        opened.push_back(std::move(o));
    }
    std::stable_sort(opened.begin(), opened.end(), [](const Opened& a, const Opened& b) {
        if (a.letter.sent != b.letter.sent) return a.letter.sent < b.letter.sent;
        return a.invite && !b.invite;
    });
    for (const auto& o : opened) {
        const std::string& hh = o.hh;
        const thcmsg::Letter& letter = o.letter;
        const std::string& from = o.from;
        if (letter.text.rfind(CONTROL_PREFIX, 0) == 0) {
            try {
                if (HandleControl(wallet, keys, store, from, letter.sender_pub, letter.text.substr(CONTROL_PREFIX.size()))) ++added;
            } catch (const std::exception&) {
            } catch (const UniValue&) {
            }
            continue;
        }
        UniValue m(UniValue::VOBJ);
        m.pushKV("id", next_id++);
        m.pushKV("folder", InList(store["contacts"], from) ? "inbox" : "requests");
        m.pushKV("from", from);
        m.pushKV("to", AddressOf(keys.k.program));
        m.pushKV("time", letter.sent);
        m.pushKV("received", now);
        m.pushKV("text", letter.text);
        m.pushKV("read", false);
        m.pushKV("envelope", hh);
        messages.push_back(m);
        ++added;
    }
    store.pushKV("seen", fresh);
    store.pushKV("messages", messages);
    store.pushKV("next_id", next_id);
    return added + adopted;
}

std::shared_ptr<CWallet> UnlockedWallet(const JSONRPCRequest& request)
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return nullptr;
    LOCK(pwallet->cs_wallet);
    EnsureWalletIsUnlocked(*pwallet);
    return pwallet;
}

const RPCResult MESSAGE_RESULT{RPCResult::Type::OBJ, "", "", {
    {RPCResult::Type::NUM, "id", "Message number in this wallet"},
    {RPCResult::Type::STR, "folder", "inbox, requests (sender not in contacts) or sent"},
    {RPCResult::Type::STR, "from", "Sender vault address (signature checked)"},
    {RPCResult::Type::STR, "to", "Recipient vault address"},
    {RPCResult::Type::NUM_TIME, "time", "When it was written (sender's clock)"},
    {RPCResult::Type::STR, "text", "Message text"},
    {RPCResult::Type::BOOL, "read", "Opened before"},
}, /*skip_type_check=*/true};

} // namespace

RPCHelpMan enablemessaging()
{
    return RPCHelpMan{"enablemessaging",
        "Turn on post quantum messaging for this wallet. Publishes a signed ML-KEM-768 key for your first vault\n"
        "address so others can write to you. Free: no fee, nothing on chain. Wallet must be unlocked.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "Your messaging address (your first vault address)"},
            {RPCResult::Type::BOOL, "announced", "A fresh key announcement went out"},
        }},
        RPCExamples{HelpExampleCli("enablemessaging", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    const bool announced = EnsureAnnounced(keys, /*force=*/true);
    {
        LOCK(g_store_mutex);
        UniValue store = LoadStore(*pwallet, keys);
        store.pushKV("enabled", true);
        SaveStore(*pwallet, keys, store);
    }
    UniValue r(UniValue::VOBJ);
    r.pushKV("address", AddressOf(keys.k.program));
    r.pushKV("announced", announced);
    return r;
},
    };
}

RPCHelpMan getmessaginginfo()
{
    return RPCHelpMan{"getmessaginginfo",
        "Messaging status of this wallet and of the node's message pool.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::BOOL, "enabled", "Messaging turned on in this wallet"},
            {RPCResult::Type::STR, "address", /*optional=*/true, "Your messaging address"},
            {RPCResult::Type::BOOL, "key_published", /*optional=*/true, "The node holds your key announcement"},
            {RPCResult::Type::NUM, "unread", /*optional=*/true, "Unread inbox messages"},
            {RPCResult::Type::NUM, "requests", /*optional=*/true, "Messages waiting in Requests"},
            {RPCResult::Type::NUM, "pool_messages", "Messages held by this node"},
            {RPCResult::Type::NUM, "pool_keys", "Key announcements held by this node"},
            {RPCResult::Type::NUM, "pool_bytes", "Bytes used"},
            {RPCResult::Type::NUM, "work_multiplier", "Extra proof of work asked while the pool is busy (1 = normal)"},
        }, /*skip_type_check=*/true},
        RPCExamples{HelpExampleCli("getmessaginginfo", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    UniValue r(UniValue::VOBJ);
    const bool unlocked = WITH_LOCK(pwallet->cs_wallet, return !pwallet->IsLocked());
    const bool exists = fs::exists(StorePath(*pwallet));
    r.pushKV("enabled", exists);
    if (unlocked && pwallet->GetVaultSPKM()) {
        try {
            Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
            r.pushKV("address", AddressOf(keys.k.program));
            r.pushKV("key_published", thcmsg::GetPool().KeyFor(keys.k.program).has_value());
            if (exists) {
                LOCK(g_store_mutex);
                UniValue store = LoadStore(*pwallet, keys);
                if (Sync(*pwallet, keys, store)) SaveStore(*pwallet, keys, store);
                int unread = 0, req = 0;
                for (const auto& m : store["messages"].getValues()) {
                    if (m["folder"].get_str() == "inbox" && !m["read"].get_bool()) ++unread;
                    if (m["folder"].get_str() == "requests") ++req;
                }
                r.pushKV("unread", unread);
                r.pushKV("requests", req);
            }
        } catch (const UniValue&) {
        }
    }
    const auto info = thcmsg::GetPool().GetInfo();
    r.pushKV("pool_messages", (uint64_t)info.count);
    r.pushKV("pool_keys", (uint64_t)info.keys);
    r.pushKV("pool_bytes", (uint64_t)info.bytes);
    r.pushKV("work_multiplier", (uint64_t)info.multiplier);
    return r;
},
    };
}

RPCHelpMan sendmessage()
{
    return RPCHelpMan{"sendmessage",
        "Send an end to end encrypted message to a vault address that has turned on messaging.\n"
        "Encrypted with ML-KEM-768 (FIPS 203) and ChaCha20-Poly1305, signed by your vault key (FIPS 204).\n"
        "No fee. Your computer does a few seconds of proof of work instead, which is what stops spam.\n",
        {
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Recipient vault address (thc1z...)"},
            {"text", RPCArg::Type::STR, RPCArg::Optional::NO, "Message, up to 4000 bytes"},
            {"days", RPCArg::Type::NUM, RPCArg::Default{7}, "Days the network keeps it for delivery (1 to 7). Longer costs more work."},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::NUM, "id", "Message number in this wallet"},
            {RPCResult::Type::STR, "envelope", "Envelope hash"},
            {RPCResult::Type::NUM, "work_seconds", "Time spent on proof of work"},
        }},
        RPCExamples{HelpExampleCli("sendmessage", "\"thc1z...\" \"hello\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string to = request.params[0].get_str();
    const uint256 program = ProgramOf(to);
    const std::string text = request.params[1].get_str();
    if (text.empty()) throw JSONRPCError(RPC_INVALID_PARAMETER, "Empty message");
    if (text.size() > thcmsg::MAX_TEXT) throw JSONRPCError(RPC_INVALID_PARAMETER, "Message too long (4000 bytes max)");
    const int days = request.params[2].isNull() ? 7 : request.params[2].getInt<int>();
    if (days < 1 || days > 7) throw JSONRPCError(RPC_INVALID_PARAMETER, "days must be 1 to 7");

    auto key = thcmsg::GetPool().KeyFor(program);
    if (!key) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "That address has not turned on messaging yet (no key seen on the network)");

    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    EnsureAnnounced(keys, /*force=*/false);   // so they can write back

    const int64_t now = GetTime();
    thcmsg::Letter letter;
    letter.sender_pub = keys.k.sig_pub;
    letter.sent = now;
    letter.text = text;
    const thcmsg::Tag to_tag = thcmsg::TagFor(key->first.kem_pub);
    const uint256 h = letter.SigningHash(to_tag);
    if (!mldsa44::SignWith(LETTER_CTX, keys.k.sig_sec, std::span<const unsigned char>(h.begin(), 32), letter.sig)) {
        throw JSONRPCError(RPC_WALLET_ERROR, "Signing failed");
    }
    unsigned char coins[32];
    GetStrongRandBytes(coins);
    thcmsg::Envelope env;
    const bool sealed = thcmsg::Seal(key->first.kem_pub, letter, now + days * 86400LL, coins, env);
    memory_cleanse(coins, sizeof(coins));
    if (!sealed) throw JSONRPCError(RPC_MISC_ERROR, "Encryption failed");

    const auto t0 = std::chrono::steady_clock::now();
    thcmsg::Mine(env, now, thcmsg::GetPool().Multiplier());
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::string reason;
    const auto r = thcmsg::GetPool().Accept(env, GetTime(), reason);
    if (r == thcmsg::AcceptResult::INVALID || r == thcmsg::AcceptResult::REJECTED) throw JSONRPCError(RPC_MISC_ERROR, "Message refused: " + reason);

    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    const int64_t id = store["next_id"].getInt<int64_t>();
    UniValue m(UniValue::VOBJ);
    m.pushKV("id", id);
    m.pushKV("folder", "sent");
    m.pushKV("from", AddressOf(keys.k.program));
    m.pushKV("to", to);
    m.pushKV("time", now);
    m.pushKV("text", text);
    m.pushKV("read", true);
    m.pushKV("envelope", env.GetHash().GetHex());
    UniValue msgs = store["messages"];
    msgs.push_back(m);
    store.pushKV("messages", msgs);
    store.pushKV("next_id", id + 1);
    store.pushKV("enabled", true);
    if (!InList(store["contacts"], to)) SetList(store, "contacts", to, true);
    SaveStore(*pwallet, keys, store);

    UniValue out(UniValue::VOBJ);
    out.pushKV("id", id);
    out.pushKV("envelope", env.GetHash().GetHex());
    out.pushKV("work_seconds", std::round(secs * 100) / 100);
    return out;
},
    };
}

RPCHelpMan listmessages()
{
    return RPCHelpMan{"listmessages",
        "List messages, newest first. Checks the node for new ones first. Wallet must be unlocked.\n"
        "Messages from addresses that are not in your contacts land in requests, not the inbox.\n",
        {
            {"folder", RPCArg::Type::STR, RPCArg::Default{"inbox"}, "inbox, requests, sent or all"},
            {"count", RPCArg::Type::NUM, RPCArg::Default{100}, "Most to return"},
            {"mark_read", RPCArg::Type::BOOL, RPCArg::Default{false}, "Mark the returned messages read"},
        },
        RPCResult{RPCResult::Type::ARR, "", "", {MESSAGE_RESULT}},
        RPCExamples{HelpExampleCli("listmessages", "") + HelpExampleCli("listmessages", "requests")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string folder = request.params[0].isNull() ? "inbox" : request.params[0].get_str();
    if (folder != "inbox" && folder != "requests" && folder != "sent" && folder != "all") throw JSONRPCError(RPC_INVALID_PARAMETER, "folder must be inbox, requests, sent or all");
    const int count = request.params[1].isNull() ? 100 : request.params[1].getInt<int>();
    const bool mark = !request.params[2].isNull() && request.params[2].get_bool();
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    if (fs::exists(StorePath(*pwallet))) EnsureAnnounced(keys, /*force=*/false);

    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    bool dirty = Sync(*pwallet, keys, store) > 0;
    const auto& all = store["messages"].getValues();
    UniValue out(UniValue::VARR);
    UniValue updated(UniValue::VARR);
    std::vector<size_t> picked;
    for (size_t i = all.size(); i-- > 0 && (int)picked.size() < count;) {
        if (folder == "all" || all[i]["folder"].get_str() == folder) picked.push_back(i);
    }
    for (size_t i = 0; i < all.size(); ++i) {
        UniValue m = all[i];
        if (mark && std::find(picked.begin(), picked.end(), i) != picked.end() && !m["read"].get_bool()) {
            m.pushKV("read", true);
            dirty = true;
        }
        updated.push_back(m);
    }
    for (size_t i : picked) {
        UniValue m = updated[i];
        UniValue shown(UniValue::VOBJ);
        for (const char* k : {"id", "folder", "from", "to", "time", "text", "read"}) shown.pushKV(k, m[k]);
        out.push_back(shown);
    }
    if (dirty) {
        store.pushKV("messages", updated);
        SaveStore(*pwallet, keys, store);
    }
    return out;
},
    };
}

RPCHelpMan messagecontact()
{
    return RPCHelpMan{"messagecontact",
        "Manage who can reach your inbox. accept: move their messages from requests to the inbox.\n"
        "block: drop everything from them now and later. unblock and remove undo those.\n",
        {
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Vault address (ignored for list)"},
            {"action", RPCArg::Type::STR, RPCArg::Optional::NO, "accept, block, unblock, remove or list"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::ARR, "contacts", "", {{RPCResult::Type::STR, "", ""}}},
            {RPCResult::Type::ARR, "blocked", "", {{RPCResult::Type::STR, "", ""}}},
        }},
        RPCExamples{HelpExampleCli("messagecontact", "\"thc1z...\" block")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string addr = request.params[0].get_str();
    const std::string action = request.params[1].get_str();
    if (action != "list") ProgramOf(addr);
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    UniValue msgs(UniValue::VARR);
    if (action == "accept") {
        SetList(store, "contacts", addr, true);
        SetList(store, "blocked", addr, false);
        for (auto m : store["messages"].getValues()) {
            if (m["folder"].get_str() == "requests" && m["from"].get_str() == addr) m.pushKV("folder", "inbox");
            msgs.push_back(m);
        }
        store.pushKV("messages", msgs);
    } else if (action == "block") {
        SetList(store, "blocked", addr, true);
        SetList(store, "contacts", addr, false);
        for (const auto& m : store["messages"].getValues()) {
            if (m["folder"].get_str() != "sent" && m["from"].get_str() == addr) continue;
            msgs.push_back(m);
        }
        store.pushKV("messages", msgs);
    } else if (action == "unblock") {
        SetList(store, "blocked", addr, false);
    } else if (action == "remove") {
        SetList(store, "contacts", addr, false);
    } else if (action == "list") {
    } else {
        throw JSONRPCError(RPC_INVALID_PARAMETER, "action must be accept, block, unblock or remove");
    }
    if (action != "list") SaveStore(*pwallet, keys, store);
    UniValue r(UniValue::VOBJ);
    r.pushKV("contacts", store["contacts"]);
    r.pushKV("blocked", store["blocked"]);
    return r;
},
    };
}

RPCHelpMan deletemessage()
{
    return RPCHelpMan{"deletemessage",
        "Delete a message from this wallet.\n",
        {{"id", RPCArg::Type::NUM, RPCArg::Optional::NO, "Message number"}},
        RPCResult{RPCResult::Type::BOOL, "", "true if it was found"},
        RPCExamples{HelpExampleCli("deletemessage", "4")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const int64_t id = request.params[0].getInt<int64_t>();
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    UniValue msgs(UniValue::VARR);
    bool found = false;
    for (const auto& m : store["messages"].getValues()) {
        if (m["id"].getInt<int64_t>() == id) { found = true; continue; }
        msgs.push_back(m);
    }
    store.pushKV("messages", msgs);
    if (found) SaveStore(*pwallet, keys, store);
    return found;
},
    };
}


namespace {
UniValue GuardedUtxos(const CWallet& wallet, const CScript& spk, const UniValue& reqs, CAmount& total) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    // Coins already promised to a waiting request are left out.
    std::set<std::string> busy;
    for (const auto& k : reqs.getKeys()) {
        const UniValue& r = reqs[k];
        if (r["dir"].get_str() != "out" || r["status"].get_str() != "waiting") continue;
        if (r["created"].getInt<int64_t>() + GUARDED_REQUEST_TTL < GetTime()) continue; // expired: its coins are free again
        CMutableTransaction mtx;
        if (DecodeHexTx(mtx, r["tx"].get_str())) for (const auto& in : mtx.vin) busy.insert(in.prevout.ToString());
    }
    UniValue out(UniValue::VARR);
    total = 0;
    for (const auto& [hash, wtx] : wallet.mapWallet) {
        if (wallet.GetTxDepthInMainChain(wtx) < 1 || wallet.GetTxBlocksToMaturity(wtx) > 0) continue; // immature stake rewards can not be spent yet
        for (unsigned n = 0; n < wtx.tx->vout.size(); ++n) {
            const auto& o = wtx.tx->vout[n];
            if (o.scriptPubKey != spk) continue;
            const COutPoint op{wtx.tx->GetHash(), n};
            if (wallet.IsSpent(op) || busy.count(op.ToString())) continue;
            UniValue u(UniValue::VOBJ);
            u.pushKV("txid", wtx.tx->GetHash().GetHex());
            u.pushKV("vout", (int)n);
            u.pushKV("amount", o.nValue);
            u.pushKV("depth", wallet.GetTxDepthInMainChain(wtx));
            out.push_back(u);
            total += o.nValue;
        }
    }
    return out;
}

//! Weight estimate for a guarded spend: one full signature pair per required signer, empty pairs for the rest.
int64_t GuardedVsize(size_t inputs, size_t outputs, size_t script_len, size_t signers, size_t empty_slots)
{
    const int64_t base = 10 + inputs * 41 + outputs * 43;
    const int64_t pair = 3 + mldsa44::SIG_SIZE + 3 + mldsa44::PUBKEY_SIZE;
    const int64_t wit = 2 + inputs * (1 + signers * pair + empty_slots * 2 + 2 + 3 + script_len);
    return (base * 4 + wit + 3) / 4;
}
} // namespace

RPCHelpMan createguardedvault()
{
    return RPCHelpMan{"createguardedvault",
        "Create a guarded vault (thc1y). Moving its coins needs this wallet's key plus one approver, any time.\n"
        "If this wallet is lost, the guardians (required of them) can move the coins once they have sat untouched\n"
        "for delay_days. Approvers and guardians are vault addresses with messaging on; they get an invite by message.\n"
        "Coins in it count in your balance but ordinary sends never touch them. Use guardedsend.\n",
        {
            {"approvers", RPCArg::Type::ARR, RPCArg::Optional::NO, "Messaging addresses that can approve sends (1 to 5)", {{"address", RPCArg::Type::STR, RPCArg::Optional::OMITTED, ""}}},
            {"guardians", RPCArg::Type::ARR, RPCArg::Optional::NO, "Messaging addresses that can recover (1 to 7)", {{"address", RPCArg::Type::STR, RPCArg::Optional::OMITTED, ""}}},
            {"required", RPCArg::Type::NUM, RPCArg::Optional::NO, "Guardians needed to recover"},
            {"delay_days", RPCArg::Type::NUM, RPCArg::Default{14}, "Days the coins must rest before guardians can recover (1 to 24)"},
            {"name", RPCArg::Type::STR, RPCArg::Default{"Savings"}, "A name for it"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "The guarded vault address (thc1y...). Send savings here."},
            {RPCResult::Type::STR_HEX, "script", "The vault script (also stored in the wallet and sent to every guardian)"},
            {RPCResult::Type::ARR, "invited", "", {{RPCResult::Type::STR, "", ""}}},
            {RPCResult::Type::STR, "recovery_record", "txid of the encrypted recovery record that lets the 24 words restore this vault, or why it is missing"},
        }},
        RPCExamples{HelpExampleCli("createguardedvault", "'[\"thc1z..laptop\"]' '[\"thc1z..sister\",\"thc1z..friend\",\"thc1z..laptop\"]' 2 14 Savings")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const auto approvers = ArrayStrs(request.params[0]);
    const auto guardians = ArrayStrs(request.params[1]);
    const int required = request.params[2].getInt<int>();
    const int days = request.params[3].isNull() ? 14 : request.params[3].getInt<int>();
    const std::string name = request.params[4].isNull() ? "Savings" : request.params[4].get_str();
    if (approvers.empty() || approvers.size() > 5) throw JSONRPCError(RPC_INVALID_PARAMETER, "Pick 1 to 5 approvers");
    if (guardians.empty() || guardians.size() > 7) throw JSONRPCError(RPC_INVALID_PARAMETER, "Pick 1 to 7 guardians");
    if (required < 1 || required > (int)guardians.size()) throw JSONRPCError(RPC_INVALID_PARAMETER, "required must be 1 to the number of guardians");
    if (days < 1 || days > 24) throw JSONRPCError(RPC_INVALID_PARAMETER, "delay_days must be 1 to 24");
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    const std::string me = AddressOf(keys.k.program);
    std::vector<uint256> aprog, gprog;
    std::set<std::string> uniq;
    for (const auto& a : approvers) {
        if (a == me) throw JSONRPCError(RPC_INVALID_PARAMETER, "An approver must be someone or something else, not this wallet");
        if (!thcmsg::GetPool().KeyFor(ProgramOf(a))) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, a + " has not turned on messaging yet");
        if (!uniq.insert("a" + a).second) throw JSONRPCError(RPC_INVALID_PARAMETER, "duplicate approver");
        aprog.push_back(ProgramOf(a));
    }
    for (const auto& g : guardians) {
        if (g == me) throw JSONRPCError(RPC_INVALID_PARAMETER, "A guardian must be someone or something else, not this wallet");
        if (!thcmsg::GetPool().KeyFor(ProgramOf(g))) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, g + " has not turned on messaging yet");
        if (!uniq.insert("g" + g).second) throw JSONRPCError(RPC_INVALID_PARAMETER, "duplicate guardian");
        gprog.push_back(ProgramOf(g));
    }
    const int64_t delay = std::min<int64_t>(days * BLOCKS_PER_DAY, 65535);

    std::string owner_addr;
    CScript ws;
    {
        LOCK(pwallet->cs_wallet);
        VaultScriptPubKeyMan* vault = pwallet->GetVaultSPKM();
        owner_addr = me; // the owner key is this wallet's messaging key, so invites can be checked against the script
        ws = BuildGuardedScript(ProgramOf(owner_addr), aprog, gprog, required, delay);
        if (ws.size() > 3600) throw JSONRPCError(RPC_INVALID_PARAMETER, "vault script too large");
        WalletBatch batch(pwallet->GetDatabase());
        if (!vault->AddGuarded(batch, ws)) throw JSONRPCError(RPC_WALLET_ERROR, "Could not save the vault");
        pwallet->SetAddressBook(DecodeDestination(VaultAddressOf(ws)), name, AddressPurpose::RECEIVE);
    }
    const std::string address = VaultAddressOf(ws);
    UniValue info(UniValue::VOBJ);
    info.pushKV("address", address);
    info.pushKV("script", HexStr(ws));
    info.pushKV("name", name);
    info.pushKV("owner", me);
    info.pushKV("owner_key", owner_addr);
    info.pushKV("approvers", StrArray(approvers));
    info.pushKV("guardians", StrArray(guardians));
    info.pushKV("required", required);
    info.pushKV("delay_blocks", delay);
    info.pushKV("channel", HexStr(std::span<const unsigned char>(GetRandHash().begin(), 32)));
    info.pushKV("created", GetTime());
    // Recovery record: lets the 24 words alone bring this vault back (its script holds other people's keys, so it
    // cannot be derived). If this wallet cannot pay the small fee yet, publishvaultrecovery writes it later.
    std::string record_status;
    try {
        record_status = PublishGuardedRecord(*pwallet, ws, name, info["channel"].get_str());
    } catch (const UniValue& e) {
        record_status = "missing: " + e.find_value("message").get_str() + " (run publishvaultrecovery later)";
    }
    {
        LOCK(g_store_mutex);
        UniValue store = LoadStore(*pwallet, keys);
        UniValue list = store["vaults"];
        list.push_back(info);
        store.pushKV("vaults", list);
        store.pushKV("enabled", true);
        for (const auto& a : approvers) if (!InList(store["contacts"], a)) SetList(store, "contacts", a, true);
        for (const auto& g : guardians) if (!InList(store["contacts"], g)) SetList(store, "contacts", g, true);
        SaveStore(*pwallet, keys, store);
    }
    EnsureAnnounced(keys, /*force=*/false);
    UniValue invite = info;
    invite.pushKV("t", "invite");
    UniValue invited(UniValue::VARR);
    std::set<std::string> sent;
    for (const auto& who : approvers) if (sent.insert(who).second) { SendControl(keys, who, invite); invited.push_back(who); }
    for (const auto& who : guardians) if (sent.insert(who).second) { SendControl(keys, who, invite); invited.push_back(who); }
    UniValue r(UniValue::VOBJ);
    r.pushKV("address", address);
    r.pushKV("script", HexStr(ws));
    r.pushKV("invited", invited);
    r.pushKV("recovery_record", record_status);
    return r;
},
    };
}

RPCHelpMan listguardedvaults()
{
    return RPCHelpMan{"listguardedvaults",
        "Guarded vaults this wallet owns, with balances, and the ones it helps guard.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::ARR, "owned", "", {{RPCResult::Type::OBJ, "", "", {}, /*skip_type_check=*/true}}},
            {RPCResult::Type::ARR, "guarding", "", {{RPCResult::Type::OBJ, "", "", {}, /*skip_type_check=*/true}}},
        }},
        RPCExamples{HelpExampleCli("listguardedvaults", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    if (Sync(*pwallet, keys, store)) SaveStore(*pwallet, keys, store);
    UniValue owned(UniValue::VARR);
    for (UniValue v : store["vaults"].getValues()) {
        CAmount total = 0;
        UniValue utxos;
        {
            LOCK(pwallet->cs_wallet);
            utxos = GuardedUtxos(*pwallet, SpkOf(ScriptFromHex(v["script"].get_str())), UniValue(UniValue::VOBJ), total);
        }
        v.pushKV("balance", ValueFromAmount(total));
        v.pushKV("coins", (int)utxos.size());
        v.pushKV("delay_days", v["delay_blocks"].getInt<int64_t>() / (double)BLOCKS_PER_DAY);
        const auto rec = FindGuardedRecord(*pwallet, ScriptFromHex(v["script"].get_str()));
        v.pushKV("recovery_record", rec ? rec->first : "missing");
        v.pushKV("recovery_confirmations", rec ? rec->second : 0);
        owned.push_back(v);
    }
    UniValue r(UniValue::VOBJ);
    r.pushKV("owned", owned);
    r.pushKV("guarding", store["guarding"]);
    return r;
},
    };
}

RPCHelpMan publishvaultrecovery()
{
    return RPCHelpMan{"publishvaultrecovery",
        "Write the encrypted recovery record of each guarded vault this wallet owns that does not have one yet (or of\n"
        "the vault given). With it, the 24 words alone bring the vault back on a restore. Only this wallet's vault seed\n"
        "can read a record. Costs a small fee per vault.\n",
        {
            {"address", RPCArg::Type::STR, RPCArg::Default{""}, "Only this guarded vault (thc1y); default all that need one"},
        },
        RPCResult{RPCResult::Type::ARR, "", "", {{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "The guarded vault"},
            {RPCResult::Type::STR, "recovery_record", "txid of the new record, or the record it already has"},
            {RPCResult::Type::BOOL, "new", "A record was written now"},
        }}}},
        RPCExamples{HelpExampleCli("publishvaultrecovery", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string only = request.params[0].isNull() ? "" : request.params[0].get_str();
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    UniValue vaults;
    {
        LOCK(g_store_mutex);
        UniValue store = LoadStore(*pwallet, keys);
        if (Sync(*pwallet, keys, store)) SaveStore(*pwallet, keys, store);
        vaults = store["vaults"];
    }
    UniValue out(UniValue::VARR);
    for (const auto& v : vaults.getValues()) {
        if (!only.empty() && v["address"].get_str() != only) continue;
        const CScript ws = ScriptFromHex(v["script"].get_str());
        UniValue o(UniValue::VOBJ);
        o.pushKV("address", v["address"].get_str());
        if (const auto rec = FindGuardedRecord(*pwallet, ws)) {
            o.pushKV("recovery_record", rec->first);
            o.pushKV("new", false);
        } else {
            o.pushKV("recovery_record", PublishGuardedRecord(*pwallet, ws, v["name"].isStr() ? v["name"].get_str() : "", ChannelOf(v)));
            o.pushKV("new", true);
        }
        out.push_back(o);
    }
    if (!only.empty() && out.empty()) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Not a guarded vault of this wallet");
    return out;
},
    };
}

RPCHelpMan guardedsend()
{
    return RPCHelpMan{"guardedsend",
        "Ask your approvers to let coins leave a guarded vault. Your wallet signs now; the payment goes out as soon\n"
        "as one approver approves (it arrives in their THC wallet as an approval request). Change goes back into the vault.\n",
        {
            {"vault", RPCArg::Type::STR, RPCArg::Optional::NO, "The guarded vault address"},
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Where the coins go"},
            {"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "How much. 0 with the vault's own address merges up to 20 of its smallest coins into one"},
            {"note", RPCArg::Type::STR, RPCArg::Default{""}, "A note your approvers see"},
            {"data", RPCArg::Type::STR_HEX, RPCArg::Default{""}, "Up to 80 bytes to record on chain in an OP_RETURN output (the bridge records which Base redeem a release pays)"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "id", "Request id"},
            {RPCResult::Type::STR_AMOUNT, "fee", "Network fee"},
            {RPCResult::Type::ARR, "asked", "", {{RPCResult::Type::STR, "", ""}}},
        }},
        RPCExamples{HelpExampleCli("guardedsend", "\"thc1y...\" \"thc1z...\" 500 \"rent\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string vaddr = request.params[0].get_str();
    const CTxDestination to = DecodeDestination(request.params[1].get_str());
    if (!IsValidDestination(to)) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Invalid address");
    const CAmount amount = AmountFromValue(request.params[2]);
    const std::string note = request.params[3].isNull() ? "" : request.params[3].get_str();
    if (note.size() > 300) throw JSONRPCError(RPC_INVALID_PARAMETER, "Note too long");
    std::vector<unsigned char> data;
    if (!request.params[4].isNull() && !request.params[4].get_str().empty()) {
        if (!IsHex(request.params[4].get_str())) throw JSONRPCError(RPC_INVALID_PARAMETER, "data must be hex");
        data = ParseHex(request.params[4].get_str());
        if (data.size() > 80) throw JSONRPCError(RPC_INVALID_PARAMETER, "data is limited to 80 bytes");
    }
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));

    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    const UniValue vault = FindIn(store["vaults"], "address", vaddr);
    if (vault.isNull()) throw JSONRPCError(RPC_INVALID_PARAMETER, "This wallet does not own that guarded vault");
    const CScript ws = ScriptFromHex(vault["script"].get_str());
    const CScript spk = SpkOf(ws);
    const auto approvers = ArrayStrs(vault["approvers"]);

    CMutableTransaction mtx;
    mtx.version = 2;
    std::vector<CAmount> amounts;
    CAmount fee = 0;
    {
        LOCK(pwallet->cs_wallet);
        CAmount total = 0;
        UniValue utxos = GuardedUtxos(*pwallet, spk, store["requests"], total);
        std::vector<UniValue> coins = utxos.getValues();
        const bool consolidate = amount == 0;
        if (consolidate && GetScriptForDestination(to) != spk) throw JSONRPCError(RPC_INVALID_PARAMETER, "An amount of 0 merges the vault's smallest coins back into the vault; the address must be the vault itself");
        std::sort(coins.begin(), coins.end(), [consolidate](const UniValue& a, const UniValue& b) {
            return consolidate ? a["amount"].getInt<int64_t>() < b["amount"].getInt<int64_t>() : a["amount"].getInt<int64_t>() > b["amount"].getInt<int64_t>(); });
        const CFeeRate rate = GetMinimumFeeRate(*pwallet, CCoinControl(), nullptr);
        CAmount in = 0;
        if (consolidate) {
            if (coins.size() < 2) throw JSONRPCError(RPC_INVALID_PARAMETER, "Nothing to merge");
            for (const auto& c : coins) {
                if (mtx.vin.size() >= MAX_GUARDED_INPUTS) break;
                mtx.vin.emplace_back(COutPoint{Txid::FromUint256(uint256::FromHex(c["txid"].get_str()).value()), (uint32_t)c["vout"].getInt<int>()}, CScript(), MAX_BIP125_RBF_SEQUENCE);
                amounts.push_back(c["amount"].getInt<int64_t>());
                in += amounts.back();
            }
            fee = rate.GetFee(GuardedVsize(mtx.vin.size(), data.empty() ? 1 : 2, ws.size(), 2, approvers.size() - 1) + (data.empty() ? 0 : (int64_t)data.size() + 3));
            if (in <= fee + 10000) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, "These coins are worth less than the fee to merge them");
            mtx.vout.emplace_back(in - fee, spk);
            if (!data.empty()) mtx.vout.emplace_back(0, CScript() << OP_RETURN << data);
        }
        for (const auto& c : consolidate ? std::vector<UniValue>{} : coins) {
            if (mtx.vin.size() >= MAX_GUARDED_INPUTS) break;
            mtx.vin.emplace_back(COutPoint{Txid::FromUint256(uint256::FromHex(c["txid"].get_str()).value()), (uint32_t)c["vout"].getInt<int>()}, CScript(), MAX_BIP125_RBF_SEQUENCE);
            amounts.push_back(c["amount"].getInt<int64_t>());
            in += amounts.back();
            fee = rate.GetFee(GuardedVsize(mtx.vin.size(), data.empty() ? 2 : 3, ws.size(), 2, approvers.size() - 1) + (data.empty() ? 0 : (int64_t)data.size() + 3));
            if (in >= amount + fee) break;
        }
        if (!consolidate) {
        if (in < amount + fee) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, strprintf("The vault holds %s THC confirmed and free to move; this needs %s", FormatMoney(in), FormatMoney(amount + fee)));
        mtx.vout.emplace_back(amount, GetScriptForDestination(to));
        if (!data.empty()) mtx.vout.emplace_back(0, CScript() << OP_RETURN << data);
        const CAmount change = in - amount - fee;
        if (change > 10000) mtx.vout.emplace_back(change, spk);
        else fee += change;
        }
        // Sign the owner part of every input now.
        const VaultScriptPubKeyMan* v = pwallet->GetVaultSPKM();
        UniValue sigs(UniValue::VOBJ);
        for (unsigned i = 0; i < mtx.vin.size(); ++i) {
            const uint256 h = GuardedSighash(mtx, i, ws, amounts[i]);
            std::vector<unsigned char> pub, sig;
            std::string error;
            if (!v->SignWithProgram(ProgramOf(vault["owner_key"].get_str()), mldsa44::CONTEXT, std::span<const unsigned char>(h.begin(), 32), pub, sig, error)) throw JSONRPCError(RPC_WALLET_ERROR, error);
            UniValue pair(UniValue::VOBJ);
            pair.pushKV("s", EncodeBase64(sig));
            pair.pushKV("p", EncodeBase64(pub));
            UniValue per(UniValue::VOBJ);
            per.pushKV("owner", pair);
            sigs.pushKV(std::to_string(i), per);
        }
        const std::string id = HexStr(std::span<const unsigned char>(GetRandHash().begin(), 8));
        UniValue amts(UniValue::VARR);
        for (CAmount a : amounts) amts.push_back(a);
        UniValue req(UniValue::VOBJ);
        req.pushKV("id", id);
        req.pushKV("dir", "out");
        req.pushKV("kind", "send");
        req.pushKV("vault", vaddr);
        req.pushKV("vault_name", vault["name"]);
        req.pushKV("tx", EncodeHexTx(CTransaction(mtx)));
        req.pushKV("amounts", amts);
        req.pushKV("note", note);
        req.pushKV("outputs", SummarizeOutputs(mtx, spk));
        req.pushKV("sigs", sigs);
        req.pushKV("status", "waiting");
        req.pushKV("created", GetTime());
        UniValue msg(UniValue::VOBJ);
        msg.pushKV("t", "req");
        msg.pushKV("id", id);
        msg.pushKV("kind", "send");
        msg.pushKV("vault", vaddr);
        msg.pushKV("tx", req["tx"]);
        msg.pushKV("amounts", amts);
        msg.pushKV("note", note);
        UniValue asked(UniValue::VARR);
        for (const auto& a : approvers) {
            try { SendControl(keys, a, msg, ChannelOf(vault)); asked.push_back(a); } catch (const UniValue&) {}
        }
        // Only a request someone actually received may hold coins; otherwise nothing is saved and the coins stay free.
        if (asked.empty()) throw JSONRPCError(RPC_MISC_ERROR, "None of the approvers could be reached. Nothing was saved; try again later.");
        UniValue reqs = store["requests"];
        reqs.pushKV("out:" + id, req);
        store.pushKV("requests", reqs);
        SaveStore(*pwallet, keys, store);
        UniValue r(UniValue::VOBJ);
        r.pushKV("id", id);
        r.pushKV("fee", ValueFromAmount(fee));
        r.pushKV("asked", asked);
        return r;
    }
},
    };
}

RPCHelpMan startrecovery()
{
    return RPCHelpMan{"startrecovery",
        "Guardians: move every coin out of a guarded vault whose owner lost access. Works once the coins have\n"
        "rested for the vault's waiting period. Your signature goes in now and the other guardians get a request.\n"
        "Pass the vault's coins from scantxoutset (the wallet of a guardian does not track them).\n",
        {
            {"vault", RPCArg::Type::STR, RPCArg::Optional::NO, "The guarded vault address"},
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "The owner's new address"},
            {"utxos", RPCArg::Type::ARR, RPCArg::Optional::NO, "Coins in the vault",
                {{"", RPCArg::Type::OBJ, RPCArg::Optional::OMITTED, "", {
                    {"txid", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, ""},
                    {"vout", RPCArg::Type::NUM, RPCArg::Optional::NO, ""},
                    {"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, ""}}}}},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "id", "Request id"},
            {RPCResult::Type::STR, "status", "waiting, sent or failed"},
            {RPCResult::Type::STR, "txid", /*optional=*/true, ""},
        }, /*skip_type_check=*/true},
        RPCExamples{HelpExampleCli("startrecovery", "\"thc1y...\" \"thc1z...\" '[{\"txid\":\"..\",\"vout\":0,\"amount\":100}]'")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string vaddr = request.params[0].get_str();
    const CTxDestination to = DecodeDestination(request.params[1].get_str());
    if (!IsValidDestination(to)) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Invalid address");
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    const std::string me = AddressOf(keys.k.program);
    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    if (Sync(*pwallet, keys, store)) SaveStore(*pwallet, keys, store);
    const UniValue g = FindIn(store["guarding"], "address", vaddr);
    if (g.isNull()) throw JSONRPCError(RPC_INVALID_PARAMETER, "This wallet is not a guardian of that vault");
    const auto guardians = ArrayStrs(g["guardians"]);
    if (std::find(guardians.begin(), guardians.end(), me) == guardians.end()) throw JSONRPCError(RPC_INVALID_PARAMETER, "This wallet approves sends for that vault but is not one of its guardians");
    const CScript ws = ScriptFromHex(g["script"].get_str());
    CMutableTransaction mtx;
    mtx.version = 2;
    std::vector<CAmount> amounts;
    CAmount in = 0;
    for (const auto& u : request.params[2].get_array().getValues()) {
        if (mtx.vin.size() >= MAX_GUARDED_INPUTS) break;
        mtx.vin.emplace_back(COutPoint{Txid::FromUint256(ParseHashO(u, "txid")), (uint32_t)u.find_value("vout").getInt<int>()}, CScript(), (uint32_t)g["delay_blocks"].getInt<int64_t>());
        amounts.push_back(AmountFromValue(u.find_value("amount")));
        in += amounts.back();
    }
    if (mtx.vin.empty()) throw JSONRPCError(RPC_INVALID_PARAMETER, "No coins given");
    const CFeeRate rate = GetMinimumFeeRate(*pwallet, CCoinControl(), nullptr);
    const CAmount fee = rate.GetFee(GuardedVsize(mtx.vin.size(), 1, ws.size(), g["required"].getInt<int>(), guardians.size() - g["required"].getInt<int>()));
    if (in <= fee) throw JSONRPCError(RPC_INVALID_PARAMETER, "Not enough in the vault to pay the fee");
    mtx.vout.emplace_back(in - fee, GetScriptForDestination(to));
    UniValue sigs(UniValue::VOBJ);
    for (unsigned i = 0; i < mtx.vin.size(); ++i) {
        const uint256 h = GuardedSighash(mtx, i, ws, amounts[i]);
        std::vector<unsigned char> sig;
        if (!mldsa44::Sign(keys.k.sig_sec, std::span<const unsigned char>(h.begin(), 32), sig)) throw JSONRPCError(RPC_WALLET_ERROR, "Signing failed");
        UniValue pair(UniValue::VOBJ);
        pair.pushKV("s", EncodeBase64(sig));
        pair.pushKV("p", EncodeBase64(keys.k.sig_pub));
        UniValue per(UniValue::VOBJ);
        per.pushKV(me, pair);
        sigs.pushKV(std::to_string(i), per);
    }
    const std::string id = HexStr(std::span<const unsigned char>(GetRandHash().begin(), 8));
    UniValue amts(UniValue::VARR);
    for (CAmount a : amounts) amts.push_back(a);
    UniValue req(UniValue::VOBJ);
    req.pushKV("id", id);
    req.pushKV("dir", "out");
    req.pushKV("kind", "recovery");
    req.pushKV("vault", vaddr);
    req.pushKV("vault_name", g["name"]);
    req.pushKV("tx", EncodeHexTx(CTransaction(mtx)));
    req.pushKV("amounts", amts);
    req.pushKV("note", "");
    req.pushKV("outputs", SummarizeOutputs(mtx, SpkOf(ws)));
    req.pushKV("sigs", sigs);
    req.pushKV("status", "waiting");
    req.pushKV("created", GetTime());
    TryFinalize(*pwallet, req, g);
    UniValue reqs = store["requests"];
    reqs.pushKV("out:" + id, req);
    store.pushKV("requests", reqs);
    SaveStore(*pwallet, keys, store);
    if (req["status"].get_str() == "waiting") {
        UniValue msg(UniValue::VOBJ);
        msg.pushKV("t", "req");
        msg.pushKV("id", id);
        msg.pushKV("kind", "recovery");
        msg.pushKV("vault", vaddr);
        msg.pushKV("tx", req["tx"]);
        msg.pushKV("amounts", amts);
        for (const auto& other : guardians) if (other != me) { try { SendControl(keys, other, msg, ChannelOf(g)); } catch (const UniValue&) {} }
    }
    // Tell the owner, in plain words, so a recovery can never happen silently.
    try {
        SendText(keys, g["owner"].get_str(), "Guardian notice: a recovery of your guarded vault \"" + g["name"].get_str() + "\" (" + vaddr +
                 ") was started by " + me + ". If you still have your wallet and did not ask for this, move your coins out of the vault now.", 7, ChannelOf(g));
    } catch (const UniValue&) {}
    UniValue r(UniValue::VOBJ);
    r.pushKV("id", id);
    r.pushKV("status", req["status"]);
    if (req["txid"].isStr()) r.pushKV("txid", req["txid"]);
    if (req["error"].isStr()) r.pushKV("error", req["error"]);
    return r;
},
    };
}

RPCHelpMan cancelguardedrequest()
{
    return RPCHelpMan{"cancelguardedrequest",
        "Cancel one of your own guarded vault requests that is still waiting, so its coins are free again.\n"
        "An approval that arrives later is ignored.\n",
        {{"id", RPCArg::Type::STR, RPCArg::Optional::NO, "Request id from listapprovals"}},
        RPCResult{RPCResult::Type::STR, "status", "cancelled"},
        RPCExamples{HelpExampleCli("cancelguardedrequest", "\"3fa2c1d09e7b6a55\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    UniValue reqs = store["requests"];
    UniValue req = reqs["out:" + request.params[0].get_str()];
    if (!req.isObject()) throw JSONRPCError(RPC_INVALID_PARAMETER, "No such request of yours");
    if (req["status"].get_str() != "waiting") throw JSONRPCError(RPC_INVALID_PARAMETER, "Only a waiting request can be cancelled");
    req.pushKV("status", "cancelled");
    reqs.pushKV("out:" + request.params[0].get_str(), req);
    store.pushKV("requests", reqs);
    SaveStore(*pwallet, keys, store);
    return "cancelled";
},
    };
}

RPCHelpMan listapprovals()
{
    return RPCHelpMan{"listapprovals",
        "Guarded vault requests: ones waiting for you to approve (dir in) and your own (dir out), newest first.\n",
        {},
        RPCResult{RPCResult::Type::ARR, "", "", {{RPCResult::Type::OBJ, "", "", {}, /*skip_type_check=*/true}}},
        RPCExamples{HelpExampleCli("listapprovals", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    try { EnsureAnnounced(keys, /*force=*/false); } catch (const UniValue&) {} // keeps the messaging key from running out
    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    if (Sync(*pwallet, keys, store)) SaveStore(*pwallet, keys, store);
    std::vector<UniValue> all;
    const UniValue& reqs = store["requests"];
    for (const auto& k : reqs.getKeys()) {
        UniValue r = reqs[k];
        UniValue shown(UniValue::VOBJ);
        for (const char* f : {"id", "dir", "kind", "vault", "vault_name", "from", "note", "outputs", "fee", "status", "txid", "error", "created", "declined"}) if (!r[f].isNull()) shown.pushKV(f, r[f]);
        if (r["dir"].get_str() == "out" && r["status"].get_str() == "waiting" && r["created"].getInt<int64_t>() + GUARDED_REQUEST_TTL < GetTime()) shown.pushKV("status", "expired");
        if (r["dir"].get_str() == "out") {
            int signers = 0;
            const UniValue& per = r["sigs"]["0"];
            if (per.isObject()) for (const auto& who : per.getKeys()) if (who != "owner") ++signers;
            shown.pushKV("approvals", signers);
        }
        all.push_back(shown);
    }
    std::sort(all.begin(), all.end(), [](const UniValue& a, const UniValue& b) { return a["created"].getInt<int64_t>() > b["created"].getInt<int64_t>(); });
    UniValue out(UniValue::VARR);
    for (auto& r : all) out.push_back(r);
    return out;
},
    };
}

RPCHelpMan answerapproval()
{
    return RPCHelpMan{"answerapproval",
        "Approve or decline a guarded vault request sent to you. Approving signs it with your vault key and sends\n"
        "the signature back by message. Read the outputs first: approving lets those coins go there.\n",
        {
            {"id", RPCArg::Type::STR, RPCArg::Optional::NO, "Request id from listapprovals"},
            {"approve", RPCArg::Type::BOOL, RPCArg::Optional::NO, "true to approve, false to decline"},
        },
        RPCResult{RPCResult::Type::STR, "status", "approved or declined"},
        RPCExamples{HelpExampleCli("answerapproval", "\"3fa2c1d09e7b6a55\" true")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    auto pwallet = UnlockedWallet(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string id = request.params[0].get_str();
    const bool approve = request.params[1].get_bool();
    Keys keys = WITH_LOCK(pwallet->cs_wallet, return GetKeys(*pwallet));
    LOCK(g_store_mutex);
    UniValue store = LoadStore(*pwallet, keys);
    UniValue reqs = store["requests"];
    UniValue req = reqs["in:" + id];
    if (!req.isObject()) throw JSONRPCError(RPC_INVALID_PARAMETER, "No such request");
    // An approval that was recorded but may not have reached the owner can be sent again, for that same transaction only.
    const bool resend = approve && (req["status"].get_str() == "approving" || req["status"].get_str() == "approved");
    if (req["status"].get_str() != "pending" && !resend) throw JSONRPCError(RPC_INVALID_PARAMETER, "Already answered");
    const UniValue g = FindIn(store["guarding"], "address", req["vault"].get_str());
    if (g.isNull()) throw JSONRPCError(RPC_INVALID_PARAMETER, "Vault unknown");
    if (!approve) {
        UniValue msg(UniValue::VOBJ);
        msg.pushKV("t", "no");
        msg.pushKV("id", id);
        SendControl(keys, req["from"].get_str(), msg, ChannelOf(g));
        req.pushKV("status", "declined");
    } else {
        CMutableTransaction mtx;
        if (!DecodeHexTx(mtx, req["tx"].get_str())) throw JSONRPCError(RPC_DESERIALIZATION_ERROR, "bad request");
        const CScript ws = ScriptFromHex(g["script"].get_str());
        const auto amounts = AmountsOf(req["amounts"]);
        if (!SaneOutputs(mtx) || !InputsAreVaultCoins(*pwallet, mtx, amounts, SpkOf(ws))) throw JSONRPCError(RPC_INVALID_PARAMETER, "The coins in this request are no longer what it claims; it was not signed");
        // Every signature is made and sent first; the request is marked approved only once all of them went out.
        std::vector<UniValue> outbox;
        for (unsigned i = 0; i < mtx.vin.size() && i < amounts.size(); ++i) {
            const uint256 h = GuardedSighash(mtx, i, ws, amounts[i]);
            std::vector<unsigned char> sig;
            if (!mldsa44::Sign(keys.k.sig_sec, std::span<const unsigned char>(h.begin(), 32), sig)) throw JSONRPCError(RPC_WALLET_ERROR, "Signing failed");
            UniValue msg(UniValue::VOBJ);
            msg.pushKV("t", "sig");
            msg.pushKV("id", id);
            msg.pushKV("i", (int)i);
            msg.pushKV("s", EncodeBase64(sig));
            outbox.push_back(msg);
        }
        // Record the decision before any signature leaves, so a crash or error part way can never hide it.
        req.pushKV("status", "approving");
        { UniValue r2 = store["requests"]; r2.pushKV("in:" + id, req); store.pushKV("requests", r2); SaveStore(*pwallet, keys, store); }
        for (const auto& msg : outbox) SendControl(keys, req["from"].get_str(), msg, ChannelOf(g));
        req.pushKV("status", "approved");
    }
    reqs.pushKV("in:" + id, req);
    store.pushKV("requests", reqs);
    SaveStore(*pwallet, keys, store);
    return req["status"].get_str();
},
    };
}

} // namespace wallet
