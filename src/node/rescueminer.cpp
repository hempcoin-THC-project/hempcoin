// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#include <node/rescueminer.h>
#include <node/vaultstaker.h>

#include <chain.h>
#include <consensus/merkle.h>
#include <logging.h>
#include <node/miner.h>
#include <pow.h>
#include <primitives/block.h>
#include <random.h>
#include <script/script.h>
#include <sync.h>
#include <txmempool.h>
#include <util/thread.h>
#include <util/time.h>
#include <validation.h>

#include <atomic>
#include <thread>

namespace node {
namespace {
std::thread g_thread;
std::atomic<bool> g_stop{false};

void ThreadRescueMiner(ChainstateManager* chainman, const CTxMemPool* mempool)
{
    util::ThreadRename("rescueminer");
    const Consensus::Params& consensus = chainman->GetConsensus();
    uint256 waited_for;
    int64_t extra_wait = 0;
    while (!g_stop) {
        for (int i = 0; i < 20 && !g_stop; ++i) UninterruptibleSleep(std::chrono::milliseconds{100});
        if (g_stop) break;
        if (chainman->IsInitialBlockDownload()) continue;
        if (!ThcHasPeersForBlockMaking()) continue;  // never make rescue blocks alone
        const CBlockIndex* tip = WITH_LOCK(cs_main, return chainman->ActiveChain().Tip());
        if (!tip) continue;
        const int nHeight = tip->nHeight + 1;
        if (consensus.nThcRescueHeight <= 0 || nHeight < consensus.nThcRescueHeight || nHeight <= consensus.nLastPOWBlock) continue;
        // A small random extra wait per tip, so many nodes don't all make a rescue block in the same second.
        if (tip->GetBlockHash() != waited_for) {
            waited_for = tip->GetBlockHash();
            extra_wait = FastRandomContext().randrange(30);
        }
        const int64_t now = TicksSinceEpoch<std::chrono::seconds>(NodeClock::now());
        if (now < tip->GetBlockTime() + consensus.nThcRescueGap + extra_wait) continue;

        BlockAssembler::Options options;
        options.coinbase_output_script = CScript() << OP_RETURN; // rescue blocks pay no reward
        std::unique_ptr<CBlockTemplate> tmpl = BlockAssembler(chainman->ActiveChainstate(), mempool, options).CreateNewBlock();
        if (!tmpl) continue;
        CBlock block = tmpl->block;
        if (block.hashPrevBlock != tip->GetBlockHash()) continue;
        if ((int64_t)block.nTime < tip->GetBlockTime() + consensus.nThcRescueGap) continue;
        block.hashMerkleRoot = BlockMerkleRoot(block);
        while (!g_stop && block.nNonce < std::numeric_limits<uint32_t>::max() && !CheckProofOfWork(block.GetHash(), block.nBits, consensus)) ++block.nNonce;
        if (g_stop) break;
        auto shared = std::make_shared<const CBlock>(std::move(block));
        if (chainman->ProcessNewBlock(shared, /*force_processing=*/true, /*min_pow_checked=*/true, nullptr)) {
            LogPrintf("Rescue block %d made: no block for %d seconds\n", nHeight, now - tip->GetBlockTime());
        }
    }
}
} // namespace

void StartRescueMiner(ChainstateManager& chainman, const CTxMemPool* mempool)
{
    if (g_thread.joinable()) return;
    g_stop = false;
    g_thread = std::thread(&ThreadRescueMiner, &chainman, mempool);
}

void StopRescueMiner()
{
    g_stop = true;
    if (g_thread.joinable()) g_thread.join();
}
} // namespace node
