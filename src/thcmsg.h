// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_THCMSG_H
#define BITCOIN_THCMSG_H

// THC wallet messaging. Messages are end to end encrypted with ML-KEM-768 (FIPS 203) and
// ChaCha20-Poly1305, signed inside the encryption by the sender's ML-DSA-44 (FIPS 204) vault key,
// and relayed for free by nodes. Nothing goes on chain. Spam is held off by:
//   1. proof of work on every envelope, scaled by size and lifetime, and raised when a node's pool fills up;
//   2. per peer rate limits and a ban score for invalid envelopes;
//   3. a hard cap on pool size and on messages waiting for any one recipient;
//   4. expiry (7 days for messages, 30 for key announcements).

#include <serialize.h>
#include <sync.h>
#include <uint256.h>
#include <util/fs.h>

#include <array>
#include <atomic>
#include <cstdint>
#include <functional>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <vector>

namespace thcmsg {

static constexpr uint8_t VERSION = 1;
enum Kind : uint8_t { MESSAGE = 1, KEY_ANNOUNCE = 2 };

static constexpr size_t TAG_SIZE = 8;
static constexpr size_t MAX_TEXT = 4000;                       //!< bytes of message text
static constexpr size_t MAX_ENVELOPE = 12000;                  //!< serialized bytes
static constexpr int64_t MAX_MESSAGE_TTL = 7 * 24 * 3600;
static constexpr int64_t MAX_KEY_TTL = 30 * 24 * 3600;
static constexpr int64_t CLOCK_SLACK = 2 * 3600;
static constexpr size_t MAX_POOL_BYTES = 64 * 1024 * 1024;
static constexpr size_t MAX_PER_RECIPIENT = 200;               //!< waiting messages per recipient tag
static constexpr size_t MAX_INV = 5000;                        //!< hashes per thcinv / thcget
static constexpr double PEER_RATE_PER_SEC = 0.5;               //!< 30 new envelopes a minute per peer
static constexpr double PEER_BURST = 60;

//! Network messages (also listed in protocol.h).
inline constexpr const char* NET_INV{"thcinv"};
inline constexpr const char* NET_GET{"thcget"};
inline constexpr const char* NET_MSG{"thcmsg"};

using Tag = std::array<unsigned char, TAG_SIZE>;

struct Envelope {
    uint8_t version{VERSION};
    uint8_t kind{MESSAGE};
    int64_t expiry{0};
    std::vector<unsigned char> body;
    uint64_t pow_nonce{0};

    SERIALIZE_METHODS(Envelope, obj) { READWRITE(obj.version, obj.kind, obj.expiry, obj.body, obj.pow_nonce); }

    uint256 GetHash() const;
    size_t Size() const;
};

//! Key announcement: binds an ML-KEM public key to a vault address (SHA256 of the ML-DSA key).
struct KeyAnnounce {
    std::vector<unsigned char> sig_pub;   //!< ML-DSA-44 public key (address = SHA256 of it)
    std::vector<unsigned char> kem_pub;   //!< ML-KEM-768 public key
    int64_t created{0};
    std::vector<unsigned char> sig;

    SERIALIZE_METHODS(KeyAnnounce, obj) { READWRITE(obj.sig_pub, obj.kem_pub, obj.created, obj.sig); }

    uint256 Program() const;
    uint256 SigningHash(int64_t expiry) const;
};

//! Decrypted contents of a message.
struct Letter {
    std::vector<unsigned char> sender_pub;   //!< ML-DSA-44 public key of the sender's vault address
    int64_t sent{0};
    std::string text;
    std::vector<unsigned char> sig;

    SERIALIZE_METHODS(Letter, obj) { READWRITE(obj.sender_pub, obj.sent, obj.text, obj.sig); }

    uint256 SenderProgram() const;
    uint256 SigningHash(const Tag& to) const;
};

Tag TagFor(const std::vector<unsigned char>& kem_pub);
//! A private inbox for one guarded vault: only wallets that were told the vault's channel secret can address it,
//! so strangers can never fill it.
Tag ChannelTag(std::span<const unsigned char> channel_secret, const std::vector<unsigned char>& kem_pub);

//! Work needed for an envelope: size times lifetime times network factor times the pool multiplier.
uint64_t RequiredWork(const Envelope& env, int64_t now, uint32_t multiplier);
bool CheckWork(const Envelope& env, int64_t now, uint32_t multiplier);
//! Search for a proof of work nonce on several threads. Returns false if cancelled.
bool Mine(Envelope& env, int64_t now, uint32_t multiplier, const std::atomic<bool>* cancel = nullptr);

//! Build a key announcement envelope (unsigned work; call Mine after).
Envelope MakeKeyEnvelope(const KeyAnnounce& ka, int64_t expiry);
std::optional<KeyAnnounce> ParseKeyEnvelope(const Envelope& env);
//! Encrypt a signed letter to a recipient's ML-KEM key. coins: 32 fresh random bytes.
bool Seal(const std::vector<unsigned char>& to_kem_pub, const Letter& letter, int64_t expiry, std::span<const unsigned char> coins, Envelope& out, const Tag* tag_override = nullptr);
//! Recipient tag of a message envelope.
std::optional<Tag> MessageTag(const Envelope& env);
//! Decrypt and check the sender's signature.
bool Open(const std::vector<unsigned char>& kem_sec, const Tag& my_tag, const Envelope& env, Letter& out, std::string& error);

enum class AcceptResult { ACCEPTED, DUPLICATE, INVALID, REJECTED };

class Pool
{
public:
    struct Info {
        size_t count{0}, keys{0}, bytes{0};
        uint32_t multiplier{1};
    };

    //! Check and store an envelope. INVALID means the sender broke the rules (penalize), REJECTED means
    //! a limit was hit (drop quietly). On ACCEPTED the relay callback fires.
    AcceptResult Accept(const Envelope& env, int64_t now, std::string& reason) EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    bool Have(const uint256& hash) const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    std::optional<Envelope> Get(const uint256& hash) const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    std::vector<uint256> Inventory(size_t max) const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    std::vector<std::pair<uint256, Envelope>> ForTag(const Tag& tag) const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    std::optional<std::pair<KeyAnnounce, int64_t>> KeyFor(const uint256& program) const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    Info GetInfo() const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    uint32_t Multiplier() const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    void Expire(int64_t now) EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);

    //! Token bucket per peer. Returns false when the peer sends faster than allowed.
    bool PeerAllow(int64_t peer, double now) EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    void PeerGone(int64_t peer) EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);

    void SetRelay(std::function<void(const uint256&)> fn) EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);

    //! Keep messages across restarts: written at shutdown, read back at start (expired ones are dropped).
    bool Save(const fs::path& path) const EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);
    size_t Load(const fs::path& path, int64_t now) EXCLUSIVE_LOCKS_REQUIRED(!m_mutex);

private:
    struct Entry {
        Envelope env;
        size_t size;
        std::optional<Tag> tag;
        std::optional<uint256> key_program;
        double score{0};   //!< proof of work per byte per day of lifetime; lowest is evicted first when full
    };
    mutable Mutex m_mutex;
    std::map<uint256, Entry> m_entries GUARDED_BY(m_mutex);
    std::multimap<int64_t, uint256> m_by_expiry GUARDED_BY(m_mutex);
    std::multimap<double, uint256> m_by_score GUARDED_BY(m_mutex);
    std::map<Tag, std::set<uint256>> m_by_tag GUARDED_BY(m_mutex);
    std::map<uint256, uint256> m_keys GUARDED_BY(m_mutex);   //!< program -> envelope hash
    size_t m_bytes GUARDED_BY(m_mutex){0};
    std::map<int64_t, std::pair<double, double>> m_buckets GUARDED_BY(m_mutex);   //!< peer -> (tokens, last time)
    std::function<void(const uint256&)> m_relay GUARDED_BY(m_mutex);

    uint32_t MultiplierLocked() const EXCLUSIVE_LOCKS_REQUIRED(m_mutex);
    void RemoveLocked(const uint256& hash) EXCLUSIVE_LOCKS_REQUIRED(m_mutex);
};

//! The node wide pool (shared by the P2P layer and the wallet in the same process).
Pool& GetPool();

} // namespace thcmsg

#endif // BITCOIN_THCMSG_H
