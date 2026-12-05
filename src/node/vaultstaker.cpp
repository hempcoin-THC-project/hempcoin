// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license.

#include <node/vaultstaker.h>

#include <addresstype.h>
#include <chain.h>
#include <chainparams.h>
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

namespace node {
namespace {

struct StakeVault {
    std::vector<unsigned char> pubkey;
    std::vector<unsigned char> seckey;
    std::vector<unsigned char> program;
    CScript script;
    std::string address;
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
std::atomic<bool> g_running{false};
ChainstateManager* g_chainman{nullptr};
const CTxMemPool* g_mempool{nullptr};

bool MakeStakeVault(const std::vector<unsigned char>& seed, StakeVault& v)
{
    if (seed.size() != mldsa44::SEED_SIZE) return false;
    if (!mldsa44::KeyFromSeed(seed, v.pubkey, v.seckey)) return false;
    v.program.assign(32, 0);
    CSHA256().Write(v.pubkey.data(), v.pubkey.size()).Finalize(v.program.data());
    v.script = CScript() << OP_2 << v.program;
    v.address = EncodeDestination(WitnessUnknown{2, v.program});
    return true;
}

void SetError(const std::string& e)
{
    LOCK(g_mutex);
    g_status.last_error = e;
}

//! Scan the UTXO set for coins in our vaults.
std::vector<StakeCoin> ScanVaultCoins(ChainstateManager& chainman)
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
    }
    if (!cursor) return out;
    for (; cursor->Valid(); cursor->Next()) {
        if (g_stop) break;
        COutPoint key;
        Coin coin;
        if (!cursor->GetKey(key) || !cursor->GetValue(coin)) continue;
        if (!coin.out.scriptPubKey.IsPayToQuantumVault()) continue;
        auto it = scripts.find(coin.out.scriptPubKey);
        if (it == scripts.end()) continue;
        out.push_back(StakeCoin{key, coin, it->second});
    }
    return out;
}

//! Build, sign and submit a vault staked block for a coin whose kernel already passed.
bool StakeBlock(ChainstateManager& chainman, const CBlockIndex* pindexPrev, const StakeCoin& sc, uint32_t nTime)
{
    const Consensus::Params& consensus = chainman.GetConsensus();
    std::vector<unsigned char> pubkey, seckey, program;
    CScript vault_script;
    {
        LOCK(g_mutex);
        if (sc.vault_index >= g_vaults.size()) return false;
        const StakeVault& v = *g_vaults[sc.vault_index];
        pubkey = v.pubkey;
        seckey = v.seckey;
        program = v.program;
        vault_script = v.script;
    }

    BlockAssembler::Options options;
    options.coinbase_output_script = vault_script;
    options.is_coinstake = true;
    options.proof_time = nTime;
    options.test_block_validity = false;
    options.time_limit = FutureDrift(TicksSinceEpoch<std::chrono::seconds>(NodeClock::now()), pindexPrev->nHeight + 1, consensus) - 2;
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

    const CScript script_code = CScript() << OP_2 << program;
    const uint256 sighash = SignatureHash(script_code, cs, 0, SIGHASH_ALL, sc.coin.out.nValue, SigVersion::WITNESS_V0);
    std::vector<unsigned char> txsig;
    if (!mldsa44::Sign(seckey, sighash, txsig)) {
        memory_cleanse(seckey.data(), seckey.size());
        SetError("ML-DSA signing of the coinstake failed");
        return false;
    }
    cs.vin[0].scriptWitness.stack = {txsig, pubkey};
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
    field.reserve(QUANTUM_BLOCK_SIG_SIZE);
    field.push_back(QUANTUM_BLOCK_SIG_MARKER);
    field.insert(field.end(), pubkey.begin(), pubkey.end());
    field.insert(field.end(), blocksig.begin(), blocksig.end());
    block.vchBlockSigDlgt = std::move(field);

    auto shared = std::make_shared<const CBlock>(std::move(block));
    bool new_block{false};
    if (!chainman.ProcessNewBlock(shared, /*force_processing=*/true, /*min_pow_checked=*/true, &new_block) || !new_block) {
        SetError("block was not accepted");
        return false;
    }
    {
        LOCK(g_mutex);
        g_status.blocks_staked++;
        g_status.last_block_hash = shared->GetHash().GetHex();
        g_status.last_error.clear();
    }
    LogPrintf("VaultStaker: staked block %s at height %d from vault %s\n", shared->GetHash().GetHex(), pindexPrev->nHeight + 1, EncodeDestination(WitnessUnknown{2, program}));
    return true;
}

void ThreadVaultStaker()
{
    util::ThreadRename("vaultstaker");
    ChainstateManager& chainman = *g_chainman;
    std::vector<StakeCoin> coins;
    int last_scan_height = -1000;
    uint256 last_tip;
    uint32_t last_time = 0;
    bool force_scan = true;

    while (!g_stop) {
        for (int i = 0; i < 10 && !g_stop; ++i) UninterruptibleSleep(std::chrono::milliseconds{100});
        if (g_stop) break;
        if (chainman.IsInitialBlockDownload()) continue;

        const CBlockIndex* tip = WITH_LOCK(cs_main, return chainman.ActiveChain().Tip());
        if (!tip) continue;
        const int nHeight = tip->nHeight + 1;
        const Consensus::Params& consensus = chainman.GetConsensus();

        if (force_scan || nHeight - last_scan_height >= 20) {
            coins = ScanVaultCoins(chainman);
            last_scan_height = nHeight;
            force_scan = false;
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
            if (StakeBlock(chainman, tip, c, nTime)) force_scan = true;
            break;
        }
    }
    g_running = false;
}

} // namespace

bool StartVaultStaking(ChainstateManager& chainman, const CTxMemPool* mempool, const std::vector<std::vector<unsigned char>>& seeds, std::string& error)
{
    std::vector<std::unique_ptr<StakeVault>> fresh;
    for (const auto& seed : seeds) {
        auto v = std::make_unique<StakeVault>();
        if (!MakeStakeVault(seed, *v)) {
            error = "each seed must be 32 bytes (64 hex characters)";
            return false;
        }
        fresh.push_back(std::move(v));
    }
    {
        LOCK(g_mutex);
        for (auto& v : fresh) {
            bool dup = false;
            for (const auto& have : g_vaults) dup |= have->script == v->script;
            if (!dup) {
                g_status.addresses.push_back(v->address);
                g_vaults.push_back(std::move(v));
            }
        }
        g_status.vaults = g_vaults.size();
        g_status.running = true;
    }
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
    return s;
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
        if (t.size() != 64 || !IsHex(t)) {
            error = "vault seed file lines must hold one 64 character hex seed";
            return false;
        }
        seeds.push_back(ParseHex(t));
    }
    return true;
}

} // namespace node
