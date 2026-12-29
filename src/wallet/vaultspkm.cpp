// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <wallet/vaultspkm.h>
#include <crypto/slhdsa.h>

#include <algorithm>

#include <addresstype.h>
#include <crypto/mldsa.h>
#include <crypto/mlkem.h>
#include <crypto/sha256.h>
#include <random.h>
#include <crypto/common.h>
#include <crypto/chacha20poly1305.h>
#include <hash.h>
#include <psbt.h>
#include <script/interpreter.h>
#include <script/signingprovider.h>
#include <support/cleanse.h>
#include <util/strencodings.h>
#include <util/string.h>
#include <wallet/bip39_english.h>
#include <wallet/crypter.h>
#include <wallet/walletdb.h>

#include <sstream>

namespace wallet {

namespace {
const char* const KEY_TAG = "THC vault key v1";
const char* const HASH_KEY_TAG = "THC hash vault key v1";

CScript HashVaultScript(const uint256& program)
{
    return CScript() << OP_3 << std::vector<unsigned char>(program.begin(), program.end());
}
const char* const MASTER_TAG = "THC vault master v1";

CScript VaultScript(const uint256& program)
{
    return CScript() << OP_2 << std::vector<unsigned char>(program.begin(), program.end());
}

uint256 SeedIV()
{
    return Hash(std::string{"THC vault seed iv"});
}
} // namespace

uint256 VaultScriptPubKeyMan::ID()
{
    static const uint256 id = Hash(std::string{"THC vault script manager v1"});
    return id;
}

VaultScriptPubKeyMan::VaultScriptPubKeyMan(WalletStorage& storage, uint32_t lookahead)
    : ScriptPubKeyMan(storage), m_lookahead(lookahead) {}

std::vector<unsigned char> VaultScriptPubKeyMan::MasterFromHDKey(const CKey& key, const ChainCode& chaincode)
{
    std::vector<unsigned char> out(32);
    CSHA256 h;
    h.Write(reinterpret_cast<const unsigned char*>(MASTER_TAG), strlen(MASTER_TAG));
    h.Write(UCharCast(key.begin()), key.size());
    h.Write(chaincode.begin(), chaincode.size());
    h.Finalize(out.data());
    return out;
}

bool VaultScriptPubKeyMan::DeriveKey(std::span<const unsigned char> master, bool internal, uint32_t index, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey)
{
    if (master.size() != 32) return false;
    unsigned char key_seed[32];
    unsigned char idx[4];
    WriteLE32(idx, index);
    const unsigned char chain = internal ? 1 : 0;
    CSHA256().Write(reinterpret_cast<const unsigned char*>(KEY_TAG), strlen(KEY_TAG))
        .Write(master.data(), master.size()).Write(&chain, 1).Write(idx, 4).Finalize(key_seed);
    const bool ok = mldsa44::KeyFromSeed(std::span<const unsigned char>(key_seed, 32), pubkey, seckey);
    memory_cleanse(key_seed, sizeof(key_seed));
    return ok;
}

bool VaultScriptPubKeyMan::DeriveHashKey(std::span<const unsigned char> master, uint32_t index, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey)
{
    if (master.size() != 32) return false;
    unsigned char idx[4];
    WriteLE32(idx, index);
    std::vector<unsigned char> seed(32);
    CSHA256().Write(reinterpret_cast<const unsigned char*>(HASH_KEY_TAG), strlen(HASH_KEY_TAG))
        .Write(master.data(), master.size()).Write(idx, 4).Finalize(seed.data());
    const bool ok = slhdsa128s::KeyFromSeed(seed, pubkey, seckey);
    memory_cleanse(seed.data(), seed.size());
    return ok;
}

bool VaultScriptPubKeyMan::GetStakingSeeds(const std::set<CScript>& scripts, std::vector<std::vector<unsigned char>>& out) const
{
    LOCK(cs_vault);
    std::vector<unsigned char> master;
    if (!GetSeed(master) || master.size() != 32) return false;
    for (const auto& [key, spk] : m_by_index) {
        if (!scripts.count(spk)) continue;
        std::vector<unsigned char> key_seed(32);
        unsigned char idx[4];
        WriteLE32(idx, key.second);
        const unsigned char chain = key.first ? 1 : 0;
        CSHA256().Write(reinterpret_cast<const unsigned char*>(KEY_TAG), strlen(KEY_TAG))
            .Write(master.data(), master.size()).Write(&chain, 1).Write(idx, 4).Finalize(key_seed.data());
        out.push_back(std::move(key_seed));
    }
    memory_cleanse(master.data(), master.size());
    return true;
}

std::string VaultScriptPubKeyMan::SeedToPhrase(std::span<const unsigned char> seed)
{
    // BIP39: 256 bits of entropy plus the first 8 bits of its SHA256 give 24 words of 11 bits.
    unsigned char check[32];
    CSHA256().Write(seed.data(), seed.size()).Finalize(check);
    std::vector<unsigned char> bits(seed.begin(), seed.end());
    bits.push_back(check[0]);
    std::string out;
    for (int w = 0; w < 24; ++w) {
        int v = 0;
        for (int b = 0; b < 11; ++b) {
            const int pos = w * 11 + b;
            v = (v << 1) | ((bits[pos / 8] >> (7 - pos % 8)) & 1);
        }
        if (w) out += ' ';
        out += BIP39_ENGLISH[v];
    }
    return out;
}

util::Result<std::vector<unsigned char>> VaultScriptPubKeyMan::PhraseToSeed(const std::string& phrase)
{
    std::vector<std::string> words;
    std::istringstream in(phrase);
    for (std::string w; in >> w;) words.push_back(ToLower(w));
    if (words.size() != 24) return util::Error{Untranslated("The vault phrase must be 24 words")};
    std::vector<unsigned char> bits(33, 0);
    for (size_t w = 0; w < 24; ++w) {
        int v = -1;
        for (int i = 0; i < 2048; ++i) {
            if (words[w] == BIP39_ENGLISH[i]) { v = i; break; }
        }
        if (v < 0) return util::Error{Untranslated(strprintf("Word %d (%s) is not in the BIP39 English list", w + 1, words[w]))};
        for (int b = 0; b < 11; ++b) {
            if ((v >> (10 - b)) & 1) {
                const size_t pos = w * 11 + b;
                bits[pos / 8] |= 1 << (7 - pos % 8);
            }
        }
    }
    std::vector<unsigned char> seed(bits.begin(), bits.begin() + 32);
    unsigned char check[32];
    CSHA256().Write(seed.data(), seed.size()).Finalize(check);
    if (check[0] != bits[32]) return util::Error{Untranslated("The vault phrase checksum does not match: a word is wrong or out of order")};
    return seed;
}

bool VaultScriptPubKeyMan::GetSeed(std::vector<unsigned char>& out) const
{
    AssertLockHeld(cs_vault);
    if (m_meta.watch_only) return false;
    if (!m_meta.crypted) {
        if (m_plain_seed.size() != 32) return false;
        out = m_plain_seed;
        return true;
    }
    return m_storage.WithEncryptionKey([&](const CKeyingMaterial& master_key) {
        CKeyingMaterial plain;
        if (!DecryptSecret(master_key, m_meta.secret, SeedIV(), plain) || plain.size() != 32) return false;
        out.assign(plain.begin(), plain.end());
        return true;
    });
}

bool VaultScriptPubKeyMan::WriteMeta(WalletBatch& batch) const
{
    AssertLockHeld(cs_vault);
    VaultMeta meta = m_meta;
    meta.version = VaultMeta::CURRENT_VERSION;
    if (!meta.crypted) meta.secret = m_plain_seed;
    return batch.WriteVaultMeta(ID(), meta);
}

void VaultScriptPubKeyMan::AddKnown(const VaultAddress& addr)
{
    AssertLockHeld(cs_vault);
    const CScript script = VaultScript(addr.program);
    m_scripts[script] = addr;
    m_by_index[{addr.internal, addr.index}] = script;
    uint32_t& known = m_derived[addr.internal ? 1 : 0];
    known = std::max(known, addr.index + 1);
}

bool VaultScriptPubKeyMan::SetupSeed(WalletBatch& batch, const std::vector<unsigned char>& master, const std::string& origin)
{
    LOCK(cs_vault);
    if (master.size() != 32) return false;
    m_meta = VaultMeta{};
    m_meta.create_time = GetTime();
    m_meta.origin = origin;
    m_plain_seed = master;
    if (m_storage.HasEncryptionKeys()) {
        // Never store the seed in the clear in an encrypted wallet.
        bool ok = m_storage.WithEncryptionKey([&](const CKeyingMaterial& master_key) {
            return Encrypt(master_key, nullptr);
        });
        if (!ok) return false;
    }
    if (!WriteMeta(batch)) return false;
    std::set<CScript> new_spks;
    TopUpLocked(new_spks);
    m_storage.TopUpCallback(new_spks, this);
    return true;
}

bool VaultScriptPubKeyMan::SetupWatchOnly(WalletBatch& batch)
{
    LOCK(cs_vault);
    m_meta = VaultMeta{};
    m_meta.watch_only = true;
    m_meta.origin = "watch";
    m_meta.create_time = GetTime();
    return WriteMeta(batch);
}

static CScript GuardedSpk(const CScript& ws)
{
    uint256 program;
    CSHA256().Write(ws.data(), ws.size()).Finalize(program.begin());
    return CScript() << OP_4 << std::vector<unsigned char>(program.begin(), program.end());
}

void VaultScriptPubKeyMan::LoadMeta(const VaultMeta& meta)
{
    LOCK(cs_vault);
    m_meta = meta;
    for (const auto& g : meta.guarded) {
        const CScript ws(g.begin(), g.end());
        m_guarded[GuardedSpk(ws)] = ws;
    }
    for (uint32_t i = 0; i < meta.hash_programs.size(); ++i) m_hash[HashVaultScript(meta.hash_programs[i])] = i;
    if (!meta.crypted && !meta.watch_only) {
        m_plain_seed = meta.secret;
        m_meta.secret.clear();
    }
}

void VaultScriptPubKeyMan::LoadAddress(const VaultAddress& addr)
{
    LOCK(cs_vault);
    AddKnown(addr);
}

void VaultScriptPubKeyMan::FinishLoad()
{
    std::set<CScript> spks;
    {
        LOCK(cs_vault);
        // Hash vaults arrived in build 22. A wallet from an older build (or one that went back to one) has no hash
        // vault list yet: derive it now when the seed is readable, so hash vault coins show at once.
        if (!m_meta.watch_only && m_meta.hash_programs.empty() && !m_plain_seed.empty()) TopUpLocked(spks);
        for (const auto& [script, _] : m_scripts) spks.insert(script);
        for (const auto& [script, _] : m_guarded) spks.insert(script);
        for (const auto& [script, _] : m_hash) spks.insert(script);
    }
    m_storage.TopUpCallback(spks, this);
}

bool VaultScriptPubKeyMan::TopUpLocked(std::set<CScript>& new_spks, uint32_t lookahead)
{
    AssertLockHeld(cs_vault);
    if (m_meta.watch_only) return true;
    const uint32_t ahead = std::max(m_lookahead, lookahead);
    const uint32_t target[2] = {m_meta.next_external + ahead, m_meta.next_internal + ahead};
    const uint32_t hash_target = m_meta.next_hash + HASH_LOOKAHEAD;
    if (m_derived[0] >= target[0] && m_derived[1] >= target[1] && m_meta.hash_programs.size() >= hash_target) return true;
    std::vector<unsigned char> seed;
    if (!GetSeed(seed)) return false;
    WalletBatch batch(m_storage.GetDatabase());
    for (int c = 0; c < 2; ++c) {
        while (m_derived[c] < target[c]) {
            std::vector<unsigned char> pk, sk;
            if (!DeriveKey(seed, c == 1, m_derived[c], pk, sk)) { memory_cleanse(seed.data(), seed.size()); return false; }
            memory_cleanse(sk.data(), sk.size());
            VaultAddress addr;
            CSHA256().Write(pk.data(), pk.size()).Finalize(addr.program.begin());
            addr.internal = c == 1;
            addr.index = m_derived[c];
            if (!batch.WriteVaultAddress(ID(), addr)) { memory_cleanse(seed.data(), seed.size()); return false; }
            AddKnown(addr);
            new_spks.insert(VaultScript(addr.program));
        }
    }
    // Hash vaults: a short lookahead, so a restore from the 24 words finds the ones in use.
    bool hash_added = false;
    while (m_meta.hash_programs.size() < hash_target) {
        std::vector<unsigned char> pk, sk;
        if (!DeriveHashKey(seed, (uint32_t)m_meta.hash_programs.size(), pk, sk)) { memory_cleanse(seed.data(), seed.size()); return false; }
        memory_cleanse(sk.data(), sk.size());
        uint256 program;
        CSHA256().Write(pk.data(), pk.size()).Finalize(program.begin());
        const CScript script = HashVaultScript(program);
        m_hash[script] = (uint32_t)m_meta.hash_programs.size();
        m_meta.hash_programs.push_back(program);
        new_spks.insert(script);
        hash_added = true;
    }
    memory_cleanse(seed.data(), seed.size());
    if (hash_added && !WriteMeta(batch)) return false;
    return true;
}

bool VaultScriptPubKeyMan::TopUp(unsigned int size)
{
    std::set<CScript> new_spks;
    bool ok;
    {
        LOCK(cs_vault);
        ok = TopUpLocked(new_spks, size); // size > 0 looks further ahead once, for example right after a restore
    }
    if (!new_spks.empty()) m_storage.TopUpCallback(new_spks, this);
    return ok;
}

util::Result<CTxDestination> VaultScriptPubKeyMan::GetNewVaultDestination(bool internal)
{
    std::set<CScript> new_spks;
    CTxDestination dest;
    {
        LOCK(cs_vault);
        TopUpLocked(new_spks);  // best effort: a locked wallet uses the pool
        uint32_t& next = internal ? m_meta.next_internal : m_meta.next_external;
        const auto it = m_by_index.find({internal, next});
        if (it == m_by_index.end()) {
            return util::Error{m_meta.watch_only ? Untranslated("No more imported vault addresses, import more from the signing wallet")
                                                 : Untranslated("Vault address pool is empty, unlock the wallet to make more")};
        }
        const VaultAddress& addr = m_scripts.at(it->second);
        dest = WitnessUnknown{2, std::vector<unsigned char>(addr.program.begin(), addr.program.end())};
        ++next;
        WalletBatch batch(m_storage.GetDatabase());
        if (!WriteMeta(batch)) return util::Error{Untranslated("Could not save the vault state")};
        TopUpLocked(new_spks);
    }
    if (!new_spks.empty()) m_storage.TopUpCallback(new_spks, this);
    return dest;
}

util::Result<std::vector<VaultAddress>> VaultScriptPubKeyMan::ExportAddresses(bool internal, uint32_t count)
{
    std::set<CScript> new_spks;
    std::vector<VaultAddress> out;
    {
        LOCK(cs_vault);
        const int c = internal ? 1 : 0;
        if (m_derived[c] < count) {
            if (m_meta.watch_only) return util::Error{Untranslated("A watch only vault wallet cannot make new addresses")};
            std::vector<unsigned char> seed;
            if (!GetSeed(seed)) return util::Error{Untranslated("Unlock the wallet to derive more vault addresses")};
            WalletBatch batch(m_storage.GetDatabase());
            while (m_derived[c] < count) {
                std::vector<unsigned char> pk, sk;
                if (!DeriveKey(seed, internal, m_derived[c], pk, sk)) break;
                memory_cleanse(sk.data(), sk.size());
                VaultAddress addr;
                CSHA256().Write(pk.data(), pk.size()).Finalize(addr.program.begin());
                addr.internal = internal;
                addr.index = m_derived[c];
                batch.WriteVaultAddress(ID(), addr);
                AddKnown(addr);
                new_spks.insert(VaultScript(addr.program));
            }
            memory_cleanse(seed.data(), seed.size());
        }
        for (uint32_t i = 0; i < count; ++i) {
            const auto it = m_by_index.find({internal, i});
            if (it != m_by_index.end()) out.push_back(m_scripts.at(it->second));
        }
    }
    if (!new_spks.empty()) m_storage.TopUpCallback(new_spks, this);
    return out;
}

bool VaultScriptPubKeyMan::ImportAddress(WalletBatch& batch, const VaultAddress& addr)
{
    std::set<CScript> spks;
    {
        LOCK(cs_vault);
        if (!m_meta.watch_only) return false;
        if (!batch.WriteVaultAddress(ID(), addr)) return false;
        AddKnown(addr);
        spks.insert(VaultScript(addr.program));
    }
    m_storage.TopUpCallback(spks, this);
    return true;
}

util::Result<std::string> VaultScriptPubKeyMan::GetPhrase() const
{
    LOCK(cs_vault);
    if (m_meta.watch_only) return util::Error{Untranslated("A watch only vault wallet has no phrase")};
    std::vector<unsigned char> seed;
    if (!GetSeed(seed)) return util::Error{Untranslated("Unlock the wallet first")};
    std::string phrase = SeedToPhrase(seed);
    memory_cleanse(seed.data(), seed.size());
    return phrase;
}

VaultMeta VaultScriptPubKeyMan::GetMeta() const
{
    LOCK(cs_vault);
    VaultMeta m = m_meta;
    m.secret.clear();
    return m;
}

std::optional<CScript> VaultScriptPubKeyMan::GetLastExternalScript() const
{
    LOCK(cs_vault);
    if (m_meta.next_external == 0) return std::nullopt;
    const uint32_t want = m_meta.next_external - 1;
    for (const auto& [script, addr] : m_scripts) {
        if (!addr.internal && addr.index == want) return script;
    }
    return std::nullopt;
}

size_t VaultScriptPubKeyMan::PoolSize(bool internal) const
{
    LOCK(cs_vault);
    const uint32_t next = internal ? m_meta.next_internal : m_meta.next_external;
    const uint32_t known = m_derived[internal ? 1 : 0];
    return known > next ? known - next : 0;
}

bool VaultScriptPubKeyMan::IsMine(const CScript& script) const
{
    LOCK(cs_vault);
    return m_scripts.count(script) > 0 || m_guarded.count(script) > 0 || m_hash.count(script) > 0;
}

bool VaultScriptPubKeyMan::IsGuarded(const CScript& script_pubkey) const
{
    LOCK(cs_vault);
    return m_guarded.count(script_pubkey) > 0;
}

bool VaultScriptPubKeyMan::IsHashVault(const CScript& script_pubkey) const
{
    LOCK(cs_vault);
    return m_hash.count(script_pubkey) > 0;
}

util::Result<CTxDestination> VaultScriptPubKeyMan::GetNewHashVaultDestination()
{
    std::set<CScript> new_spks;
    CTxDestination dest;
    {
        LOCK(cs_vault);
        if (m_meta.watch_only) return util::Error{Untranslated("A watch only wallet cannot make hash vaults")};
        TopUpLocked(new_spks);
        if (m_meta.next_hash >= m_meta.hash_programs.size()) return util::Error{Untranslated("Unlock the wallet to make a hash vault address")};
        const uint256& program = m_meta.hash_programs[m_meta.next_hash];
        dest = WitnessUnknown{3, std::vector<unsigned char>(program.begin(), program.end())};
        ++m_meta.next_hash;
        WalletBatch batch(m_storage.GetDatabase());
        if (!WriteMeta(batch)) return util::Error{Untranslated("Could not save the vault state")};
        TopUpLocked(new_spks);
    }
    if (!new_spks.empty()) m_storage.TopUpCallback(new_spks, this);
    return dest;
}

std::vector<CScript> VaultScriptPubKeyMan::GetGuardedScripts() const
{
    LOCK(cs_vault);
    std::vector<CScript> out;
    for (const auto& [_, ws] : m_guarded) out.push_back(ws);
    return out;
}

bool VaultScriptPubKeyMan::AddGuarded(WalletBatch& batch, const CScript& witness_script)
{
    const CScript spk = GuardedSpk(witness_script);
    {
        LOCK(cs_vault);
        if (m_guarded.count(spk)) return true;
        m_guarded[spk] = witness_script;
        m_meta.guarded.emplace_back(witness_script.begin(), witness_script.end());
        m_meta.version = VaultMeta::CURRENT_VERSION;
        if (!WriteMeta(batch)) return false;
    }
    m_storage.TopUpCallback({spk}, this);
    return true;
}

bool VaultScriptPubKeyMan::CheckDecryptionKey(const CKeyingMaterial& master_key)
{
    LOCK(cs_vault);
    if (m_meta.watch_only || !m_meta.crypted) return true;
    CKeyingMaterial plain;
    return DecryptSecret(master_key, m_meta.secret, SeedIV(), plain) && plain.size() == 32;
}

bool VaultScriptPubKeyMan::Encrypt(const CKeyingMaterial& master_key, WalletBatch* batch)
{
    LOCK(cs_vault);
    if (m_meta.watch_only || m_meta.crypted) return true;
    if (m_plain_seed.size() != 32) return false;
    std::vector<unsigned char> crypted;
    if (!EncryptSecret(master_key, CKeyingMaterial(m_plain_seed.begin(), m_plain_seed.end()), SeedIV(), crypted)) return false;
    m_meta.crypted = true;
    m_meta.secret = crypted;
    memory_cleanse(m_plain_seed.data(), m_plain_seed.size());
    m_plain_seed.clear();
    if (batch) return WriteMeta(*batch);
    return true;
}

std::vector<WalletDestination> VaultScriptPubKeyMan::MarkUnusedAddresses(const CScript& script)
{
    std::vector<WalletDestination> out;
    std::set<CScript> new_spks;
    {
        LOCK(cs_vault);
        if (const auto h = m_hash.find(script); h != m_hash.end()) {
            // A payment to a hash vault (for example found by a rescan after a restore): move past it.
            if (h->second >= m_meta.next_hash) {
                m_meta.next_hash = h->second + 1;
                WalletBatch batch(m_storage.GetDatabase());
                WriteMeta(batch);
                TopUpLocked(new_spks);
            }
            const uint256& program = m_meta.hash_programs[h->second];
            out.push_back(WalletDestination{WitnessUnknown{3, std::vector<unsigned char>(program.begin(), program.end())}, false});
        }
        const auto it = m_scripts.find(script);
        if (it != m_scripts.end()) {
            const VaultAddress addr = it->second;
            uint32_t& next = addr.internal ? m_meta.next_internal : m_meta.next_external;
            if (addr.index >= next) {
                next = addr.index + 1;
                WalletBatch batch(m_storage.GetDatabase());
                WriteMeta(batch);
                TopUpLocked(new_spks);
            }
            out.push_back(WalletDestination{WitnessUnknown{2, std::vector<unsigned char>(addr.program.begin(), addr.program.end())}, addr.internal});
        }
    }
    if (!new_spks.empty()) m_storage.TopUpCallback(new_spks, this);
    return out;
}

bool VaultScriptPubKeyMan::CanGetAddresses(bool internal) const
{
    return PoolSize(internal) > 0 || HavePrivateKeys();
}

bool VaultScriptPubKeyMan::HavePrivateKeys() const
{
    LOCK(cs_vault);
    return !m_meta.watch_only;
}

bool VaultScriptPubKeyMan::HaveCryptedKeys() const
{
    LOCK(cs_vault);
    return m_meta.crypted;
}

int64_t VaultScriptPubKeyMan::GetTimeFirstKey() const
{
    LOCK(cs_vault);
    return m_meta.create_time;
}

std::unique_ptr<SigningProvider> VaultScriptPubKeyMan::GetSolvingProvider(const CScript& script) const
{
    if (!IsMine(script)) return nullptr;
    return std::make_unique<FlatSigningProvider>();
}

bool VaultScriptPubKeyMan::CanProvide(const CScript& script, SignatureData& sigdata)
{
    return IsMine(script);
}

std::unordered_set<CScript, SaltedSipHasher> VaultScriptPubKeyMan::GetScriptPubKeys() const
{
    LOCK(cs_vault);
    std::unordered_set<CScript, SaltedSipHasher> out;
    for (const auto& [script, _] : m_scripts) out.insert(script);
    for (const auto& [script, _] : m_guarded) out.insert(script);
    for (const auto& [script, _] : m_hash) out.insert(script);
    return out;
}

bool VaultScriptPubKeyMan::SignInput(CMutableTransaction& tx, unsigned int n, const CTxOut& prev, std::vector<std::vector<unsigned char>>& witness, std::string& error) const
{
    LOCK(cs_vault);
    if (const auto h = m_hash.find(prev.scriptPubKey); h != m_hash.end()) {
        std::vector<unsigned char> seed;
        if (!GetSeed(seed)) { error = m_meta.watch_only ? "watch only vault wallet: sign this on the offline signing wallet" : "wallet is locked"; return false; }
        std::vector<unsigned char> pk, sk;
        const bool derived = DeriveHashKey(seed, h->second, pk, sk);
        memory_cleanse(seed.data(), seed.size());
        if (!derived) { error = "hash vault key derivation failed"; return false; }
        uint256 program;
        CSHA256().Write(pk.data(), pk.size()).Finalize(program.begin());
        if (program != m_meta.hash_programs[h->second]) { memory_cleanse(sk.data(), sk.size()); error = "hash vault key does not match the address"; return false; }
        const uint256 sighash = SignatureHash(prev.scriptPubKey, tx, n, SIGHASH_ALL, prev.nValue, SigVersion::WITNESS_V0);
        std::vector<unsigned char> sig;
        const bool ok = slhdsa128s::Sign(sk, std::span<const unsigned char>(sighash.begin(), 32), sig);
        memory_cleanse(sk.data(), sk.size());
        if (!ok) { error = "SLH-DSA signing failed"; return false; }
        witness = {sig, pk};
        return true;
    }
    const auto it = m_scripts.find(prev.scriptPubKey);
    if (it == m_scripts.end()) { error = "not a vault of this wallet"; return false; }
    std::vector<unsigned char> seed;
    if (!GetSeed(seed)) { error = m_meta.watch_only ? "watch only vault wallet: sign this on the offline signing wallet" : "wallet is locked"; return false; }
    std::vector<unsigned char> pk, sk;
    const bool derived = DeriveKey(seed, it->second.internal, it->second.index, pk, sk);
    memory_cleanse(seed.data(), seed.size());
    if (!derived) { error = "vault key derivation failed"; return false; }
    uint256 program;
    CSHA256().Write(pk.data(), pk.size()).Finalize(program.begin());
    if (program != it->second.program) { memory_cleanse(sk.data(), sk.size()); error = "vault key does not match the address"; return false; }
    const uint256 sighash = SignatureHash(prev.scriptPubKey, tx, n, SIGHASH_ALL, prev.nValue, SigVersion::WITNESS_V0);
    std::vector<unsigned char> sig;
    const bool ok = mldsa44::Sign(sk, std::span<const unsigned char>(sighash.begin(), 32), sig);
    memory_cleanse(sk.data(), sk.size());
    if (!ok) { error = "ML-DSA signing failed"; return false; }
    witness = {sig, pk};
    return true;
}

bool VaultScriptPubKeyMan::SignTransaction(CMutableTransaction& tx, const std::map<COutPoint, Coin>& coins, int sighash, std::map<int, bilingual_str>& input_errors) const
{
    for (unsigned int i = 0; i < tx.vin.size(); ++i) {
        const auto coin = coins.find(tx.vin[i].prevout);
        if (coin == coins.end() || coin->second.IsSpent() || !IsMine(coin->second.out.scriptPubKey)) continue;
        if (!tx.vin[i].scriptWitness.IsNull()) continue;
        if (sighash != SIGHASH_ALL && sighash != SIGHASH_DEFAULT) {
            input_errors[i] = Untranslated("Vault inputs only sign with SIGHASH_ALL");
            continue;
        }
        std::vector<std::vector<unsigned char>> witness;
        std::string error;
        if (SignInput(tx, i, coin->second.out, witness, error)) {
            tx.vin[i].scriptWitness.stack = std::move(witness);
            input_errors.erase(i);
        } else {
            input_errors[i] = Untranslated("Unable to sign vault input: " + error);
        }
    }
    if (!input_errors.empty()) return false;
    for (const auto& in : tx.vin) {
        if (in.scriptSig.empty() && in.scriptWitness.IsNull()) return false;
    }
    return true;
}

std::optional<common::PSBTError> VaultScriptPubKeyMan::FillPSBT(PartiallySignedTransaction& psbt, const PrecomputedTransactionData& txdata, std::optional<int> sighash_type, bool sign, bool bip32derivs, int* n_signed, bool finalize) const
{
    if (n_signed) *n_signed = 0;
    if (!psbt.tx) return std::nullopt;
    CMutableTransaction tx = *psbt.tx;
    for (unsigned int i = 0; i < tx.vin.size(); ++i) {
        PSBTInput& input = psbt.inputs.at(i);
        if (PSBTInputSigned(input)) continue;
        CTxOut prev;
        if (!input.witness_utxo.IsNull()) prev = input.witness_utxo;
        else if (input.non_witness_utxo && tx.vin[i].prevout.n < input.non_witness_utxo->vout.size()) prev = input.non_witness_utxo->vout[tx.vin[i].prevout.n];
        else continue;
        if (!IsMine(prev.scriptPubKey)) continue;
        // The offline signer needs the amount: always carry the witness UTXO.
        input.witness_utxo = prev;
        if (!sign) continue;
        if (sighash_type && *sighash_type != SIGHASH_ALL && *sighash_type != SIGHASH_DEFAULT) return common::PSBTError::SIGHASH_MISMATCH;
        std::vector<std::vector<unsigned char>> witness;
        std::string error;
        if (!SignInput(tx, i, prev, witness, error)) continue;  // locked or watch only: leave it for the signer
        input.final_script_witness.stack = std::move(witness);
        input.partial_sigs.clear();
        if (n_signed) ++*n_signed;
    }
    return std::nullopt;
}

VaultScriptPubKeyMan::MessagingKeys::~MessagingKeys()
{
    if (!sig_sec.empty()) memory_cleanse(sig_sec.data(), sig_sec.size());
    if (!kem_sec.empty()) memory_cleanse(kem_sec.data(), kem_sec.size());
    if (!store_key.empty()) memory_cleanse(store_key.data(), store_key.size());
}

bool VaultScriptPubKeyMan::GetMessagingKeys(MessagingKeys& out, std::string& error) const
{
    LOCK(cs_vault);
    std::vector<unsigned char> seed;
    if (!GetSeed(seed)) { error = m_meta.watch_only ? "watch only vault wallet has no messaging keys" : "Unlock the wallet first"; return false; }
    bool ok = DeriveKey(seed, /*internal=*/false, 0, out.sig_pub, out.sig_sec);
    unsigned char kem_seed[64];
    static const char* const KEM_TAG_A = "THC msg kem v1 a";
    static const char* const KEM_TAG_B = "THC msg kem v1 b";
    static const char* const STORE_TAG = "THC msg store v1";
    CSHA256().Write(reinterpret_cast<const unsigned char*>(KEM_TAG_A), strlen(KEM_TAG_A)).Write(seed.data(), seed.size()).Finalize(kem_seed);
    CSHA256().Write(reinterpret_cast<const unsigned char*>(KEM_TAG_B), strlen(KEM_TAG_B)).Write(seed.data(), seed.size()).Finalize(kem_seed + 32);
    ok = ok && mlkem768::KeyFromSeed(std::span<const unsigned char>(kem_seed, 64), out.kem_pub, out.kem_sec);
    out.store_key.resize(32);
    CSHA256().Write(reinterpret_cast<const unsigned char*>(STORE_TAG), strlen(STORE_TAG)).Write(seed.data(), seed.size()).Finalize(out.store_key.data());
    memory_cleanse(kem_seed, sizeof(kem_seed));
    memory_cleanse(seed.data(), seed.size());
    if (!ok) { error = "key derivation failed"; return false; }
    CSHA256().Write(out.sig_pub.data(), out.sig_pub.size()).Finalize(out.program.begin());
    return true;
}

bool VaultScriptPubKeyMan::SignWithProgram(const uint256& program, const char* ctx, std::span<const unsigned char> msg,
                                           std::vector<unsigned char>& pub, std::vector<unsigned char>& sig, std::string& error) const
{
    LOCK(cs_vault);
    auto it = m_scripts.find(VaultScript(program));
    if (it == m_scripts.end()) { error = "That vault address is not in this wallet"; return false; }
    std::vector<unsigned char> seed;
    if (!GetSeed(seed)) { error = m_meta.watch_only ? "watch only vault wallet: sign on the offline signing wallet" : "Unlock the wallet first"; return false; }
    std::vector<unsigned char> sk;
    const bool derived = DeriveKey(seed, it->second.internal, it->second.index, pub, sk);
    memory_cleanse(seed.data(), seed.size());
    if (!derived) { error = "key derivation failed"; return false; }
    const bool ok = mldsa44::SignWith(ctx, sk, msg, sig);
    memory_cleanse(sk.data(), sk.size());
    if (!ok) { error = "signing failed"; return false; }
    return true;
}

std::optional<CScript> VaultScriptPubKeyMan::FindVaultById(std::span<const unsigned char> id20) const
{
    if (id20.size() != 20) return std::nullopt;
    LOCK(cs_vault);
    for (const auto& [spk, va] : m_scripts) {
        // thc1z: OP_2 <32 byte program>, the identity is the first 20 program bytes.
        if (spk.size() == 34 && spk[0] == OP_2 && spk[1] == 32 && std::equal(id20.begin(), id20.end(), spk.begin() + 2)) return spk;
    }
    return std::nullopt;
}


// ---- Recovery records ----
// Output: OP_RETURN <"THCR" | version 1 | 12 byte nonce | ChaCha20-Poly1305 ciphertext>.
// Key: SHA256("THC recovery record key v1" || vault seed). No tag: a wallet tries to open every THCR record it sees,
// so records of one wallet cannot be linked to each other by anyone without the seed.
static const unsigned char RECOVERY_MAGIC[5] = {'T', 'H', 'C', 'R', 1};

bool VaultScriptPubKeyMan::IsRecoveryRecord(const CScript& spk)
{
    if (spk.size() < 2 || spk[0] != OP_RETURN) return false;
    CScript::const_iterator pc = spk.begin() + 1;
    opcodetype op;
    std::vector<unsigned char> data;
    if (!spk.GetOp(pc, op, data)) return false;
    return data.size() > sizeof(RECOVERY_MAGIC) + 12 + AEADChaCha20Poly1305::EXPANSION &&
           std::equal(RECOVERY_MAGIC, RECOVERY_MAGIC + sizeof(RECOVERY_MAGIC), data.begin());
}

static void RecoveryKey(const std::vector<unsigned char>& seed, unsigned char out[32])
{
    static const std::string ctx = "THC recovery record key v1";
    CSHA256().Write((const unsigned char*)ctx.data(), ctx.size()).Write(seed.data(), seed.size()).Finalize(out);
}

std::optional<CScript> VaultScriptPubKeyMan::SealRecoveryRecord(std::span<const unsigned char> plain) const
{
    std::vector<unsigned char> seed;
    {
        LOCK(cs_vault);
        if (!GetSeed(seed)) return std::nullopt;
    }
    unsigned char key[32];
    RecoveryKey(seed, key);
    memory_cleanse(seed.data(), seed.size());
    std::vector<unsigned char> data(RECOVERY_MAGIC, RECOVERY_MAGIC + sizeof(RECOVERY_MAGIC));
    data.resize(sizeof(RECOVERY_MAGIC) + 12 + plain.size() + AEADChaCha20Poly1305::EXPANSION);
    unsigned char* nonce = data.data() + sizeof(RECOVERY_MAGIC);
    GetStrongRandBytes(std::span<unsigned char>(nonce, 12));
    AEADChaCha20Poly1305 aead{std::as_bytes(std::span<const unsigned char>(key, 32))};
    aead.Encrypt(std::as_bytes(plain), std::as_bytes(std::span<const unsigned char>(RECOVERY_MAGIC, sizeof(RECOVERY_MAGIC))),
                 {ReadLE32(nonce), ReadLE64(nonce + 4)},
                 std::as_writable_bytes(std::span<unsigned char>(data.data() + sizeof(RECOVERY_MAGIC) + 12, plain.size() + AEADChaCha20Poly1305::EXPANSION)));
    memory_cleanse(key, sizeof(key));
    return CScript() << OP_RETURN << data;
}

std::optional<std::vector<unsigned char>> VaultScriptPubKeyMan::OpenRecoveryRecord(const CScript& spk)
{
    if (!IsRecoveryRecord(spk)) return std::nullopt;
    std::vector<unsigned char> seed;
    {
        LOCK(cs_vault);
        if (m_meta.watch_only) return std::nullopt;
        if (!GetSeed(seed)) {
            // Locked: try again after unlock (a restore rescans while unlocked, so this is rare).
            if (m_pending_records.size() < 10000) m_pending_records.push_back(spk);
            return std::nullopt;
        }
    }
    CScript::const_iterator pc = spk.begin() + 1;
    opcodetype op;
    std::vector<unsigned char> data;
    spk.GetOp(pc, op, data);
    unsigned char key[32];
    RecoveryKey(seed, key);
    memory_cleanse(seed.data(), seed.size());
    const unsigned char* nonce = data.data() + sizeof(RECOVERY_MAGIC);
    const size_t clen = data.size() - sizeof(RECOVERY_MAGIC) - 12;
    std::vector<unsigned char> plain(clen - AEADChaCha20Poly1305::EXPANSION);
    AEADChaCha20Poly1305 aead{std::as_bytes(std::span<const unsigned char>(key, 32))};
    const bool ok = aead.Decrypt(std::as_bytes(std::span<const unsigned char>(nonce + 12, clen)),
                                 std::as_bytes(std::span<const unsigned char>(RECOVERY_MAGIC, sizeof(RECOVERY_MAGIC))),
                                 {ReadLE32(nonce), ReadLE64(nonce + 4)}, std::as_writable_bytes(std::span{plain}));
    memory_cleanse(key, sizeof(key));
    if (!ok) return std::nullopt;   // someone else's record
    return plain;
}

std::vector<CScript> VaultScriptPubKeyMan::TakePendingRecords()
{
    LOCK(cs_vault);
    std::vector<CScript> out;
    out.swap(m_pending_records);
    return out;
}

} // namespace wallet
