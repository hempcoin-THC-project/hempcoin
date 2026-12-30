// Copyright (c) 2009-2010 Satoshi Nakamoto
// Copyright (c) 2009-2022 The Bitcoin Core developers
// Distributed under the MIT software license, see the accompanying
// file COPYING or http://www.opensource.org/licenses/mit-license.php.

#ifndef BITCOIN_CONSENSUS_PARAMS_H
#define BITCOIN_CONSENSUS_PARAMS_H

#include <uint256.h>

#include <array>
#include <chrono>
#include <limits>
#include <map>
#include <vector>

namespace Consensus {

/**
 * A buried deployment is one where the height of the activation has been hardcoded into
 * the client implementation long after the consensus change has activated. See BIP 90.
 */
enum BuriedDeployment : int16_t {
    // buried deployments get negative values to avoid overlap with DeploymentPos
    DEPLOYMENT_HEIGHTINCB = std::numeric_limits<int16_t>::min(),
    DEPLOYMENT_CLTV,
    DEPLOYMENT_DERSIG,
    DEPLOYMENT_CSV,
    DEPLOYMENT_SEGWIT,
};
constexpr bool ValidDeployment(BuriedDeployment dep) { return dep <= DEPLOYMENT_SEGWIT; }

enum DeploymentPos : uint16_t {
    DEPLOYMENT_TESTDUMMY,
    DEPLOYMENT_TAPROOT, // Deployment of Schnorr/Taproot (BIPs 340-342)
    // NOTE: Also add new deployments to VersionBitsDeploymentInfo in deploymentinfo.cpp
    MAX_VERSION_BITS_DEPLOYMENTS
};
constexpr bool ValidDeployment(DeploymentPos dep) { return dep < MAX_VERSION_BITS_DEPLOYMENTS; }

/**
 * Struct for each individual consensus rule change using BIP9.
 */
struct BIP9Deployment {
    /** Bit position to select the particular bit in nVersion. */
    int bit{28};
    /** Start MedianTime for version bits miner confirmation. Can be a date in the past */
    int64_t nStartTime{NEVER_ACTIVE};
    /** Timeout/expiry MedianTime for the deployment attempt. */
    int64_t nTimeout{NEVER_ACTIVE};
    /** If lock in occurs, delay activation until at least this block
     *  height.  Note that activation will only occur on a retarget
     *  boundary.
     */
    int min_activation_height{0};
    /** Period of blocks to check signalling in (usually retarget period, ie params.DifficultyAdjustmentInterval()) */
    uint32_t period{2016};
    /**
     * Minimum blocks including miner confirmation of the total of 2016 blocks in a retargeting period,
     * which is also used for BIP9 deployments.
     * Examples: 1916 for 95%, 1512 for testchains.
     */
    uint32_t threshold{1916};

    /** Constant for nTimeout very far in the future. */
    static constexpr int64_t NO_TIMEOUT = std::numeric_limits<int64_t>::max();

    /** Special value for nStartTime indicating that the deployment is always active.
     *  This is useful for testing, as it means tests don't need to deal with the activation
     *  process (which takes at least 3 BIP9 intervals). Only tests that specifically test the
     *  behaviour during activation cannot use this. */
    static constexpr int64_t ALWAYS_ACTIVE = -1;

    /** Special value for nStartTime indicating that the deployment is never active.
     *  This is useful for integrating the code changes for a new feature
     *  prior to deploying it on some or all networks. */
    static constexpr int64_t NEVER_ACTIVE = -2;
};

/**
 * Parameters that influence chain consensus.
 */
struct Params {
    uint256 hashGenesisBlock;
    int nSubsidyHalvingInterval;
    int nSubsidyHalvingIntervalV2;
    /**
     * Hashes of blocks that
     * - are known to be consensus valid, and
     * - buried in the chain, and
     * - fail if the default script verify flags are applied.
     */
    std::map<uint256, uint32_t> script_flag_exceptions;
    /** Block height and hash at which BIP34 becomes active */
    int BIP34Height;
    uint256 BIP34Hash;
    /** Block height at which BIP65 becomes active */
    int BIP65Height;
    /** Block height at which BIP66 becomes active */
    int BIP66Height;
    /** Block height at which CSV (BIP68, BIP112 and BIP113) becomes active */
    int CSVHeight;
    /** Block height at which Segwit (BIP141, BIP143 and BIP147) becomes active.
     * Note that segwit v0 script rules are enforced on all blocks except the
     * BIP 16 exception blocks. */
    int SegwitHeight;
    /** Don't warn about unknown BIP 9 activations below this height.
     * This prevents us from warning about the CSV and segwit activations. */
    int MinBIP9WarningHeight;
    /** Block height at which QIP5 becomes active */
    int QIP5Height;
    /** Block height at which QIP6 becomes active */
    int QIP6Height;
    /** Block height at which QIP7 becomes active */
    int QIP7Height;
    /** Block height at which QIP9 becomes active */
    int QIP9Height;
    /** Block height at which Offline Staking becomes active */
    int nOfflineStakeHeight;
    /** Block height at which Reduce Block Time becomes active */
    int nReduceBlocktimeHeight;
    /** Block height at which EVM Muir Glacier fork becomes active */
    int nMuirGlacierHeight;
    /** Block height at which EVM London fork becomes active */
    int nLondonHeight;
    /** Block height at which EVM Shanghai fork becomes active */
    int nShanghaiHeight;
    /** Block height at which EVM Cancun fork becomes active */
    int nCancunHeight;
    /** Block height at which EVM Pectra fork becomes active */
    int nPectraHeight;
    uint32_t nMinerConfirmationWindow;
    std::array<BIP9Deployment,MAX_VERSION_BITS_DEPLOYMENTS> vDeployments;
    /** Proof of work parameters */
    uint256 powLimit;
    uint256 posLimit;
    uint256 QIP9PosLimit;
    uint256 RBTPosLimit;
    bool fPowAllowMinDifficultyBlocks;
    /**
      * Enforce BIP94 timewarp attack mitigation. On testnet4 this also enforces
      * the block storm mitigation.
      */
    bool enforce_BIP94;
    bool fPowNoRetargeting;
    bool fPoSNoRetargeting;
    int64_t nPowTargetSpacing;
    int64_t nRBTPowTargetSpacing;
    int64_t nPowTargetTimespan;
    int64_t nPowTargetTimespanV2;
    int64_t nRBTPowTargetTimespan;
    std::chrono::seconds TargetSpacingChrono(int height) const
    {
        return std::chrono::seconds{TargetSpacing(height)};
    }
    int64_t DifficultyAdjustmentInterval(int height) const
    {
        int64_t targetTimespan = TargetTimespan(height);
        int64_t targetSpacing = TargetSpacing(height);
        return targetTimespan / targetSpacing;
    }
    /** The best chain should have at least this much work */
    uint256 nMinimumChainWork;
    /** By default assume that the signatures in ancestors of this block are valid */
    uint256 defaultAssumeValid;

    /**
     * If true, witness commitments contain a payload equal to a Bitcoin Script solution
     * to the signet challenge. See BIP325.
     */
    bool signet_blocks{false};
    std::vector<uint8_t> signet_challenge;

    int DeploymentHeight(BuriedDeployment dep) const
    {
        switch (dep) {
        case DEPLOYMENT_HEIGHTINCB:
            return BIP34Height;
        case DEPLOYMENT_CLTV:
            return BIP65Height;
        case DEPLOYMENT_DERSIG:
            return BIP66Height;
        case DEPLOYMENT_CSV:
            return CSVHeight;
        case DEPLOYMENT_SEGWIT:
            return SegwitHeight;
        } // no default case, so the compiler can warn about missing cases
        return std::numeric_limits<int>::max();
    }

    int nLastPOWBlock;
    int nFirstMPoSBlock;
    int nMPoSRewardRecipients;
    int nFixUTXOCacheHFHeight;
    int nEnableHeaderSignatureHeight;
    /** Block sync-checkpoint span*/
    int nCheckpointSpan;
    int nRBTCheckpointSpan;
    uint160 delegationsAddress;
    uint160 historyStorageAddress;
    int nLastMPoSBlock;
    int nLastBigReward;
    uint32_t nStakeTimestampMask;
    uint32_t nRBTStakeTimestampMask;
    int64_t nBlocktimeDownscaleFactor;
    /** Coinbase transaction outputs can only be spent after this number of new blocks (network rule) */
    int nCoinbaseMaturity;
    int nRBTCoinbaseMaturity;

    /** HempCoin (THC) rules. Disabled when fThcRules is false, so other networks keep Qtum behavior. */
    bool fThcRules{false};
    /** Heights 1..nThcSnapshotLastBlock carry the migrated balances from the old THC chain.
     *  Each of those blocks holds only a coinbase whose txid must equal vThcSnapshotCoinbase[height-1]. */
    int nThcSnapshotLastBlock{0};
    std::vector<uint256> vThcSnapshotCoinbase;
    /** First block that pays staking rewards (after the zero reward bootstrap blocks). */
    int nThcRewardStart{0};
    /** Base reward per block, before halvings. */
    int64_t nThcBaseReward{0};
    /** Number of blocks between halvings of every reward amount. */
    int nThcHalvingInterval{0};
    /** Lucky blocks: 1 in N pays base * multiplier. */
    int nThcLuckyOdds{0};
    int nThcLuckyMultiplier{0};
    /** Wildcard blocks: 1 in N pays base + bonus. */
    int nThcWildOdds{0};
    int64_t nThcWildBonus{0};
    /** Mega blocks: 1 in N pays base + bonus. */
    int nThcMegaOdds{0};
    int64_t nThcMegaBonus{0};
    /** How far back the block used to pick jackpots is taken from. */
    int nThcJackpotLookback{100};
    /** From this height jackpots use the rules a staker cannot steer: the seed is the stake modifier of the block
     *  nThcJackpotLookback back (it depends only on which coin staked, fixed long before), no jackpot when that block
     *  was made by proof of work, and at most nThcMegaCap megas per nThcMegaCapPeriod blocks and nThcWildCap
     *  wildcards per nThcWildCapPeriod blocks and nThcLuckyCap lucky blocks per nThcLuckyCapPeriod (later hits pay the base reward; the caps sit well above fair odds and only bound the worst case). Before it, the old block hash seed. */
    int nThcJackpotV2Height{0};
    //! Height from which a vault coin may fund a contract call; its EVM sender is the first 20 bytes of the vault program (audit M-3).
    int nThcVaultSenderHeight{0};
    //! Height from which the coins sent with a failed contract call paid by a vault go back to that vault, and coins a
    //! contract sends to the vault calling it land in that vault (before it both went to a key hash address built from
    //! the vault's 20 byte identity, which nobody can spend). Build 22.
    int nThcVaultValueRefundHeight{0};
    int nThcMegaCap{3};
    int nThcMegaCapPeriod{27000};
    int nThcWildCap{3};
    int nThcWildCapPeriod{2700};
    int nThcLuckyCap{30};
    int nThcLuckyCapPeriod{2700};
    /** Regtest only: THC rewards and jackpots (kinds, amounts and the reward check) without the other THC rules, so they can be tested. */
    bool fThcJackpotTest{false};
    /** Hard supply cap, used by the supply audit RPC and tests. */
    int64_t nThcMaxSupply{0};
    //! Total paid by the snapshot blocks. Block rewards stop once snapshot plus rewards reach nThcMaxSupply.
    int64_t nThcSnapshotTotal{0};
    //! Stall rescue: from this height (0 = off), a zero reward proof of work block is valid when it comes
    //! at least nThcRescueGap seconds after the previous block. Keeps the chain moving if nobody stakes.
    int nThcRescueHeight{0};
    int64_t nThcRescueGap{300};
    /** Claim rule: coins created at heights 1..nThcClaimLastBlock (the migrated snapshot balances) can only be
     *  spent into quantum vault outputs. 0 turns the rule off. Applies on every network where it is set. */
    int nThcClaimLastBlock{0};
    /** Legacy signature backstop: from this height on, coins held by old style (elliptic curve) scripts can no
     *  longer be spent. Only quantum vaults and contract owned outputs stay spendable. 0 turns it off.
     *  The freeze starts earlier if the quantum canary is ever spent (see nThcCanaryHeight). */
    int nThcLegacySunsetHeight{0};
    /** Backstop calendar floor: the backstop freeze never starts before this time (median time past of the block
     *  before, Unix seconds), even if nThcLegacySunsetHeight comes early. 0 = no floor. */
    int64_t nThcLegacySunsetTimeFloor{0};
    /** Phase A: from this height, ordinary transactions can no longer create new single key elliptic curve
     *  outputs (P2PK, P2PKH, P2WPKH). Coinstakes, contract payouts and OP_RETURN are exempt. 0 turns it off. */
    int nThcLegacyOutputsEndHeight{0};
    /** Quantum canary: the coinbase at this height holds exactly one zero value output paying a public
     *  "nothing up my sleeve" key nobody knows the private key for. Spending it proves elliptic curve keys
     *  are broken and freezes every old style coin from that moment on. 0 turns it off. */
    int nThcCanaryHeight{0};
    /** Rescue path for frozen old style coins (Tim, Dec 2026). From this height (0 = off), an old style coin
     *  (P2PKH or P2WPKH) that the freeze holds can still move into quantum vaults, by commit and reveal:
     *  first a rescue commitment output, OP_16 <SHA256("THC rescue v1" || public key || SHA256(outputs))>, is
     *  made in any transaction; after nThcLegacyRescueWait blocks a transaction spends the old coin together
     *  with that commitment and pays exactly the committed outputs, all of them vaults. The public key is shown
     *  only in the reveal, so nobody can commit for a key they have never seen; a later commitment made after
     *  the reveal is too young to use before the owner's reveal is in a block. */
    int nThcLegacyRescueHeight{0};
    int nThcLegacyRescueWait{2700};
    /** One signature per block: from this height (0 = off), a vault staked block's coinstake may leave its thc1z vault
     *  input witness empty. The block signature (ML-DSA key in the header, signing the header and so the coinstake's
     *  txid through the merkle root) already proves the staker holds that vault's key, so the second ML-DSA signature
     *  inside the coinstake is not needed. Saves about 3.7 KB per block. Cold staking vault blocks keep both. */
    int nThcOneSigHeight{0};
    /** Upgrade hook: from this height (0 = off) witness versions 6 to 15 count as vaults for the freeze, claim and
     *  rescue rules, so a future vault type added by soft fork is never frozen and can receive claims and rescues
     *  without a hard fork. Until such a soft fork, outputs to them are nonstandard and never relayed. */
    int nThcFutureVaultHeight{0};

    int64_t StakeTimestampMask(int height) const
    {
        return height < nReduceBlocktimeHeight ? nStakeTimestampMask : nRBTStakeTimestampMask;
    }
    int64_t MinStakeTimestampMask() const
    {
        return nRBTStakeTimestampMask;
    }
    int SubsidyHalvingInterval(int height) const
    {
        return height < nReduceBlocktimeHeight ? nSubsidyHalvingInterval : nSubsidyHalvingIntervalV2;
    }
    int64_t BlocktimeDownscaleFactor(int height) const
    {
        return height < nReduceBlocktimeHeight ? 1 : nBlocktimeDownscaleFactor;
    }
    int64_t TargetSpacing(int height) const
    {
        return height < nReduceBlocktimeHeight ? nPowTargetSpacing : nRBTPowTargetSpacing;
    }
    int SubsidyHalvingWeight(int height) const
    {
        if(height <= nLastBigReward)
            return 0;

        int blocktimeDownscaleFactor = BlocktimeDownscaleFactor(height);
        int blockCount = height - nLastBigReward;
        int beforeDownscale = blocktimeDownscaleFactor == 1 ? 0 : nReduceBlocktimeHeight - nLastBigReward - 1;
        int subsidyHalvingWeight = blockCount - beforeDownscale + beforeDownscale * blocktimeDownscaleFactor;
        return subsidyHalvingWeight;
    }
    int64_t TimestampDownscaleFactor(int height) const
    {
        return height < nReduceBlocktimeHeight ? 1 : (nStakeTimestampMask + 1) / (nRBTStakeTimestampMask + 1);
    }
    int64_t TargetTimespan(int height) const
    {
        return height < QIP9Height ? nPowTargetTimespan : 
            (height < nReduceBlocktimeHeight ? nPowTargetTimespanV2 : nRBTPowTargetTimespan);
    }
    int CheckpointSpan(int height) const
    {
        return height < nReduceBlocktimeHeight ? nCheckpointSpan : nRBTCheckpointSpan;
    }
    /** HempCoin: the migrated snapshot balances (heights 1..nThcSnapshotLastBlock) are spendable at once,
     *  so they can be claimed into vaults during the bootstrap and be mature for staking when it starts. */
    /** Fair bootstrap (audit L-5, B24-3): bootstrap block h (after the snapshot, up to nLastPOWBlock) may not be
     *  timestamped before nThcBootstrapStart + (h - first bootstrap height) * nThcBootstrapSpacing, and not ahead of
     *  the clock. Nobody can make the bootstrap early or faster than the published pace. 0 = off. */
    /** From this height (0 = off) only vault coins can stake, so every staked block carries a post quantum signature
     *  and old style delegated (offline) staking is gone. */
    int nThcVaultStakeOnlyHeight{0};
    int64_t nThcBootstrapStart{0};
    int64_t nThcBootstrapSpacing{32};
    bool IsThcBootstrapHeight(int h) const
    {
        return nThcBootstrapStart > 0 && h > nThcSnapshotLastBlock && h <= nLastPOWBlock;
    }
    int64_t ThcBootstrapTime(int h) const
    {
        return nThcBootstrapStart + (int64_t)(h - nThcSnapshotLastBlock - 1) * nThcBootstrapSpacing;
    }
    bool IsThcSnapshotHeight(int coin_height) const
    {
        return fThcRules && coin_height >= 1 && coin_height <= nThcSnapshotLastBlock;
    }
    int CoinbaseMaturity(int height) const
    {
        return height < nReduceBlocktimeHeight ? nCoinbaseMaturity : nRBTCoinbaseMaturity;
    }
    int MaxCheckpointSpan() const
    {
        return nCheckpointSpan <= nRBTCheckpointSpan ? nRBTCheckpointSpan : nCheckpointSpan;
    }
};

} // namespace Consensus

#endif // BITCOIN_CONSENSUS_PARAMS_H
