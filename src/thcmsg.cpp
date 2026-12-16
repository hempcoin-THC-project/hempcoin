// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <thcmsg.h>

#include <arith_uint256.h>
#include <cmath>
#include <chainparams.h>
#include <crypto/chacha20poly1305.h>
#include <crypto/common.h>
#include <crypto/mldsa.h>
#include <crypto/mlkem.h>
#include <crypto/sha256.h>
#include <hash.h>
#include <streams.h>
#include <support/cleanse.h>
#include <util/fs_helpers.h>

#include <algorithm>
#include <cstring>
#include <thread>

namespace thcmsg {

namespace {
const char* const LETTER_CTX = "THC msg v1";
const char* const KEY_CTX = "THC msg key v1";
const char* const TAG_DOMAIN = "THC msg tag v1";
const char* const AEAD_DOMAIN = "THC msg aead v1";
const char* const LETTER_DOMAIN = "THC msg letter v1";
const char* const KEY_DOMAIN = "THC msg keyann v1";
constexpr size_t PAD = 512;

void WriteStr(CSHA256& h, const char* s) { h.Write(reinterpret_cast<const unsigned char*>(s), std::strlen(s)); }
void WriteI64(CSHA256& h, int64_t v)
{
    unsigned char b[8];
    WriteLE64(b, static_cast<uint64_t>(v));
    h.Write(b, 8);
}
uint256 Sha(std::span<const unsigned char> a)
{
    uint256 out;
    CSHA256().Write(a.data(), a.size()).Finalize(out.begin());
    return out;
}

uint64_t WorkPerByte()
{
    return Params().GetChainType() == ChainType::REGTEST ? 1 : 300;
}

std::vector<unsigned char> Aad(const Envelope& env, const Tag& tag)
{
    std::vector<unsigned char> aad{env.version, env.kind};
    unsigned char e[8];
    WriteLE64(e, static_cast<uint64_t>(env.expiry));
    aad.insert(aad.end(), e, e + 8);
    aad.insert(aad.end(), tag.begin(), tag.end());
    return aad;
}

std::span<const std::byte> B(std::span<const unsigned char> s) { return std::as_bytes(s); }
} // namespace

uint256 Envelope::GetHash() const
{
    HashWriter w{};
    w << *this;
    return w.GetHash();
}

size_t Envelope::Size() const
{
    return GetSerializeSize(*this);
}

uint256 KeyAnnounce::Program() const { return Sha(sig_pub); }

uint256 KeyAnnounce::SigningHash(int64_t expiry) const
{
    CSHA256 h;
    WriteStr(h, KEY_DOMAIN);
    h.Write(sig_pub.data(), sig_pub.size()).Write(kem_pub.data(), kem_pub.size());
    WriteI64(h, created);
    WriteI64(h, expiry);
    uint256 out;
    h.Finalize(out.begin());
    return out;
}

uint256 Letter::SenderProgram() const { return Sha(sender_pub); }

uint256 Letter::SigningHash(const Tag& to) const
{
    CSHA256 h;
    WriteStr(h, LETTER_DOMAIN);
    h.Write(to.data(), to.size()).Write(sender_pub.data(), sender_pub.size());
    WriteI64(h, sent);
    uint256 th = Sha(std::span<const unsigned char>(reinterpret_cast<const unsigned char*>(text.data()), text.size()));
    h.Write(th.begin(), 32);
    uint256 out;
    h.Finalize(out.begin());
    return out;
}

Tag TagFor(const std::vector<unsigned char>& kem_pub)
{
    CSHA256 h;
    WriteStr(h, TAG_DOMAIN);
    h.Write(kem_pub.data(), kem_pub.size());
    unsigned char full[32];
    h.Finalize(full);
    Tag t;
    std::copy(full, full + TAG_SIZE, t.begin());
    return t;
}

uint64_t RequiredWork(const Envelope& env, int64_t now, uint32_t multiplier)
{
    const int64_t ttl = std::max<int64_t>(env.expiry - now, 3600);
    int64_t days = (ttl + 86399) / 86400;
    if (env.kind == KEY_ANNOUNCE) days = 2;   // flat: announcements last a month but are rare
    days = std::clamp<int64_t>(days, 1, 7);
    return (static_cast<uint64_t>(env.Size()) + 500) * WorkPerByte() * static_cast<uint64_t>(days) * std::max<uint32_t>(multiplier, 1);
}

static bool MeetsTarget(const uint256& hash, uint64_t work)
{
    const arith_uint256 target = (~arith_uint256(0)) / arith_uint256(work);
    return UintToArith256(hash) <= target;
}

bool CheckWork(const Envelope& env, int64_t now, uint32_t multiplier)
{
    return MeetsTarget(env.GetHash(), RequiredWork(env, now, multiplier));
}

bool Mine(Envelope& env, int64_t now, uint32_t multiplier, const std::atomic<bool>* cancel)
{
    const uint64_t work = RequiredWork(env, now, multiplier);
    const arith_uint256 target = (~arith_uint256(0)) / arith_uint256(work);
    // Everything but the trailing 8 byte nonce is fixed, so hash that prefix once.
    DataStream ss;
    env.pow_nonce = 0;
    ss << env;
    const size_t prefix_len = ss.size() - 8;
    CSHA256 base;
    base.Write(UCharCast(ss.data()), prefix_len);

    const unsigned threads = std::clamp<unsigned>(std::thread::hardware_concurrency(), 1, 8);
    std::atomic<bool> found{false};
    std::atomic<uint64_t> result{0};
    std::vector<std::thread> pool;
    for (unsigned t = 0; t < threads; ++t) {
        pool.emplace_back([&, t] {
            unsigned char nb[8], h1[32], h2[32];
            for (uint64_t n = t; !found.load(std::memory_order_relaxed); n += threads) {
                if ((n & 0xfff) < threads && cancel && cancel->load()) return;
                WriteLE64(nb, n);
                CSHA256 c = base;
                c.Write(nb, 8).Finalize(h1);
                CSHA256().Write(h1, 32).Finalize(h2);
                uint256 h{std::span<const unsigned char>(h2, 32)};
                if (UintToArith256(h) <= target) {
                    if (!found.exchange(true)) result = n;
                    return;
                }
            }
        });
    }
    for (auto& th : pool) th.join();
    if (!found) return false;
    env.pow_nonce = result;
    return true;
}

Envelope MakeKeyEnvelope(const KeyAnnounce& ka, int64_t expiry)
{
    Envelope env;
    env.kind = KEY_ANNOUNCE;
    env.expiry = expiry;
    DataStream ss;
    ss << ka;
    env.body.assign(UCharCast(ss.data()), UCharCast(ss.data()) + ss.size());
    return env;
}

std::optional<KeyAnnounce> ParseKeyEnvelope(const Envelope& env)
{
    if (env.kind != KEY_ANNOUNCE) return std::nullopt;
    try {
        DataStream ss{std::as_bytes(std::span{env.body})};
        KeyAnnounce ka;
        ss >> ka;
        if (!ss.empty()) return std::nullopt;
        if (ka.sig_pub.size() != mldsa44::PUBKEY_SIZE || ka.kem_pub.size() != mlkem768::PUBKEY_SIZE || ka.sig.size() != mldsa44::SIG_SIZE) return std::nullopt;
        const uint256 h = ka.SigningHash(env.expiry);
        if (!mldsa44::VerifyWith(KEY_CTX, ka.sig, std::span<const unsigned char>(h.begin(), 32), ka.sig_pub)) return std::nullopt;
        return ka;
    } catch (const std::exception&) {
        return std::nullopt;
    }
}

Tag ChannelTag(std::span<const unsigned char> channel_secret, const std::vector<unsigned char>& kem_pub)
{
    CSHA256 h;
    WriteStr(h, "THC vault channel v1");
    h.Write(channel_secret.data(), channel_secret.size());
    h.Write(kem_pub.data(), kem_pub.size());
    unsigned char full[32];
    h.Finalize(full);
    Tag t;
    std::copy(full, full + TAG_SIZE, t.begin());
    return t;
}

bool Seal(const std::vector<unsigned char>& to_kem_pub, const Letter& letter, int64_t expiry, std::span<const unsigned char> coins, Envelope& out, const Tag* tag_override)
{
    std::vector<unsigned char> ct, ss;
    if (!mlkem768::Encaps(to_kem_pub, coins, ct, ss)) return false;
    const Tag tag = tag_override ? *tag_override : TagFor(to_kem_pub);
    out = Envelope{};
    out.kind = MESSAGE;
    out.expiry = expiry;

    DataStream ps;
    ps << letter;
    std::vector<unsigned char> plain(UCharCast(ps.data()), UCharCast(ps.data()) + ps.size());
    plain.resize((plain.size() + PAD - 1) / PAD * PAD, 0);   // hide the exact length

    unsigned char key[32];
    CSHA256 kh;
    WriteStr(kh, AEAD_DOMAIN);
    kh.Write(ss.data(), ss.size()).Write(ct.data(), ct.size()).Finalize(key);
    AEADChaCha20Poly1305 aead{std::as_bytes(std::span{key})};
    std::vector<unsigned char> cipher(plain.size() + AEADChaCha20Poly1305::EXPANSION);
    const auto aad = Aad(out, tag);
    aead.Encrypt(B(plain), B(aad), {0, 0}, std::as_writable_bytes(std::span{cipher}));
    memory_cleanse(key, sizeof(key));
    memory_cleanse(ss.data(), ss.size());
    memory_cleanse(plain.data(), plain.size());

    out.body.reserve(TAG_SIZE + ct.size() + cipher.size());
    out.body.insert(out.body.end(), tag.begin(), tag.end());
    out.body.insert(out.body.end(), ct.begin(), ct.end());
    out.body.insert(out.body.end(), cipher.begin(), cipher.end());
    return true;
}

std::optional<Tag> MessageTag(const Envelope& env)
{
    if (env.kind != MESSAGE || env.body.size() < TAG_SIZE + mlkem768::CIPHERTEXT_SIZE + AEADChaCha20Poly1305::EXPANSION + PAD) return std::nullopt;
    if ((env.body.size() - TAG_SIZE - mlkem768::CIPHERTEXT_SIZE - AEADChaCha20Poly1305::EXPANSION) % PAD != 0) return std::nullopt;
    Tag t;
    std::copy(env.body.begin(), env.body.begin() + TAG_SIZE, t.begin());
    return t;
}

bool Open(const std::vector<unsigned char>& kem_sec, const Tag& my_tag, const Envelope& env, Letter& out, std::string& error)
{
    auto tag = MessageTag(env);
    if (!tag || *tag != my_tag) { error = "not addressed to this wallet"; return false; }
    std::span<const unsigned char> body(env.body);
    auto ct = body.subspan(TAG_SIZE, mlkem768::CIPHERTEXT_SIZE);
    auto cipher = body.subspan(TAG_SIZE + mlkem768::CIPHERTEXT_SIZE);
    std::vector<unsigned char> ss;
    if (!mlkem768::Decaps(kem_sec, ct, ss)) { error = "decapsulation failed"; return false; }
    unsigned char key[32];
    CSHA256 kh;
    WriteStr(kh, AEAD_DOMAIN);
    kh.Write(ss.data(), ss.size()).Write(ct.data(), ct.size()).Finalize(key);
    memory_cleanse(ss.data(), ss.size());
    AEADChaCha20Poly1305 aead{std::as_bytes(std::span{key})};
    std::vector<unsigned char> plain(cipher.size() - AEADChaCha20Poly1305::EXPANSION);
    const auto aad = Aad(env, *tag);
    const bool ok = aead.Decrypt(B(cipher), B(aad), {0, 0}, std::as_writable_bytes(std::span{plain}));
    memory_cleanse(key, sizeof(key));
    if (!ok) { error = "could not decrypt"; return false; }
    try {
        DataStream ps{std::as_bytes(std::span{plain})};
        ps >> out;
    } catch (const std::exception&) {
        error = "bad message format";
        return false;
    }
    memory_cleanse(plain.data(), plain.size());
    if (out.sender_pub.size() != mldsa44::PUBKEY_SIZE || out.sig.size() != mldsa44::SIG_SIZE || out.text.size() > MAX_TEXT) { error = "bad message format"; return false; }
    const uint256 h = out.SigningHash(my_tag);
    if (!mldsa44::VerifyWith(LETTER_CTX, out.sig, std::span<const unsigned char>(h.begin(), 32), out.sender_pub)) { error = "sender signature does not match"; return false; }
    return true;
}

// Pool ---------------------------------------------------------------------

uint32_t Pool::MultiplierLocked() const
{
    const double use = static_cast<double>(m_bytes) / MAX_POOL_BYTES;
    if (use < 0.5) return 1;
    if (use < 0.75) return 2;
    if (use < 0.9) return 4;
    return 8;
}

void Pool::RemoveLocked(const uint256& hash)
{
    auto it = m_entries.find(hash);
    if (it == m_entries.end()) return;
    if (it->second.tag) {
        auto t = m_by_tag.find(*it->second.tag);
        if (t != m_by_tag.end()) {
            t->second.erase(hash);
            if (t->second.empty()) m_by_tag.erase(t);
        }
    }
    if (it->second.key_program) {
        auto k = m_keys.find(*it->second.key_program);
        if (k != m_keys.end() && k->second == hash) m_keys.erase(k);
    }
    auto range = m_by_expiry.equal_range(it->second.env.expiry);
    for (auto e = range.first; e != range.second; ++e) {
        if (e->second == hash) { m_by_expiry.erase(e); break; }
    }
    for (auto [b, e] = m_by_score.equal_range(it->second.score); b != e; ++b) {
        if (b->second == hash) { m_by_score.erase(b); break; }
    }
    m_bytes -= it->second.size;
    m_entries.erase(it);
}

AcceptResult Pool::Accept(const Envelope& env, int64_t now, std::string& reason)
{
    const size_t size = env.Size();
    if (env.version != VERSION) { reason = "unknown version"; return AcceptResult::REJECTED; }
    if (size > MAX_ENVELOPE) { reason = "too large"; return AcceptResult::INVALID; }
    if (env.kind != MESSAGE && env.kind != KEY_ANNOUNCE) { reason = "unknown kind"; return AcceptResult::INVALID; }
    if (env.expiry <= now) { reason = "expired"; return AcceptResult::REJECTED; }
    const int64_t max_ttl = env.kind == MESSAGE ? MAX_MESSAGE_TTL : MAX_KEY_TTL;
    if (env.expiry > now + max_ttl + CLOCK_SLACK) { reason = "expiry too far ahead"; return AcceptResult::REJECTED; } // time failures: a slow clock is not the relaying peer's fault

    const uint256 hash = env.GetHash();
    Entry entry{env, size, std::nullopt, std::nullopt};
    std::optional<KeyAnnounce> ka;
    if (env.kind == MESSAGE) {
        entry.tag = MessageTag(env);
        if (!entry.tag) { reason = "bad message body"; return AcceptResult::INVALID; }
    }

    std::function<void(const uint256&)> relay;
    {
        LOCK(m_mutex);
        if (m_entries.count(hash)) return AcceptResult::DUPLICATE;
        const uint32_t mult = MultiplierLocked();
        // Judge lifetime from two hours ahead so a sender whose clock runs ahead is not punished.
        const int64_t judged = now + CLOCK_SLACK;
        if (!MeetsTarget(hash, RequiredWork(env, judged, mult))) {
            if (mult > 1 && MeetsTarget(hash, RequiredWork(env, judged, 1))) { reason = "pool busy, needs more work"; return AcceptResult::REJECTED; }
            reason = "not enough proof of work";
            return AcceptResult::INVALID;
        }
    }
    if (env.kind == KEY_ANNOUNCE) {
        // Signature check outside the lock: it is the expensive part.
        ka = ParseKeyEnvelope(env);
        if (!ka) { reason = "bad key announcement"; return AcceptResult::INVALID; }
        if (ka->created > now + CLOCK_SLACK) { reason = "key from the future"; return AcceptResult::REJECTED; }
        entry.key_program = ka->Program();
    }
    // Score: work actually done per byte per day of lifetime. When the pool or one inbox is full, entries that
    // scored lower are evicted to make room; an envelope that can not beat them is refused. A flood therefore has
    // to keep outbidding real senders instead of filling the pool once and blocking it until expiry.
    {
        const arith_uint256 achieved = (~arith_uint256(0)) / (UintToArith256(hash) + 1);
        const double days = std::max<double>(1.0, std::ceil(static_cast<double>(env.expiry - now) / 86400.0));
        entry.score = achieved.getdouble() / (static_cast<double>(size) + 500.0) / days;
    }
    {
        LOCK(m_mutex);
        if (m_entries.count(hash)) return AcceptResult::DUPLICATE;
        if (m_bytes + size > MAX_POOL_BYTES) {
            std::vector<uint256> victims;
            size_t freed{0};
            for (auto it = m_by_score.begin(); it != m_by_score.end() && m_bytes - freed + size > MAX_POOL_BYTES; ++it) {
                if (it->first >= entry.score) break;
                victims.push_back(it->second);
                freed += m_entries.at(it->second).size;
            }
            if (m_bytes - freed + size > MAX_POOL_BYTES) { reason = "pool full"; return AcceptResult::REJECTED; }
            for (const auto& v : victims) RemoveLocked(v);
        }
        if (entry.tag) {
            auto t = m_by_tag.find(*entry.tag);
            if (t != m_by_tag.end() && t->second.size() >= MAX_PER_RECIPIENT) {
                const uint256* lowest{nullptr};
                double lowest_score{0};
                for (const auto& h : t->second) {
                    const double sc = m_entries.at(h).score;
                    if (!lowest || sc < lowest_score) { lowest = &h; lowest_score = sc; }
                }
                if (!lowest || lowest_score >= entry.score) { reason = "recipient inbox full"; return AcceptResult::REJECTED; }
                const uint256 victim = *lowest;
                RemoveLocked(victim);
            }
        }
        if (entry.key_program) {
            auto k = m_keys.find(*entry.key_program);
            if (k != m_keys.end()) {
                auto old = ParseKeyEnvelope(m_entries.at(k->second).env);
                if (old && old->created >= ka->created) { reason = "older key announcement"; return AcceptResult::REJECTED; }
                RemoveLocked(k->second);
            }
            m_keys[*entry.key_program] = hash;
        }
        if (entry.tag) m_by_tag[*entry.tag].insert(hash);
        m_by_expiry.emplace(env.expiry, hash);
        m_by_score.emplace(entry.score, hash);
        m_bytes += size;
        m_entries.emplace(hash, std::move(entry));
        relay = m_relay;
    }
    if (relay) relay(hash);
    return AcceptResult::ACCEPTED;
}

bool Pool::Have(const uint256& hash) const
{
    LOCK(m_mutex);
    return m_entries.count(hash) > 0;
}

std::optional<Envelope> Pool::Get(const uint256& hash) const
{
    LOCK(m_mutex);
    auto it = m_entries.find(hash);
    if (it == m_entries.end()) return std::nullopt;
    return it->second.env;
}

std::vector<uint256> Pool::Inventory(size_t max) const
{
    LOCK(m_mutex);
    std::vector<uint256> out;
    // Newest expiry first: those matter most to a peer that just connected.
    for (auto it = m_by_expiry.rbegin(); it != m_by_expiry.rend() && out.size() < max; ++it) out.push_back(it->second);
    return out;
}

std::vector<std::pair<uint256, Envelope>> Pool::ForTag(const Tag& tag) const
{
    LOCK(m_mutex);
    std::vector<std::pair<uint256, Envelope>> out;
    auto t = m_by_tag.find(tag);
    if (t == m_by_tag.end()) return out;
    for (const auto& h : t->second) out.emplace_back(h, m_entries.at(h).env);
    return out;
}

std::optional<std::pair<KeyAnnounce, int64_t>> Pool::KeyFor(const uint256& program) const
{
    Envelope env;
    {
        LOCK(m_mutex);
        auto k = m_keys.find(program);
        if (k == m_keys.end()) return std::nullopt;
        env = m_entries.at(k->second).env;
    }
    auto ka = ParseKeyEnvelope(env);
    if (!ka) return std::nullopt;
    return std::make_pair(*ka, env.expiry);
}

Pool::Info Pool::GetInfo() const
{
    LOCK(m_mutex);
    Info i;
    i.count = m_entries.size() - m_keys.size();
    i.keys = m_keys.size();
    i.bytes = m_bytes;
    i.multiplier = MultiplierLocked();
    return i;
}

uint32_t Pool::Multiplier() const
{
    LOCK(m_mutex);
    return MultiplierLocked();
}

void Pool::Expire(int64_t now)
{
    LOCK(m_mutex);
    while (!m_by_expiry.empty() && m_by_expiry.begin()->first <= now) RemoveLocked(m_by_expiry.begin()->second);
}

bool Pool::PeerAllow(int64_t peer, double now)
{
    LOCK(m_mutex);
    auto [it, fresh] = m_buckets.try_emplace(peer, PEER_BURST, now);
    auto& [tokens, last] = it->second;
    tokens = std::min(PEER_BURST, tokens + (now - last) * PEER_RATE_PER_SEC);
    last = now;
    if (tokens < 1.0) return false;
    tokens -= 1.0;
    return true;
}

void Pool::PeerGone(int64_t peer)
{
    LOCK(m_mutex);
    m_buckets.erase(peer);
}

void Pool::SetRelay(std::function<void(const uint256&)> fn)
{
    LOCK(m_mutex);
    m_relay = std::move(fn);
}

bool Pool::Save(const fs::path& path) const
{
    std::vector<Envelope> all;
    {
        LOCK(m_mutex);
        all.reserve(m_entries.size());
        // Key announcements first so the messages that follow can be checked against them on load.
        for (const auto& [h, e] : m_entries) if (e.key_program) all.push_back(e.env);
        for (const auto& [h, e] : m_entries) if (!e.key_program) all.push_back(e.env);
    }
    const fs::path tmp = path + ".new";
    {
        AutoFile f{fsbridge::fopen(tmp, "wb")};
        if (f.IsNull()) return false;
        try {
            f << uint8_t{1} << all;
        } catch (const std::exception&) {
            return false;
        }
        if (f.fclose() != 0) return false;
    }
    return RenameOver(tmp, path);
}

size_t Pool::Load(const fs::path& path, int64_t now)
{
    AutoFile f{fsbridge::fopen(path, "rb")};
    if (f.IsNull()) return 0;
    std::vector<Envelope> all;
    try {
        uint8_t version;
        f >> version;
        if (version != 1) return 0;
        f >> all;
    } catch (const std::exception&) {
        return 0;
    }
    size_t n = 0;
    std::string reason;
    for (const auto& env : all) {
        if (Accept(env, now, reason) == AcceptResult::ACCEPTED) ++n;
    }
    return n;
}

Pool& GetPool()
{
    static Pool pool;
    return pool;
}

} // namespace thcmsg
