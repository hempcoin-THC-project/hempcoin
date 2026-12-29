// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_WALLET_VAULTSPKM_H
#define BITCOIN_WALLET_VAULTSPKM_H

#include <wallet/scriptpubkeyman.h>

#include <map>
#include <optional>
#include <string>
#include <vector>

namespace wallet {

/** One vault address the wallet knows: thc1z program = SHA256(ML-DSA-44 public key). */
struct VaultAddress {
    uint256 program;
    bool internal{false};
    uint32_t index{0};

    SERIALIZE_METHODS(VaultAddress, obj) { READWRITE(obj.program, obj.internal, obj.index); }
};

/** Stored state of the vault manager (one per wallet). */
struct VaultMeta {
    static constexpr int CURRENT_VERSION = 3;
    int version{CURRENT_VERSION};
    bool watch_only{false};
    bool crypted{false};
    std::vector<unsigned char> secret;   //!< 32 byte vault master seed, or its encrypted form
    uint32_t next_external{0};           //!< next unused receiving index
    uint32_t next_internal{0};           //!< next unused change index
    int64_t create_time{0};
    std::string origin;                  //!< "hd" (from the wallet HD key), "phrase" or "watch"
    std::vector<std::vector<unsigned char>> guarded;   //!< version 2: witness scripts of guarded vaults this wallet owns
    std::vector<uint256> hash_programs;   //!< version 3: thc1r hash vault programs derived so far (position = index)
    uint32_t next_hash{0};                //!< version 3: next unused hash vault index

    template <typename Stream>
    void Serialize(Stream& s) const
    {
        s << version << watch_only << crypted << secret << next_external << next_internal << create_time << origin;
        if (version >= 2) s << guarded;
        if (version >= 3) s << hash_programs << next_hash;
    }
    template <typename Stream>
    void Unserialize(Stream& s)
    {
        s >> version >> watch_only >> crypted >> secret >> next_external >> next_internal >> create_time >> origin;
        if (version >= 2) s >> guarded;
        // Build 21 and older keep the version number they read but write no hash vault fields, so a record that went
        // back to an older build can say 3 and end here. Hash vault programs are derived again from the seed.
        if (version >= 3) {
            if constexpr (requires { s.empty(); }) {
                if (s.empty()) { hash_programs.clear(); next_hash = 0; return; }
            }
            s >> hash_programs >> next_hash;
        }
    }
};

/**
 * THC vault manager. Owns post quantum thc1z vault addresses for the wallet.
 *
 * Every vault key comes from one 32 byte vault master seed:
 *   key seed(i) = SHA256("THC vault key v1" || master || internal (1 byte) || i as 4 bytes little endian)
 * and the ML-DSA-44 key pair is generated from that key seed (FIPS 204 KeyGen).
 *
 * For a normal wallet the master seed is derived from the wallet's own HD master key, so any wallet backup
 * (even one made before vaults existed) recovers every vault coin. It can also be shown as a 24 word phrase.
 *
 * ML-DSA has no public key derivation, so addresses are generated ahead (a pool) while the seed is readable,
 * and a locked wallet hands out pooled addresses. A watch only manager holds imported addresses and no seed,
 * for an exchange's online wallet that builds unsigned transactions (PSBT) for an offline signer.
 */
class VaultScriptPubKeyMan : public ScriptPubKeyMan
{
public:
    static constexpr uint32_t DEFAULT_LOOKAHEAD = 100;
    static uint256 ID();

    VaultScriptPubKeyMan(WalletStorage& storage, uint32_t lookahead = DEFAULT_LOOKAHEAD);

    //! Derive the vault master seed from a wallet HD master key (private key bytes and chain code).
    static std::vector<unsigned char> MasterFromHDKey(const CKey& key, const ChainCode& chaincode);
    //! Derive one vault key pair.
    static bool DeriveKey(std::span<const unsigned char> master, bool internal, uint32_t index, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey);
    //! Derive one hash vault (thc1r, SLH-DSA-SHA2-128s) key pair from the same master seed, so the 24 words cover it:
    //!   hash key seed(i) = SHA256("THC hash vault key v1" || master || i as 4 bytes little endian)
    static bool DeriveHashKey(std::span<const unsigned char> master, uint32_t index, std::vector<unsigned char>& pubkey, std::vector<unsigned char>& seckey);
    static constexpr uint32_t HASH_LOOKAHEAD = 5;   //!< hash vault addresses derived ahead (SLH-DSA key generation is slow)

    //! New manager with a seed. Encrypts it at once if the wallet is encrypted (wallet must be unlocked).
    bool SetupSeed(WalletBatch& batch, const std::vector<unsigned char>& master, const std::string& origin);
    //! New watch only manager (no seed).
    bool SetupWatchOnly(WalletBatch& batch);
    //! Loading from the database.
    void LoadMeta(const VaultMeta& meta);
    void LoadAddress(const VaultAddress& addr);
    //! After loading: tell the wallet which scripts are ours.
    void FinishLoad();

    //! Next unused vault address. Tops up the pool when the seed is readable.
    util::Result<CTxDestination> GetNewVaultDestination(bool internal);
    /** THC: the receiving vault address handed out most recently, if any. */
    std::optional<CScript> GetLastExternalScript() const;
    //! Addresses with index < count (derives them if needed and possible).
    util::Result<std::vector<VaultAddress>> ExportAddresses(bool internal, uint32_t count);
    //! Watch only import.
    bool ImportAddress(WalletBatch& batch, const VaultAddress& addr);
    //! Key seeds of the given vault scripts, for the vault staker (wallet must be unlocked).
    bool GetStakingSeeds(const std::set<CScript>& scripts, std::vector<std::vector<unsigned char>>& out) const;
    //! The master seed as 24 BIP39 words (wallet must be unlocked).
    util::Result<std::string> GetPhrase() const;
    static util::Result<std::vector<unsigned char>> PhraseToSeed(const std::string& phrase);
    static std::string SeedToPhrase(std::span<const unsigned char> seed);

    VaultMeta GetMeta() const;

    //! THC messaging identity: the ML-DSA key of receiving vault address 0, an ML-KEM-768 key and a
    //! storage key, all from the vault seed. Wallet must be unlocked.
    struct MessagingKeys {
        uint256 program;
        std::vector<unsigned char> sig_pub, sig_sec, kem_pub, kem_sec, store_key;
        ~MessagingKeys();
    };
    bool GetMessagingKeys(MessagingKeys& out, std::string& error) const;
    //! Guarded vaults (thc1y, owner plus approver, or guardians after a wait). Their coins count in the balance
    //! but normal coin selection leaves them out: they move only through an approved request.
    bool AddGuarded(WalletBatch& batch, const CScript& witness_script);
    bool IsGuarded(const CScript& script_pubkey) const;
    //! Hash vaults (thc1r) from the 24 words: maximum safety storage. Their coins count in the balance, normal
    //! coin selection leaves them out (spending one costs about twice a thc1z coin), and they do not stake.
    util::Result<CTxDestination> GetNewHashVaultDestination();
    bool IsHashVault(const CScript& script_pubkey) const;
    //! The wallet's own thc1z vault whose program starts with these 20 bytes (its contract identity), if any.
    std::optional<CScript> FindVaultById(std::span<const unsigned char> id20) const;
    //! Recovery records (build 22): small encrypted OP_RETURN outputs ("THCR") that let the 24 words alone bring
    //! back what cannot be derived from them, such as a guarded vault's script. Only this vault seed can open one.
    //! Seal needs the seed (wallet unlocked). Open returns the plaintext of a record that belongs to this seed; while
    //! the wallet is locked it queues THCR records for TakePendingRecords() after unlock.
    std::optional<CScript> SealRecoveryRecord(std::span<const unsigned char> plain) const;
    std::optional<std::vector<unsigned char>> OpenRecoveryRecord(const CScript& spk);
    std::vector<CScript> TakePendingRecords();
    static bool IsRecoveryRecord(const CScript& spk);
    //! Set by a restore from words: rescans then read every block (block filters leave out data outputs).
    bool m_recovery_scan{false};
    std::vector<CScript> GetGuardedScripts() const;
    //! Sign msg with the key of one of this wallet's vault addresses. Returns the public key too.
    bool SignWithProgram(const uint256& program, const char* ctx, std::span<const unsigned char> msg,
                         std::vector<unsigned char>& pub, std::vector<unsigned char>& sig, std::string& error) const;
    size_t PoolSize(bool internal) const;

    // ScriptPubKeyMan
    bool IsMine(const CScript& script) const override;
    bool CheckDecryptionKey(const CKeyingMaterial& master_key) override;
    bool Encrypt(const CKeyingMaterial& master_key, WalletBatch* batch) override;
    bool TopUp(unsigned int size = 0) override;
    std::vector<WalletDestination> MarkUnusedAddresses(const CScript& script) override;
    bool IsHDEnabled() const override { return true; }
    bool CanGetAddresses(bool internal = false) const override;
    bool HavePrivateKeys() const override;
    bool HaveCryptedKeys() const override;
    int64_t GetTimeFirstKey() const override;
    std::unique_ptr<SigningProvider> GetSolvingProvider(const CScript& script) const override;
    bool CanProvide(const CScript& script, SignatureData& sigdata) override;
    bool SignTransaction(CMutableTransaction& tx, const std::map<COutPoint, Coin>& coins, int sighash, std::map<int, bilingual_str>& input_errors) const override;
    std::optional<common::PSBTError> FillPSBT(PartiallySignedTransaction& psbt, const PrecomputedTransactionData& txdata, std::optional<int> sighash_type = std::nullopt, bool sign = true, bool bip32derivs = false, int* n_signed = nullptr, bool finalize = true) const override;
    uint256 GetID() const override { return ID(); }
    std::unordered_set<CScript, SaltedSipHasher> GetScriptPubKeys() const override;

    mutable RecursiveMutex cs_vault;

private:
    const uint32_t m_lookahead;
    VaultMeta m_meta GUARDED_BY(cs_vault);
    std::vector<unsigned char> m_plain_seed GUARDED_BY(cs_vault);  //!< only while the wallet is not encrypted
    std::map<CScript, VaultAddress> m_scripts GUARDED_BY(cs_vault);
    std::map<CScript, CScript> m_guarded GUARDED_BY(cs_vault);   //!< scriptPubKey -> witness script
    std::map<std::pair<bool, uint32_t>, CScript> m_by_index GUARDED_BY(cs_vault);
    std::map<CScript, uint32_t> m_hash GUARDED_BY(cs_vault);
    std::vector<CScript> m_pending_records GUARDED_BY(cs_vault);   //!< THCR records seen while locked     //!< hash vault scriptPubKey -> index
    uint32_t m_derived[2] GUARDED_BY(cs_vault){0, 0};           //!< addresses known per chain (external, internal)

    bool GetSeed(std::vector<unsigned char>& out) const EXCLUSIVE_LOCKS_REQUIRED(cs_vault);
    bool WriteMeta(WalletBatch& batch) const EXCLUSIVE_LOCKS_REQUIRED(cs_vault);
    void AddKnown(const VaultAddress& addr) EXCLUSIVE_LOCKS_REQUIRED(cs_vault);
    bool TopUpLocked(std::set<CScript>& new_spks, uint32_t lookahead = 0) EXCLUSIVE_LOCKS_REQUIRED(cs_vault);
    bool SignInput(CMutableTransaction& tx, unsigned int n, const CTxOut& prev, std::vector<std::vector<unsigned char>>& witness, std::string& error) const;
};

} // namespace wallet

#endif // BITCOIN_WALLET_VAULTSPKM_H
