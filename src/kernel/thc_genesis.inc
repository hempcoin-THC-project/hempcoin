        // HempCoin (THC) genesis. Included inside CMainParams().
#include "thc_snapshot.h"
#ifndef THC_PUBKEY_PREFIX
#define THC_PUBKEY_PREFIX 65 // 65 and 66 both give T addresses; set from an original 2014 address before launch
#endif
        {
            const char* pszTimestamp = "HempCoin THC reborn 29 Nov 2026. 2014 coin, fair launch, no premine, old keys still work";
            const CScript genesisOutputScript = CScript() << OP_RETURN;
            genesis = CreateGenesisBlock(pszTimestamp, genesisOutputScript, 1795910400, THC_GENESIS_NONCE, 0x1f00ffff, 1, 0);
            if (std::getenv("THC_MINE_GENESIS")) {
                arith_uint256 target; target.SetCompact(genesis.nBits);
                while (UintToArith256(genesis.GetHash()) > target) ++genesis.nNonce;
                std::printf("THC genesis nonce %u hash %s merkle %s\n", genesis.nNonce, genesis.GetHash().ToString().c_str(), genesis.hashMerkleRoot.ToString().c_str());
                std::exit(0);
            }
            consensus.hashGenesisBlock = genesis.GetHash();
        }
