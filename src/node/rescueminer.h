// Copyright (c) 2026 The HempCoin developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_NODE_RESCUEMINER_H
#define BITCOIN_NODE_RESCUEMINER_H

class ChainstateManager;
class CTxMemPool;

namespace node {
//! Start the stall rescue miner. It makes one zero reward proof of work block whenever no block has
//! appeared for the rescue gap (see Consensus::Params::nThcRescueHeight). It never runs while blocks flow.
void StartRescueMiner(ChainstateManager& chainman, const CTxMemPool* mempool);
void StopRescueMiner();
} // namespace node

#endif // BITCOIN_NODE_RESCUEMINER_H
