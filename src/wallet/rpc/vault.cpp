// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

// Wallet commands for THC post quantum vaults (thc1z) owned by the wallet itself.

#include <key_io.h>
#include <rpc/util.h>
#include <support/cleanse.h>
#include <util/strencodings.h>
#include <wallet/rpc/util.h>
#include <wallet/vaultspkm.h>
#include <wallet/wallet.h>
#include <wallet/walletdb.h>

#include <univalue.h>

namespace wallet {

static VaultScriptPubKeyMan& EnsureVault(CWallet& wallet)
{
    AssertLockHeld(wallet.cs_wallet);
    if (VaultScriptPubKeyMan* vault = wallet.GetVaultSPKM()) return *vault;
    auto res = wallet.SetupVaultSPKM({}, /*watch_only=*/false);
    if (!res) throw JSONRPCError(RPC_WALLET_ERROR, util::ErrorString(res).original);
    return **res;
}

static std::string VaultAddressString(const VaultAddress& a)
{
    return EncodeDestination(WitnessUnknown{2, std::vector<unsigned char>(a.program.begin(), a.program.end())});
}

RPCHelpMan getnewvaultaddress()
{
    return RPCHelpMan{"getnewvaultaddress",
        "Return a new post quantum vault address (thc1z) of this wallet. The key is ML-DSA-44 (NIST FIPS 204) and comes\n"
        "from the wallet's own HD key, so a wallet backup covers it. Coins sent here show in the wallet balance and are\n"
        "spent with normal sends. A locked wallet hands out addresses made in advance.\n",
        {
            {"label", RPCArg::Type::STR, RPCArg::Default{""}, "Label for the address"},
            {"reuse_unused", RPCArg::Type::BOOL, RPCArg::Default{false}, "Give back the most recent receiving vault address again if nothing was "
                "ever paid to it, instead of a new one. Keeps the wallet from handing out long runs of unused addresses, which a restore "
                "from the 24 words might not look far enough ahead to find"},
        },
        RPCResult{RPCResult::Type::STR, "address", "The new vault address"},
        RPCExamples{HelpExampleCli("getnewvaultaddress", "") + HelpExampleCli("getnewvaultaddress", "\"deposit 1042\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    const std::string label{LabelFromValue(request.params[0])};
    VaultScriptPubKeyMan& vault = EnsureVault(*pwallet);
    if (!request.params[1].isNull() && request.params[1].get_bool()) {
        if (const auto last = vault.GetLastExternalScript()) {
            bool used = false;
            for (const auto& [txid, wtx] : pwallet->mapWallet) {
                for (const CTxOut& out : wtx.tx->vout) if (out.scriptPubKey == *last) { used = true; break; }
                if (used) break;
            }
            CTxDestination d;
            if (!used && ExtractDestination(*last, d)) {
                if (!label.empty()) pwallet->SetAddressBook(d, label, AddressPurpose::RECEIVE);
                return EncodeDestination(d);
            }
        }
    }
    auto dest = vault.GetNewVaultDestination(/*internal=*/false);
    if (!dest) throw JSONRPCError(RPC_WALLET_KEYPOOL_RAN_OUT, util::ErrorString(dest).original);
    pwallet->SetAddressBook(*dest, label, AddressPurpose::RECEIVE);
    return EncodeDestination(*dest);
},
    };
}

RPCHelpMan getnewhashvaultaddress()
{
    return RPCHelpMan{"getnewhashvaultaddress",
        "Return a new hash vault address (thc1r) of this wallet, for maximum safety storage. The key is SLH-DSA-SHA2-128s\n"
        "(NIST FIPS 205), whose security rests on SHA-256 alone, and comes from the same master seed as the wallet's 24 words,\n"
        "so the words and any wallet backup cover it. Coins here count in the balance, but normal sends leave them out\n"
        "(each one costs about twice a thc1z coin to spend): move them by picking them in Coin Control or with the\n"
        "THC Tools hash vault screen. Hash vault coins do not stake. The wallet must be unlocked.\n",
        {
            {"label", RPCArg::Type::STR, RPCArg::Default{""}, "Label for the address"},
        },
        RPCResult{RPCResult::Type::STR, "address", "The new hash vault address"},
        RPCExamples{HelpExampleCli("getnewhashvaultaddress", "") + HelpExampleCli("getnewhashvaultaddress", "\"savings\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    const std::string label{LabelFromValue(request.params[0])};
    VaultScriptPubKeyMan& vault = EnsureVault(*pwallet);
    auto dest = vault.GetNewHashVaultDestination();
    if (!dest) throw JSONRPCError(RPC_WALLET_UNLOCK_NEEDED, util::ErrorString(dest).original);
    pwallet->SetAddressBook(*dest, label, AddressPurpose::RECEIVE);
    return EncodeDestination(*dest);
},
    };
}

RPCHelpMan findvaultbyid()
{
    return RPCHelpMan{"findvaultbyid",
        "Find this wallet's own thc1z vault for a 20 byte contract identity (the first 20 bytes of the vault program,\n"
        "which is msg.sender when the vault calls a contract). Used for THC names and token history.\n",
        {
            {"id", RPCArg::Type::STR_HEX, RPCArg::Optional::NO, "The 20 byte identity (40 hex characters, 0x optional)"},
        },
        RPCResult{RPCResult::Type::STR, "address", "The vault address, or empty if this wallet has none with that identity"},
        RPCExamples{HelpExampleCli("findvaultbyid", "59d2912b2001d9e09aee2f17976710d75e650db4")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    std::string hex = request.params[0].get_str();
    if (hex.size() == 42 && (hex.compare(0, 2, "0x") == 0 || hex.compare(0, 2, "0X") == 0)) hex = hex.substr(2);
    if (hex.size() != 40 || !IsHex(hex)) throw JSONRPCError(RPC_INVALID_PARAMETER, "id must be 40 hex characters");
    LOCK(pwallet->cs_wallet);
    VaultScriptPubKeyMan& vault = EnsureVault(*pwallet);
    const std::vector<unsigned char> id = ParseHex(hex);
    const auto spk = vault.FindVaultById(id);
    CTxDestination d;
    if (!spk || !ExtractDestination(*spk, d)) return std::string();
    return EncodeDestination(d);
},
    };
}

RPCHelpMan getvaultinfo()
{
    return RPCHelpMan{"getvaultinfo",
        "Show this wallet's vault setup.\n",
        {},
        RPCResult{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::BOOL, "enabled", "Vaults are set up"},
            {RPCResult::Type::STR, "origin", /*optional=*/true, "hd (from the wallet HD key), phrase, or watch (watch only)"},
            {RPCResult::Type::BOOL, "watch_only", /*optional=*/true, "No vault keys here, only addresses"},
            {RPCResult::Type::BOOL, "encrypted", /*optional=*/true, "Vault seed stored encrypted"},
            {RPCResult::Type::NUM, "next_receive_index", /*optional=*/true, "Next receiving address index"},
            {RPCResult::Type::NUM, "next_change_index", /*optional=*/true, "Next change address index"},
            {RPCResult::Type::NUM, "receive_pool", /*optional=*/true, "Receiving addresses ready"},
            {RPCResult::Type::NUM, "change_pool", /*optional=*/true, "Change addresses ready"},
            {RPCResult::Type::BOOL, "vault_change", "Change goes to vault addresses"},
        }},
        RPCExamples{HelpExampleCli("getvaultinfo", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    UniValue r(UniValue::VOBJ);
    const VaultScriptPubKeyMan* vault = pwallet->GetVaultSPKM();
    r.pushKV("enabled", vault != nullptr);
    if (vault) {
        const VaultMeta m = vault->GetMeta();
        r.pushKV("origin", m.origin);
        r.pushKV("watch_only", m.watch_only);
        r.pushKV("encrypted", m.crypted);
        r.pushKV("next_receive_index", (uint64_t)m.next_external);
        r.pushKV("next_change_index", (uint64_t)m.next_internal);
        r.pushKV("receive_pool", (uint64_t)vault->PoolSize(false));
        r.pushKV("change_pool", (uint64_t)vault->PoolSize(true));
    }
    r.pushKV("vault_change", pwallet->m_vault_change);
    return r;
},
    };
}

RPCHelpMan getvaultphrase()
{
    return RPCHelpMan{"getvaultphrase",
        "Show the vault seed as 24 words (BIP39 word list with checksum). Anyone with these words can spend every vault\n"
        "coin of this wallet: write them on paper, never type them into a website. The wallet backup also covers vaults.\n",
        {},
        RPCResult{RPCResult::Type::STR, "phrase", "24 words"},
        RPCExamples{HelpExampleCli("getvaultphrase", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    EnsureWalletIsUnlocked(*pwallet);
    auto phrase = EnsureVault(*pwallet).GetPhrase();
    if (!phrase) throw JSONRPCError(RPC_WALLET_ERROR, util::ErrorString(phrase).original);
    return *phrase;
},
    };
}

RPCHelpMan getvaultstakingseeds()
{
    return RPCHelpMan{"getvaultstakingseeds",
        "Key seeds of this wallet's vault addresses that hold coins, for startvaultstaking. They can spend those coins:\n"
        "pass them straight to startvaultstaking and never store or share them.\n"
        "Example: hempcoin-cli startvaultstaking \"$(hempcoin-cli getvaultstakingseeds)\"\n",
        {
            {"include_unused", RPCArg::Type::BOOL, RPCArg::Default{false}, "Also include this wallet's vault addresses that hold nothing yet "
                "(the next receive and change addresses), so coins that arrive later start staking without a restart"},
        },
        RPCResult{RPCResult::Type::ARR, "", "Hex seeds", {{RPCResult::Type::STR_HEX, "seed", ""}}},
        RPCExamples{HelpExampleCli("getvaultstakingseeds", "")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    EnsureWalletIsUnlocked(*pwallet);
    const VaultScriptPubKeyMan& vault = EnsureVault(*pwallet);
    std::set<CScript> held;
    if (!request.params[0].isNull() && request.params[0].get_bool()) {
        for (const CScript& spk : vault.GetScriptPubKeys()) held.insert(spk);
    }
    for (const auto& [txid, wtx] : pwallet->mapWallet) {
        for (unsigned int i = 0; i < wtx.tx->vout.size(); ++i) {
            const CScript& spk = wtx.tx->vout[i].scriptPubKey;
            if (vault.IsMine(spk) && !pwallet->IsSpent(COutPoint(txid, i))) held.insert(spk);
        }
    }
    std::vector<std::vector<unsigned char>> seeds;
    if (!vault.GetStakingSeeds(held, seeds)) throw JSONRPCError(RPC_WALLET_ERROR, "Vault seed not readable");
    UniValue arr(UniValue::VARR);
    for (auto& sd : seeds) { arr.push_back(HexStr(sd)); memory_cleanse(sd.data(), sd.size()); }
    return arr;
},
    };
}

static constexpr unsigned int RESTORE_LOOKAHEAD{2000};

RPCHelpMan restorevaultphrase()
{
    return RPCHelpMan{"restorevaultphrase",
        "Set up this wallet's vaults from a 24 word vault phrase (for a wallet that has no vaults yet, for example a new\n"
        "wallet restoring vault coins only). Then run rescanblockchain to find the coins. A restore looks 2,000 addresses ahead\n"
        "on each chain, so coins paid after long runs of unused addresses are found too. Normal vaults, hash vaults and\n"
        "guarded vaults (from their encrypted recovery records) come back; if listguardedvaults then shows a vault, run\n"
        "rescanblockchain once more so coins paid to it before its record are found. Vaults made from separate seeds\n"
        "(Quantum Vault tool, cold staking, custom script vaults) are not part of the 24 words.\n",
        {
            {"phrase", RPCArg::Type::STR, RPCArg::Optional::NO, "The 24 words"},
        },
        RPCResult{RPCResult::Type::STR, "address", "The first receiving vault address, to check against your records"},
        RPCExamples{HelpExampleCli("restorevaultphrase", "\"word1 word2 ... word24\"")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    EnsureWalletIsUnlocked(*pwallet);
    if (pwallet->GetVaultSPKM()) throw JSONRPCError(RPC_WALLET_ERROR, "This wallet already has vaults. Restore into a new wallet made with blank=true.");
    auto seed = VaultScriptPubKeyMan::PhraseToSeed(request.params[0].get_str());
    if (!seed) throw JSONRPCError(RPC_INVALID_PARAMETER, util::ErrorString(seed).original);
    auto res = pwallet->SetupVaultSPKM(*seed, /*watch_only=*/false);
    memory_cleanse(seed->data(), seed->size());
    if (!res) throw JSONRPCError(RPC_WALLET_ERROR, util::ErrorString(res).original);
    // THC: look much further ahead than usual, so the rescan finds coins paid to addresses handed out after long
    // runs of unused ones (Receive or Payment Link clicked many times).
    (*res)->TopUp(RESTORE_LOOKAHEAD);
    // Read every block on the rescan, so guarded vault recovery records are found (block filters skip them).
    (*res)->m_recovery_scan = true;
    auto first = (*res)->ExportAddresses(false, 1);
    if (!first || first->empty()) throw JSONRPCError(RPC_WALLET_ERROR, "Could not derive vault addresses");
    return VaultAddressString(first->front());
},
    };
}

RPCHelpMan exportvaultaddresses()
{
    return RPCHelpMan{"exportvaultaddresses",
        "Export vault addresses for a watch only wallet (an exchange's online wallet). The signing wallet keeps the keys\n"
        "offline; the watch only wallet tracks deposits, builds unsigned transactions (PSBT) and sends change to the\n"
        "exported change addresses. Nothing secret is exported.\n",
        {
            {"receive_count", RPCArg::Type::NUM, RPCArg::Default{1000}, "Receiving addresses (index 0 up)"},
            {"change_count", RPCArg::Type::NUM, RPCArg::Default{1000}, "Change addresses (index 0 up)"},
        },
        RPCResult{RPCResult::Type::ARR, "", "", {{RPCResult::Type::OBJ, "", "", {
            {RPCResult::Type::STR, "address", "Vault address"},
            {RPCResult::Type::BOOL, "change", "Change address"},
            {RPCResult::Type::NUM, "index", "Index"},
        }}}},
        RPCExamples{HelpExampleCli("exportvaultaddresses", "5000 2000")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    VaultScriptPubKeyMan& vault = EnsureVault(*pwallet);
    const int64_t n_recv = request.params[0].isNull() ? 1000 : request.params[0].getInt<int64_t>();
    const int64_t n_change = request.params[1].isNull() ? 1000 : request.params[1].getInt<int64_t>();
    if (n_recv < 0 || n_change < 0 || n_recv > 1000000 || n_change > 1000000) throw JSONRPCError(RPC_INVALID_PARAMETER, "Counts must be 0 to 1,000,000");
    UniValue arr(UniValue::VARR);
    for (const bool internal : {false, true}) {
        auto addrs = vault.ExportAddresses(internal, internal ? n_change : n_recv);
        if (!addrs) throw JSONRPCError(RPC_WALLET_ERROR, util::ErrorString(addrs).original);
        for (const VaultAddress& a : *addrs) {
            UniValue o(UniValue::VOBJ);
            o.pushKV("address", VaultAddressString(a));
            o.pushKV("change", a.internal);
            o.pushKV("index", (uint64_t)a.index);
            arr.push_back(std::move(o));
        }
    }
    return arr;
},
    };
}

RPCHelpMan importvaultaddresses()
{
    return RPCHelpMan{"importvaultaddresses",
        "Import vault addresses from exportvaultaddresses into a watch only wallet (created with disable_private_keys=true).\n"
        "The wallet then shows deposits and balances and builds unsigned PSBTs with walletcreatefundedpsbt, with change to\n"
        "the imported change addresses. Sign them on the offline wallet with walletprocesspsbt. Rescan to find old coins.\n",
        {
            {"addresses", RPCArg::Type::ARR, RPCArg::Optional::NO, "Output of exportvaultaddresses",
                {{"", RPCArg::Type::OBJ, RPCArg::Optional::OMITTED, "", {
                    {"address", RPCArg::Type::STR, RPCArg::Optional::NO, "Vault address"},
                    {"change", RPCArg::Type::BOOL, RPCArg::Optional::NO, "Change address"},
                    {"index", RPCArg::Type::NUM, RPCArg::Optional::NO, "Index"},
                }}}},
        },
        RPCResult{RPCResult::Type::NUM, "", "Addresses imported"},
        RPCExamples{HelpExampleCli("importvaultaddresses", "'[{\"address\":\"thc1z...\",\"change\":false,\"index\":0}]'")},
        [&](const RPCHelpMan& self, const JSONRPCRequest& request) -> UniValue
{
    std::shared_ptr<CWallet> const pwallet = GetWalletForJSONRPCRequest(request);
    if (!pwallet) return UniValue::VNULL;
    LOCK(pwallet->cs_wallet);
    VaultScriptPubKeyMan* vault = pwallet->GetVaultSPKM();
    if (!vault) {
        auto res = pwallet->SetupVaultSPKM({}, /*watch_only=*/true);
        if (!res) throw JSONRPCError(RPC_WALLET_ERROR, util::ErrorString(res).original);
        vault = *res;
    }
    if (vault->HavePrivateKeys()) throw JSONRPCError(RPC_WALLET_ERROR, "This wallet holds vault keys; import only into a watch only wallet");
    WalletBatch batch(pwallet->GetDatabase());
    int n = 0;
    for (const UniValue& o : request.params[0].get_array().getValues()) {
        const CTxDestination dest = DecodeDestination(o.find_value("address").get_str());
        const auto* wu = std::get_if<WitnessUnknown>(&dest);
        if (!wu || wu->GetWitnessVersion() != 2 || wu->GetWitnessProgram().size() != 32) throw JSONRPCError(RPC_INVALID_ADDRESS_OR_KEY, "Not a thc1z vault address");
        VaultAddress a;
        std::copy(wu->GetWitnessProgram().begin(), wu->GetWitnessProgram().end(), a.program.begin());
        a.internal = o.find_value("change").get_bool();
        a.index = (uint32_t)o.find_value("index").getInt<int64_t>();
        if (!vault->ImportAddress(batch, a)) throw JSONRPCError(RPC_WALLET_ERROR, "Could not save the address");
        if (!a.internal) pwallet->SetAddressBook(dest, "", AddressPurpose::RECEIVE);
        ++n;
    }
    return n;
},
    };
}

} // namespace wallet
