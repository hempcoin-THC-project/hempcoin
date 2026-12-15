// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

// THC scam shield: checks a payment before it goes out. Catches address poisoning (a lookalike of an
// address you have used), first time recipients, sends that empty most of the wallet, and a daily
// limit the owner sets. Advice only: nothing here can stop a send the owner confirms.

#include <core_io.h>
#include <key_io.h>
#include <rpc/util.h>
#include <util/fs.h>
#include <util/moneystr.h>
#include <util/strencodings.h>
#include <util/time.h>
#include <wallet/receive.h>
#include <wallet/rpc/util.h>
#include <wallet/wallet.h>

#include <univalue.h>

#include <fstream>

namespace wallet {

namespace {

fs::path ShieldPath(const CWallet& wallet)
{
    return fs::PathFromString(wallet.GetDatabase().Filename()).parent_path() / "thcshield.json";
}

CAmount LoadLimit(const CWallet& wallet)
{
    std::ifstream f(ShieldPath(wallet));
    if (!f) return 0;
    std::string s((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    UniValue v;
    if (!v.read(s) || !v["daily_limit"].isNum()) return 0;
    return v["daily_limit"].getInt<int64_t>();
}

//! The part of an address that is random: after the bech32 separator, or after the base58 version character.
std::string Body(const std::string& a)
{
    const auto sep = a.rfind('1');
    if (sep != std::string::npos && sep + 7 < a.size() && ToLower(a) == a) return a.substr(sep + 1);
    return a.size() > 1 ? a.substr(1) : a;
}

//! Lookalike: same first and last characters (what people actually check), but a different address.
bool LooksLike(const std::string& a, const std::string& b)
{
    if (a == b) return false;
    const std::string x = Body(ToLower(a)), y = Body(ToLower(b));
    if (x.size() < 12 || y.size() < 12) return false;
    const bool head = x.compare(0, 4, y, 0, 4) == 0;
    const bool tail = x.compare(x.size() - 4, 4, y, y.size() - 4, 4) == 0;
    return head && tail;
}

struct History {
    std::map<std::string, int64_t> sent_to;     //!< address -> last time paid
    std::set<std::string> book;                 //!< address book (send and receive)
    CAmount sent_24h{0};
};

History Gather(const CWallet& wallet) EXCLUSIVE_LOCKS_REQUIRED(wallet.cs_wallet)
{
    History h;
    const int64_t day_ago = GetTime() - 86400;
    for (const auto& [hash, wtx] : wallet.mapWallet) {
        if (!CachedTxIsFromMe(wallet, wtx)) continue;
        const int64_t t = wtx.GetTxTime();
        for (const auto& out : wtx.tx->vout) {
            if (wallet.IsMine(out)) continue;
            CTxDestination d;
            if (!ExtractDestination(out.scriptPubKey, d)) continue;
            const std::string a = EncodeDestination(d);
            auto& last = h.sent_to[a];
            last = std::max(last, t);
            if (t >= day_ago) h.sent_24h += out.nValue;
        }
    }
    for (const auto& [dest, data] : wallet.m_address_book) h.book.insert(EncodeDestination(dest));
    return h;
}

void Warn(UniValue& arr, const std::string& code, const std::string& level, const std::string& msg)
{
    UniValue w(UniValue::VOBJ);
    w.pushKV("code", code);
    w.pushKV("level", level);
    w.pushKV("message", msg);
    arr.push_back(w);
}

} // namespace

RPCHelpMan checksend()
{
    return RPCHelpMan{"checksend",
        "Scam shield: check a payment before sending it. Returns warnings, worst first.\n"
        "lookalike (high): the address shares its first and last characters with a different address you have used.\n"
        "This is how address poisoning works. first_time: you have never paid this address. large: more than half your\n"
        "balance. daily_limit: over the limit set with setsendlimit. own: the address is in this wallet.\n",
        {
            {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Where the coins would go"},
            {"amount", RPCArg::Type::AMOUNT, RPCArg::Default{0}, "How much"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "risk", "none, low or high"},
            {RPCResult::Type::ARR, "warnings", "", {{RPCResult::Type::OBJ, "", "", {
                {RPCResult::Type::STR, "code", ""},
                {RPCResult::Type::STR, "level", "high or low"},
                {RPCResult::Type::STR, "message", "Plain words for the person sending"},
            }}}},
            {RPCResult::Type::STR, "lookalike_of", /*optional=*/true, "The address it imitates"},
        }},
        RPCExamples{HelpExampleCli("checksend", "\"thc1z...\" 250")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string address = request.params[0].get_str();
    const CTxDestination dest = DecodeDestination(address);
    if (!IsValidDestination(dest)) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Invalid address");
    const std::string canon = EncodeDestination(dest);
    const CAmount amount = request.params[1].isNull() ? 0 : AmountFromValue(request.params[1], /*decimals=*/8);

    LOCK(pwallet->cs_wallet);
    const History h = Gather(*pwallet);
    const CAmount balance = GetBalance(*pwallet).m_mine_trusted;
    UniValue warnings(UniValue::VARR);
    UniValue out(UniValue::VOBJ);
    bool high = false;

    const bool mine = pwallet->IsMine(dest);
    std::string imitated;
    if (!mine) {
        for (const auto& [a, t] : h.sent_to) if (LooksLike(canon, a)) { imitated = a; break; }
        if (imitated.empty()) for (const auto& a : h.book) if (LooksLike(canon, a)) { imitated = a; break; }
    }
    if (!imitated.empty()) {
        Warn(warnings, "lookalike", "high",
             "This address starts and ends like " + imitated + " but it is a different address. Scammers send tiny amounts "
             "from lookalike addresses so you copy the wrong one from your history. Check every character.");
        out.pushKV("lookalike_of", imitated);
        high = true;
    }
    const CAmount limit = LoadLimit(*pwallet);
    if (limit > 0 && !mine && h.sent_24h + amount > limit) {
        Warn(warnings, "daily_limit", "high",
             "This takes you over your daily limit of " + FormatMoney(limit) + " THC (sent in the last 24 hours: " + FormatMoney(h.sent_24h) + ").");
        high = true;
    }
    if (!mine && amount > 0 && balance > 0 && amount * 2 > balance) {
        Warn(warnings, "large", high ? "high" : "low", "This sends more than half of your balance.");
    }
    if (!mine && !h.sent_to.count(canon) && !h.book.count(canon)) {
        Warn(warnings, "first_time", "low", "You have never paid this address before. If someone sent it by message or email, confirm it with them another way.");
    }
    if (mine) Warn(warnings, "own", "low", "This address belongs to this wallet.");

    out.pushKV("risk", high ? "high" : warnings.empty() ? "none" : "low");
    out.pushKV("warnings", warnings);
    return out;
},
    };
}

RPCHelpMan setsendlimit()
{
    return RPCHelpMan{"setsendlimit",
        "Scam shield daily limit. Sends that take the last 24 hours over it get a strong warning and a longer wait\n"
        "before the Send button works. 0 turns it off. This is a speed bump, not a lock: for coins a thief must not\n"
        "move, use a guarded vault. On an encrypted wallet, raising the limit or turning it off needs the wallet unlocked.\n",
        {{"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "THC per 24 hours, or 0"}},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_AMOUNT, "daily_limit", "The limit now (0 = off)"},
            {RPCResult::Type::STR_AMOUNT, "sent_last_24h", "Paid out in the last 24 hours"},
        }},
        RPCExamples{HelpExampleCli("setsendlimit", "1000")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    const CAmount limit = AmountFromValue(request.params[0], /*decimals=*/8);
    if (limit < 0) throw JSONRPCError(RPC_INVALID_PARAMETER, "Limit can not be negative");
    {
        // Raising the limit or turning it off makes payments easier, so on an encrypted wallet it needs the wallet
        // unlocked (the wallet screen always asks for the password for this). Lowering it never needs a password.
        LOCK(pwallet->cs_wallet);
        const CAmount current = LoadLimit(*pwallet);
        if (current > 0 && (limit == 0 || limit > current) && pwallet->IsCrypted()) {
            if (pwallet->IsLocked()) {
                throw JSONRPCError(RPC_WALLET_UNLOCK_NEEDED, "Raising or removing the daily limit needs the wallet password: unlock the wallet first");
            }
        }
    }
    UniValue v(UniValue::VOBJ);
    v.pushKV("daily_limit", limit);
    {
        std::ofstream f(ShieldPath(*pwallet), std::ios::trunc);
        if (!f) throw JSONRPCError(RPC_WALLET_ERROR, "Cannot save the limit");
        f << v.write();
    }
    LOCK(pwallet->cs_wallet);
    UniValue r(UniValue::VOBJ);
    r.pushKV("daily_limit", ValueFromAmount(limit));
    r.pushKV("sent_last_24h", ValueFromAmount(Gather(*pwallet).sent_24h));
    return r;
},
    };
}

RPCHelpMan getsendlimit()
{
    return RPCHelpMan{"getsendlimit",
        "Scam shield daily limit and what was paid out in the last 24 hours.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_AMOUNT, "daily_limit", "0 = off"},
            {RPCResult::Type::STR_AMOUNT, "sent_last_24h", ""},
        }},
        RPCExamples{HelpExampleCli("getsendlimit", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    UniValue r(UniValue::VOBJ);
    r.pushKV("daily_limit", ValueFromAmount(LoadLimit(*pwallet)));
    r.pushKV("sent_last_24h", ValueFromAmount(Gather(*pwallet).sent_24h));
    return r;
},
    };
}

} // namespace wallet
