// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

// THC on Base. sendtobase locks THC in the official bridge vault and tags the deposit with the Base
// address that receives the same amount of THC on Base. The bridge address and the Base token address
// are built into the wallet, so a holder can never be sent to a fake bridge from here.

#include <common/args.h>
#include <util/moneystr.h>
#include <core_io.h>
#include <key_io.h>
#include <libdevcore/SHA3.h>
#include <rpc/util.h>
#include <util/strencodings.h>
#include <wallet/coincontrol.h>
#include <wallet/rpc/util.h>
#include <wallet/spend.h>
#include <wallet/wallet.h>

#include <univalue.h>

namespace wallet {

namespace {

// Official addresses. Filled in at the Base launch and published on hempcoin.org/official.html.
// Test networks set them with -basebridge and -basetoken.
const char* const MAIN_BRIDGE = "";
const char* const MAIN_TOKEN = "";
constexpr CAmount MIN_TO_BASE = COIN;   // 1 THC
constexpr int CONFIRMATIONS = 120;

std::string Bridge()
{
    const std::string a = gArgs.GetArg("-basebridge", MAIN_BRIDGE);
    return a;
}

std::string Token()
{
    return gArgs.GetArg("-basetoken", MAIN_TOKEN);
}

//! EIP-55: an address in mixed case carries a checksum. Lower or upper case only has none.
bool ParseBaseAddress(const std::string& s, std::vector<unsigned char>& out, std::string& error)
{
    if (s.size() != 42 || s[0] != '0' || (s[1] != 'x' && s[1] != 'X')) { error = "A Base address starts with 0x and has 40 more characters"; return false; }
    const std::string hex = s.substr(2);
    if (!IsHex(hex)) { error = "That is not a Base address"; return false; }
    out = ParseHex(hex);
    if (std::all_of(out.begin(), out.end(), [](unsigned char c) { return c == 0; })) { error = "That is the zero address, coins sent there are lost"; return false; }
    const std::string lower = ToLower(hex);
    const bool has_lower = hex != ToUpper(hex), has_upper = hex != lower;
    if (has_lower && has_upper) {
        const dev::h256 h = dev::sha3(dev::bytesConstRef(reinterpret_cast<const unsigned char*>(lower.data()), lower.size()));
        for (size_t i = 0; i < 40; ++i) {
            if (!std::isalpha((unsigned char)hex[i])) continue;
            const int nibble = (h[i / 2] >> (i % 2 ? 0 : 4)) & 0xf;
            if ((nibble >= 8) != (bool)std::isupper((unsigned char)hex[i])) { error = "The Base address has a typo (its checksum does not match). Copy it again."; return false; }
        }
    }
    return true;
}

} // namespace

RPCHelpMan getbasebridgeinfo()
{
    return RPCHelpMan{"getbasebridgeinfo",
        "The official THC on Base addresses built into this wallet. Any other THC token on Base is fake.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::BOOL, "enabled", "The bridge is set up on this network"},
            {RPCResult::Type::STR, "bridge_address", "Where sendtobase locks THC"},
            {RPCResult::Type::STR, "base_token", "The only real THC contract on Base"},
            {RPCResult::Type::NUM, "base_chain_id", "Base mainnet is 8453"},
            {RPCResult::Type::NUM, "confirmations", "Blocks before the Base side is minted"},
            {RPCResult::Type::STR_AMOUNT, "minimum", "Smallest amount"},
        }},
        RPCExamples{HelpExampleCli("getbasebridgeinfo", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    UniValue r(UniValue::VOBJ);
    r.pushKV("enabled", !Bridge().empty() && !Token().empty());
    r.pushKV("bridge_address", Bridge());
    r.pushKV("base_token", Token());
    r.pushKV("base_chain_id", 8453);
    r.pushKV("confirmations", CONFIRMATIONS);
    r.pushKV("minimum", ValueFromAmount(MIN_TO_BASE));
    return r;
},
    };
}

RPCHelpMan sendtobase()
{
    return RPCHelpMan{"sendtobase",
        "Move THC to Base. Locks the amount in the official bridge vault and the same amount of THC arrives at your\n"
        "Base address (Coinbase Wallet, MetaMask, Phantom...) after 120 confirmations, about an hour.\n"
        "To come back, use Redeem on hempcoin.org/bridge.html with a THC address.\n",
        {
            {"base_address", RPCArg::Type::STR, RPCArg::Optional::NO, "Your Base address (0x...)"},
            {"amount", RPCArg::Type::AMOUNT, RPCArg::Optional::NO, "THC to move (at least 1)"},
        },
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR_HEX, "txid", "The deposit on the HempCoin chain"},
            {RPCResult::Type::STR, "base_address", "Where it arrives"},
            {RPCResult::Type::STR, "base_token", "The official THC contract on Base"},
        }},
        RPCExamples{HelpExampleCli("sendtobase", "\"0x52908400098527886E0F7030069857D2E4169EE7\" 250")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    const std::string bridge = Bridge();
    if (bridge.empty() || Token().empty()) throw JSONRPCError(RPC_MISC_ERROR, "THC on Base is not live yet. Watch hempcoin.org for the launch.");
    const CTxDestination bridge_dest = DecodeDestination(bridge);
    if (!IsValidDestination(bridge_dest)) throw JSONRPCError(RPC_MISC_ERROR, "Bridge address is not valid on this network");

    std::vector<unsigned char> base;
    std::string error;
    const std::string base_str = request.params[0].get_str();
    if (!ParseBaseAddress(base_str, base, error)) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, error);
    if (ToLower(base_str) == ToLower(Token())) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "That is the THC token contract itself. Use your own Base wallet address.");
    const CAmount amount = AmountFromValue(request.params[1]);
    if (amount < MIN_TO_BASE) throw JSONRPCError(RPC_INVALID_PARAMETER, "Send at least 1 THC");
    // Bigger than one day of minting can never be minted in one piece, so it is refused here instead of stranded.
    const CAmount max_to_base = gArgs.GetIntArg("-basemaxdeposit", 100000) * COIN;
    if (amount > max_to_base) throw JSONRPCError(RPC_INVALID_PARAMETER, strprintf("At most %s THC at a time. Send larger amounts in several parts on different days.", FormatMoney(max_to_base)));

    std::vector<unsigned char> note{'T', 'H', 'C', 'B'};
    note.insert(note.end(), base.begin(), base.end());
    CScript tag = CScript() << OP_RETURN << note;

    std::vector<CRecipient> recipients{{bridge_dest, amount, false}, {CNoDestination(tag), 0, false}};
    CCoinControl cc;
    LOCK(pwallet->cs_wallet);
    EnsureWalletIsUnlocked(*pwallet);
    auto res = CreateTransaction(*pwallet, recipients, /*change_pos=*/std::nullopt, cc, /*sign=*/true);
    if (!res) throw JSONRPCError(RPC_WALLET_INSUFFICIENT_FUNDS, util::ErrorString(res).original);
    pwallet->CommitTransaction(res->tx, {{"comment", "Sent to Base " + base_str}}, /*orderForm=*/{});
    UniValue r(UniValue::VOBJ);
    r.pushKV("txid", res->tx->GetHash().GetHex());
    r.pushKV("base_address", base_str);
    r.pushKV("base_token", Token());
    return r;
},
    };
}

} // namespace wallet
