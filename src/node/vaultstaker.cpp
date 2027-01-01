// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.

#include <node/vaultstaker.h>

#include <algorithm>

#include <addresstype.h>
#include <chain.h>
#include <chainparams.h>
#include <common/args.h>
#include <consensus/merkle.h>
#include <crypto/mldsa.h>
#include <crypto/sha256.h>
#include <key_io.h>
#include <logging.h>
#include <node/miner.h>
#include <pos.h>
#include <pow.h>
#include <primitives/block.h>
#include <script/interpreter.h>
#include <support/cleanse.h>
#include <sync.h>
#include <txdb.h>
#include <txmempool.h>
#include <util/fs.h>
#include <util/strencodings.h>
#include <util/thread.h>
#include <util/time.h>
#include <validation.h>

#include <atomic>
#include <fstream>
#include <map>
#include <thread>

#include <set>

namespace node {
namespace {

struct StakeVault {
    std::vector<unsigned char> pubkey;
    std::vector<unsigned char> seckey;
    std::vector<unsigned char> program;
    CScript script;
    std::string address;
    bool cold{false};                       //!< cold staking vault: we hold only the stake key
    std::vector<unsigned char> spend_keyhash; //!< SHA256 of the spend key (cold vaults)
    ~StakeVault() { memory_cleanse(seckey.data(), seckey.size()); }
};

struct StakeCoin {
    COutPoint outpoint;
    Coin coin;
    size_t vault_index;
};

Mutex g_mutex;
std::vector<std::unique_ptr<StakeVault>> g_vaults GUARDED_BY(g_mutex);
VaultStakerStatus g_status GUARDED_BY(g_mutex);
std::thread g_thread;
std::atomic<bool> g_stop{false};
//! Set when vaults are added to a running staker, so it looks for their coins at once.
std::atomic<bool> g_rescan{false};
std::atomic<uint64_t> g_full_scans{0};   //!< full UTXO scans so far (status and tests)
std::atomic<bool> g_running{false};
ChainstateManager* g_chainman{nullptr};
std::function<size_t()> g_peer_counter;
Mutex g_peer_counter_mutex;
const CTxMemPool* g_mempool{nullptr};

bool MakeStakeVault(const std::vector<unsigned char>& entry, StakeVault& v)
{
    if (entry.size() != mldsa44::SEED_SIZE && entry.size() != mldsa44::SEED_SIZE + 32) return false;
    const std::vector<unsigned char> seed(entry.begin(), entry.begin() + mldsa44::SEED_SIZE);
    if (!mldsa44::KeyFromSeed(seed, v.pubkey, v.seckey)) return false;
    std::vector<unsigned char> keyhash(32);
    CSHA256().Write(v.pubkey.data(), v.pubkey.size()).Finalize(keyhash.data());
    if (entry.size() == mldsa44::SEED_SIZE) {
        v.program = keyhash;
        v.script = CScript() << OP_2 << v.program;
        v.address = EncodeDestination(WitnessUnknown{2, v.program});
    } else {
        v.cold = true;
        v.spend_keyhash.assign(entry.begin() + mldsa44::SEED_SIZE, entry.end());
        const unsigned char tag = THC_COLDSTAKE_TAG;
        v.program.assign(32, 0);
        CSHA256().Write(&tag, 1).Write(keyhash.data(), 32).Write(v.spend_keyhash.data(), 32).Finalize(v.program.data());
        v.script = CScript() << OP_5 << v.program;
        v.address = EncodeDestination(WitnessUnknown{5, v.program});
    }
    return true;
}

void SetError(const std::string& e)
{
    LOCK(g_mutex);
    g_status.last_error = e;
}

//! Scan the whole UTXO set for coins in our vaults. Used at start, after the vault list changes, after a reorg and
//! once a day as a check; between those the list follows each new block (UpdateFromBlocks), because a full scan
//! reads every coin on the chain (690,127 carried over addresses and more) and flushes the coin cache first.
std::vector<StakeCoin> ScanVaultCoins(ChainstateManager& chainman, const CBlockIndex*& scanned_tip)
{
    std::map<CScript, size_t> scripts;
    {
        LOCK(g_mutex);
        for (size_t i = 0; i < g_vaults.size(); ++i) scripts.emplace(g_vaults[i]->script, i);
    }
    std::vector<StakeCoin> out;
    if (scripts.empty()) return out;
    std::unique_ptr<CCoinsViewCursor> cursor;
    {
        LOCK(cs_main);
        Chainstate& cs = chainman.ActiveChainstate();
        cs.ForceFlushStateToDisk();
        cursor = cs.CoinsDB().Cursor();
        scanned_tip = chainman.ActiveChain().Tip();   // the cursor shows the coins as of this tip
    }
    if (!cursor) return out;
    for (; cursor->Valid(); cursor->Next()) {
        if (g_stop) break;
        COutPoint key;
        Coin coin;
        if (!cursor->GetKey(key) || !cursor->GetValue(coin)) continue;
        if (!coin.out.scriptPubKey.IsPayToQuantumVault() && !coin.out.scriptPubKey.IsPayToColdStakeVault()) continue;
        auto it = scripts.find(coin.out.scriptPubKey);
        if (it == scripts.end()) continue;
        out.push_back(StakeCoin{key, coin, it->second});
    }
    return out;
}

//! Bring the coin list from scanned_tip up to tip by reading the blocks in between: spent coins leave, new outputs
//! to our vaults join. Returns false when that is not possible (a reorg, or too far behind): then do a full scan.
bool UpdateFromBlocks(ChainstateManager& chainman, const CBlockIndex* tip, const CBlockIndex*& scanned_tip, std::vector<StakeCoin>& coins)
{
    if (!scanned_tip || !tip) return false;
    if (tip == scanned_tip) return true;
    if (tip->nHeight <= scanned_tip->nHeight || tip->nHeight - scanned_tip->nHeight > 500) return false;
    if (tip->GetAncestor(scanned_tip->nHeight) != scanned_tip) return false;   // reorg
    std::map<CScript, size_t> scripts;
    {
        LOCK(g_mutex);
        for (size_t i = 0; i < g_vaults.size(); ++i) scripts.emplace(g_vaults[i]->script, i);
    }
    std::vector<const CBlockIndex*> path;
    for (const CBlockIndex* p = tip; p != scanned_tip; p = p->pprev) path.push_back(p);
    std::map<COutPoint, StakeCoin> byOut;
    for (auto& c : coins) byOut.emplace(c.outpoint, std::move(c));
    for (auto it = path.rbegin(); it != path.rend(); ++it) {
        CBlock block;
        if (!chainman.m_blockman.ReadBlock(block, **it)) return false;
        for (const auto& tx : block.vtx) {
            if (!tx->IsCoinBase()) for (const auto& in : tx->vin) byOut.erase(in.prevout);
            for (uint32_t n = 0; n < tx->vout.size(); ++n) {
                const CTxOut& o = tx->vout[n];
                if (!o.scriptPubKey.IsPayToQuantumVault() && !o.scriptPubKey.IsPayToColdStakeVault()) continue;
                auto f = scripts.find(o.scriptPubKey);
                if (f == scripts.end()) continue;
                const COutPoint op{tx->GetHash(), n};
                byOut[op] = StakeCoin{op, Coin(o, (*it)->nHeight, tx->IsCoinBase(), tx->IsCoinStake()), f->second};
            }
        }
    }
    coins.clear();
    for (auto& [op, c] : byOut) coins.push_back(std::move(c));
    scanned_tip = tip;
    return true;
}

//! Build, sign and submit a vault staked block for a coin whose kernel already passed.
bool StakeBlock(ChainstateManager& chainman, const CBlockIndex* pindexPrev, const StakeCoin& sc, uint32_t nTime)
{
    const Consensus::Params& consensus = chainman.GetConsensus();
    std::vector<unsigned char> pubkey, seckey, program, spend_keyhash;
    CScript vault_script;
    bool cold{false};
    std::string address;
    {
        LOCK(g_mutex);
        if (sc.vault_index >= g_vaults.size()) return false;
        const StakeVault& v = *g_vaults[sc.vault_index];
        pubkey = v.pubkey;
        seckey = v.seckey;
        program = v.program;
        vault_script = v.script;
        cold = v.cold;
        spend_keyhash = v.spend_keyhash;
        address = v.address;
    }

    BlockAssembler::Options options;
    options.coinbase_output_script = vault_script;
    options.is_coinstake = true;
    options.proof_time = nTime;
    options.test_block_validity = false;
    // Time budget for filling the block. nTime is the current slot rounded down (slots are StakeTimestampMask + 1
    // seconds), so the block may be built until the end of the next slot. The old limit, FutureDrift(now) - 2, was only
    // now + 1 with the 3 second mask, and contracts stop nBytecodeTimeBuffer (6 unless scaled) before the limit, so no
    // contract transaction could ever go into a vault staked block. updateMinerParams scales that buffer to 1 second.
    updateMinerParams(pindexPrev->nHeight + 1, consensus);
    options.time_limit = (int64_t)nTime + 2 * (consensus.StakeTimestampMask(pindexPrev->nHeight + 1) + 1);
    std::unique_ptr<CBlockTemplate> tmpl = BlockAssembler(chainman.ActiveChainstate(), g_mempool, options).CreateNewBlock();
    if (!tmpl) {
        memory_cleanse(seckey.data(), seckey.size());
        SetError("could not create a block template");
        return false;
    }
    CBlock block = tmpl->block;
    if (block.hashPrevBlock != pindexPrev->GetBlockHash()) {
        memory_cleanse(seckey.data(), seckey.size());
        return false; // tip moved while building
    }

    // Coinstake: our vault coin in, the coin plus reward back to the same vault, contract refunds kept.
    CMutableTransaction cs(*block.vtx[1]);
    cs.vin.clear();
    cs.vin.emplace_back(sc.outpoint);
    if (cs.vout.size() < 2) cs.vout.resize(2);
    cs.vout[0].SetEmpty();
    const CAmount reward = GetBlockSubsidy(pindexPrev, consensus) + tmpl->nTotalFees;
    cs.vout[1].scriptPubKey = vault_script;
    cs.vout[1].nValue = sc.coin.out.nValue + reward;

    // Stake splitting. After a win the whole coin rests for the maturity period (500 blocks), so one huge coin
    // stakes only a few times a day and can't be spent for hours. Pay the coin back as several pieces of
    // about -stakesplittarget THC each (at most -stakesplitmax pieces per win), all to the same vault, so a win
    // only benches one piece. The chain sees the same total, the same vault and the same reward.
    {
        const CAmount target = gArgs.GetIntArg("-stakesplittarget", DEFAULT_STAKE_SPLIT_TARGET) * COIN;
        const int64_t max_pieces = std::clamp<int64_t>(gArgs.GetIntArg("-stakesplitmax", DEFAULT_STAKE_SPLIT_MAX), 1, 500);
        const CAmount total = cs.vout[1].nValue;
        // Never split a cold staking vault coin: its consensus rule needs vout[1] to hold at least the whole coin.
        if (!cold && target > 0 && total >= 2 * target) {
            const int64_t pieces = std::min<int64_t>(total / target, max_pieces);
            const CAmount each = total / pieces;
            cs.vout[1].nValue = total - each * (pieces - 1);
            for (int64_t i = 1; i < pieces; ++i) cs.vout.emplace_back(each, vault_script);
        }
    }

    // One signature per block: a thc1z vault coinstake needs no signature of its own once that rule is on; the block
    // signature below covers it. Cold staking vault coinstakes always carry their stake key signature.
    const bool one_sig = !cold && consensus.nThcOneSigHeight > 0 && pindexPrev->nHeight + 1 >= consensus.nThcOneSigHeight;
    if (!one_sig) {
        const uint256 sighash = SignatureHash(vault_script, cs, 0, SIGHASH_ALL, sc.coin.out.nValue, SigVersion::WITNESS_V0);
        std::vector<unsigned char> txsig;
        if (!mldsa44::Sign(seckey, sighash, txsig)) {
            memory_cleanse(seckey.data(), seckey.size());
            SetError("ML-DSA signing of the coinstake failed");
            return false;
        }
        if (cold) cs.vin[0].scriptWitness.stack = {txsig, pubkey, spend_keyhash, {0x01}};
        else cs.vin[0].scriptWitness.stack = {txsig, pubkey};
    }
    block.vtx[1] = MakeTransactionRef(std::move(cs));
    block.prevoutStake = sc.outpoint;
    block.nTime = nTime;
    RegenerateCommitments(block, chainman);

    // Quantum block signature over the header without its signature field.
    std::vector<unsigned char> blocksig;
    const uint256 header_hash = block.GetHashWithoutSign();
    const bool signed_ok = mldsa44::SignWith(mldsa44::BLOCK_CONTEXT, seckey, header_hash, blocksig);
    memory_cleanse(seckey.data(), seckey.size());
    if (!signed_ok) {
        SetError("ML-DSA block signing failed");
        return false;
    }
    std::vector<unsigned char> field;
    field.reserve(QUANTUM_COLD_BLOCK_SIG_SIZE);
    field.push_back(cold ? QUANTUM_COLD_BLOCK_SIG_MARKER : QUANTUM_BLOCK_SIG_MARKER);
    field.insert(field.end(), pubkey.begin(), pubkey.end());
    if (cold) field.insert(field.end(), spend_keyhash.begin(), spend_keyhash.end());
    field.insert(field.end(), blocksig.begin(), blocksig.end());
    block.vchBlockSigDlgt = std::move(field);

    auto shared = std::make_shared<const CBlock>(std::move(block));
    bool new_block{false};
    if (!chainman.ProcessNewBlock(shared, /*force_processing=*/true, /*min_pow_checked=*/true, &new_block) || !new_block) {
        SetError("block was not accepted");
        return false;
    }
    {
        // Stored is not the same as accepted: a block that fails the full checks while connecting is still
        // "processed". Count it only if it became our tip.
        LOCK(cs_main);
        const CBlockIndex* tip = chainman.ActiveChain().Tip();
        if (!tip || tip->GetBlockHash() != shared->GetHash()) {
            SetError("the network rules refused the block this vault made");
            return false;
        }
    }
    {
        LOCK(g_mutex);
        g_status.blocks_staked++;
        g_status.last_block_hash = shared->GetHash().GetHex();
        g_status.last_error.clear();
    }
    LogPrintf("VaultStaker: staked block %s at height %d from vault %s\n", shared->GetHash().GetHex(), pindexPrev->nHeight + 1, address);
    return true;
}

void ThreadVaultStaker()
{
    util::ThreadRename("vaultstaker");
    ChainstateManager& chainman = *g_chainman;
    std::vector<StakeCoin> coins;
    const CBlockIndex* scanned_tip = nullptr;   // the tip the coin list matches
    int last_scan_height = -1000;
    uint256 last_tip;
    uint32_t last_time = 0;
    bool force_scan = true;

    while (!g_stop) {
        for (int i = 0; i < 10 && !g_stop; ++i) UninterruptibleSleep(std::chrono::milliseconds{100});
        if (g_stop) break;
        if (chainman.IsInitialBlockDownload()) continue;
        if (!ThcHasPeersForBlockMaking()) {
            LOCK(g_mutex);
            g_status.last_error = "waiting for a peer: no blocks are staked without a network connection";
            continue;
        }

        const CBlockIndex* tip = WITH_LOCK(cs_main, return chainman.ActiveChain().Tip());
        if (!tip) continue;
        const int nHeight = tip->nHeight + 1;
        const Consensus::Params& consensus = chainman.GetConsensus();

        if (g_rescan.exchange(false)) force_scan = true;
        // Full scan at start, when the vaults change, after a reorg, and once a day (2,700 blocks) as a check.
        if (!force_scan && nHeight - last_scan_height < 2700 && !UpdateFromBlocks(chainman, tip, scanned_tip, coins)) force_scan = true;
        if (force_scan || nHeight - last_scan_height >= 2700) {
            coins = ScanVaultCoins(chainman, scanned_tip);
            last_scan_height = nHeight;
            force_scan = false;
            g_full_scans++;
        }

        const int maturity = consensus.CoinbaseMaturity(nHeight);
        int mature = 0;
        CAmount weight = 0;
        for (const auto& c : coins) {
            if (nHeight - (int)c.coin.nHeight >= maturity) { ++mature; weight += c.coin.out.nValue; }
        }
        {
            LOCK(g_mutex);
            g_status.coins = coins.size();
            g_status.mature_coins = mature;
            g_status.weight = weight;
        }
        if (mature == 0) continue;

        uint32_t nTime = TicksSinceEpoch<std::chrono::seconds>(NodeClock::now());
        nTime &= ~consensus.StakeTimestampMask(nHeight);
        if (nTime <= tip->GetBlockTime() || nTime <= tip->GetMedianTimePast()) continue;
        if (tip->GetBlockHash() == last_tip && nTime == last_time) continue;
        last_tip = tip->GetBlockHash();
        last_time = nTime;
        { LOCK(g_mutex); g_status.last_attempt_time = nTime; }

        CBlockHeader probe;
        probe.nTime = nTime;
        const unsigned int nBits = GetNextWorkRequired(tip, &probe, consensus, /*fProofOfStake=*/true);

        for (const auto& c : coins) {
            if (g_stop) break;
            if (nHeight - (int)c.coin.nHeight < maturity) continue;
            bool hit{false};
            {
                LOCK(cs_main);
                if (chainman.ActiveChain().Tip() != tip) break;
                hit = CheckKernel(const_cast<CBlockIndex*>(tip), nBits, nTime, c.outpoint, chainman.ActiveChainstate().CoinsTip(), chainman.ActiveChainstate());
            }
            if (!hit) continue;
            StakeBlock(chainman, tip, c, nTime);   // the new block updates the list when it connects
            break;
        }
    }
    g_running = false;
}

} // namespace

void SetThcPeerCounter(std::function<size_t()> counter)
{
    LOCK(g_peer_counter_mutex);
    g_peer_counter = std::move(counter);
}

bool ThcHasPeersForBlockMaking()
{
    if (Params().GetChainType() == ChainType::REGTEST && !gArgs.GetBoolArg("-thcstakeneedspeers", false)) return true;
    LOCK(g_peer_counter_mutex);
    return g_peer_counter && g_peer_counter() > 0;
}

bool StartVaultStaking(ChainstateManager& chainman, const CTxMemPool* mempool, const std::vector<std::vector<unsigned char>>& seeds, std::string& error)
{
    std::vector<std::unique_ptr<StakeVault>> fresh;
    for (const auto& seed : seeds) {
        auto v = std::make_unique<StakeVault>();
        if (!MakeStakeVault(seed, *v)) {
            error = "each entry must be a 32 byte seed, or a stake seed plus a 32 byte spend key hash";
            return false;
        }
        fresh.push_back(std::move(v));
    }
    {
        LOCK(g_mutex);
        // THC: a set keeps adding keys fast for wallets with thousands of vault addresses (was a compare against every key).
        std::set<CScript> have;
        for (const auto& h : g_vaults) have.insert(h->script);
        for (auto& v : fresh) {
            if (have.insert(v->script).second) {
                g_status.addresses.push_back(v->address);
                g_vaults.push_back(std::move(v));
            }
        }
        g_status.vaults = g_vaults.size();
        g_status.running = true;
    }
    g_rescan = true;
    if (!g_running.exchange(true)) {
        g_chainman = &chainman;
        g_mempool = mempool;
        g_stop = false;
        if (g_thread.joinable()) g_thread.join();
        g_thread = std::thread(&ThreadVaultStaker);
    }
    return true;
}

void StopVaultStaking()
{
    g_stop = true;
    if (g_thread.joinable()) g_thread.join();
    g_running = false;
    LOCK(g_mutex);
    g_vaults.clear(); // destructors wipe the secret keys
    g_status = VaultStakerStatus{};
}

VaultStakerStatus GetVaultStakerStatus()
{
    LOCK(g_mutex);
    VaultStakerStatus s = g_status;
    s.running = g_running;
    s.full_scans = g_full_scans;
    return s;
}

bool ParseVaultStakeEntry(const std::string& text, std::vector<unsigned char>& out)
{
    std::string t;
    for (char ch : text) if (!std::isspace((unsigned char)ch)) t.push_back(ch);
    const auto colon = t.find(':');
    const std::string seed_hex = t.substr(0, colon);
    if (seed_hex.size() != 64 || !IsHex(seed_hex)) return false;
    out = ParseHex(seed_hex);
    if (colon == std::string::npos) return true;
    const std::string hash_hex = t.substr(colon + 1);
    if (hash_hex.size() != 64 || !IsHex(hash_hex)) return false;
    const auto h = ParseHex(hash_hex);
    out.insert(out.end(), h.begin(), h.end());
    return true;
}

bool ReadVaultSeedFile(const std::string& path, std::vector<std::vector<unsigned char>>& seeds, std::string& error)
{
    std::ifstream f{fs::PathFromString(path)};
    if (!f.good()) {
        error = "cannot open vault seed file " + path;
        return false;
    }
    std::string line;
    while (std::getline(f, line)) {
        const auto hash = line.find('#');
        if (hash != std::string::npos) line.resize(hash);
        std::string t;
        for (char ch : line) if (!std::isspace((unsigned char)ch)) t.push_back(ch);
        if (t.empty()) continue;
        std::vector<unsigned char> entry;
        if (!ParseVaultStakeEntry(t, entry)) {
            error = "vault seed file lines must hold a 64 character hex seed, or seed:spend_key_hash for a cold staking vault";
            return false;
        }
        seeds.push_back(std::move(entry));
    }
    return true;
}

} // namespace node
