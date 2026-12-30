// Copyright (c) 2017-present The Bitcoin Core developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_CONSENSUS_TX_VERIFY_H
#define BITCOIN_CONSENSUS_TX_VERIFY_H

#include <consensus/amount.h>

#include <cstdint>
#include <vector>

#include <primitives/transaction.h>
#include <script/script.h>

namespace Consensus { struct Params; }

/** THC quantum canary. The key is the first secp256k1 point whose x coordinate is
 *  SHA256("THC quantum canary v1" || counter LE32), counter 6. Nobody knows its private key, so a valid
 *  signature for it can only come from breaking elliptic curve keys. */
static const char* const THC_CANARY_PUBKEY_HEX = "02aec65c081c620ddfe169082b262b4d6d04d0fae4e0eeacbd6820fe9af2a75d11";
/** The canary output script: <canary pubkey> OP_CHECKSIG. */
CScript ThcCanaryScript();
/** Regtest only: use a known canary key so tests can trigger the freeze. Called once at startup. */
void SetThcCanaryPubkeyForTesting(const std::vector<unsigned char>& pubkey);
/** The one valid coinbase for the canary block: zero reward, one zero value canary output. */
CMutableTransaction ThcCanaryCoinbase(int height);
/** The canary outpoint, fixed by the rules above. */
COutPoint ThcCanaryOutpoint(int height);
/** Whether the canary has been spent on the active chain. Set by the chainstate whenever the tip moves, so
 *  rules for the next block never depend on which coins a particular view happens to have cached. */
//! Height of the block that spent the canary on the active chain, or -1. Old style coins are frozen for
//! every transaction checked at a spend height above it, which keeps re-checks of older blocks correct.
void ThcSetCanarySpentHeight(int height);
int ThcCanarySpentHeight();
//! THC backstop calendar floor: whether the median time past of the active tip has reached
//! nThcLegacySunsetTimeFloor. Updated on every tip change; the next block's freeze check reads it.
void ThcSetBackstopTimeReached(bool reached);
bool ThcBackstopTimeReached();
//! THC rescue path: the commitment an old style key's owner publishes before moving a frozen coin.
//! SHA256("THC rescue v1" || pubkey || SHA256 of the serialized outputs of the reveal transaction).
uint256 ThcRescueCommitment(const std::vector<unsigned char>& pubkey, const uint256& outputs_hash);
//! SHA256 of the serialized outputs of a transaction (what a rescue commitment binds to).
uint256 ThcRescueOutputsHash(const CTransaction& tx);
//! True for a rescue commitment output script: OP_16 <32 bytes>.
bool IsThcRescueCommitScript(const CScript& script);
/** True for single key elliptic curve outputs (P2PK, P2PKH, P2WPKH, P2TR) that Phase A stops creating. */
bool IsThcLegacySingleKeyOutput(const CScript& script);

class CBlockIndex;
class CCoinsViewCache;
class CTransaction;
class TxValidationState;

/** Transaction validation functions */

namespace Consensus {
/**
 * Check whether all inputs of this transaction are valid (no double spends and amounts)
 * This does not modify the UTXO set. This does not check scripts and sigs.
 * @param[out] txfee Set to the transaction fee if successful.
 * Preconditions: tx.IsCoinBase() is false.
 */
[[nodiscard]] bool CheckTxInputs(const CTransaction& tx, TxValidationState& state, const CCoinsViewCache& inputs, int nSpendHeight, CAmount& txfee);
} // namespace Consensus

/** Auxiliary functions for transaction validation (ideally should not be exposed) */

/**
 * Count ECDSA signature operations the old-fashioned (pre-0.6) way
 * @return number of sigops this transaction's outputs will produce when spent
 * @see CTransaction::FetchInputs
 */
unsigned int GetLegacySigOpCount(const CTransaction& tx);

/**
 * Count ECDSA signature operations in pay-to-script-hash inputs.
 *
 * @param[in] mapInputs Map of previous transactions that have outputs we're spending
 * @return maximum number of sigops required to validate this transaction's inputs
 * @see CTransaction::FetchInputs
 */
unsigned int GetP2SHSigOpCount(const CTransaction& tx, const CCoinsViewCache& mapInputs);

/**
 * Compute total signature operation cost of a transaction.
 * @param[in] tx     Transaction for which we are computing the cost
 * @param[in] inputs Map of previous transactions that have outputs we're spending
 * @param[in] flags Script verification flags
 * @return Total signature operation cost of tx
 */
int64_t GetTransactionSigOpCost(const CTransaction& tx, const CCoinsViewCache& inputs, uint32_t flags);

/**
 * Check if transaction is final and can be included in a block with the
 * specified height and time. Consensus critical.
 */
bool IsFinalTx(const CTransaction &tx, int nBlockHeight, int64_t nBlockTime);

/**
 * Calculates the block height and previous block's median time past at
 * which the transaction will be considered final in the context of BIP 68.
 * For each input that is not sequence locked, the corresponding entries in
 * prevHeights are set to 0 as they do not affect the calculation.
 */
std::pair<int, int64_t> CalculateSequenceLocks(const CTransaction &tx, int flags, std::vector<int>& prevHeights, const CBlockIndex& block);

bool EvaluateSequenceLocks(const CBlockIndex& block, std::pair<int, int64_t> lockPair);
/**
 * Check if transaction is final per BIP 68 sequence numbers and can be included in a block.
 * Consensus critical. Takes as input a list of heights at which tx's inputs (in order) confirmed.
 */
bool SequenceLocks(const CTransaction &tx, int flags, std::vector<int>& prevHeights, const CBlockIndex& block);

#endif // BITCOIN_CONSENSUS_TX_VERIFY_H
