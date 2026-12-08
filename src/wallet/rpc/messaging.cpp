// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

// THC wallet messaging: post quantum encrypted messages between vault addresses, relayed free by nodes.
// See thcmsg.h for the envelope format and the anti spam rules.

#include <crypto/chacha20poly1305.h>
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
    for (const char* k : {"messages", "contacts", "blocked"}) {
        if (!store.exists(k)) store.pushKV(k, UniValue(UniValue::VARR));
    }
    if (!store.exists("seen")) store.pushKV("seen", UniValue(UniValue::VOBJ));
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

//! Pull new envelopes for this wallet out of the pool into the store.
int Sync(const Keys& keys, UniValue& store)
{
    const int64_t now = GetTime();
    UniValue seen = store["seen"];
    UniValue fresh(UniValue::VOBJ);
    for (const auto& k : seen.getKeys()) if (seen[k].getInt<int64_t>() > now) fresh.pushKV(k, seen[k]);
    UniValue messages = store["messages"];
    int64_t next_id = store["next_id"].getInt<int64_t>();
    int added = 0;
    for (const auto& [hash, env] : thcmsg::GetPool().ForTag(keys.tag)) {
        const std::string hh = hash.GetHex();
        if (fresh.exists(hh)) continue;
        fresh.pushKV(hh, env.expiry);
        thcmsg::Letter letter;
        std::string error;
        if (!thcmsg::Open(keys.k.kem_sec, keys.tag, env, letter, error)) continue;
        const std::string from = AddressOf(letter.SenderProgram());
        if (InList(store["blocked"], from)) continue;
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
    return added;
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
                if (Sync(keys, store)) SaveStore(*pwallet, keys, store);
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
    bool dirty = Sync(keys, store) > 0;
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

} // namespace wallet
