        // HempCoin (THC) genesis. Included inside CMainParams().
#define THC_GENESIS_NONCE 19433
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
            assert(consensus.hashGenesisBlock == uint256{"0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999"});
            assert(genesis.hashMerkleRoot == uint256{"eff6000d160af9cbf0732fb15ef43706c8793eed64a55f07ad9fd7b3c95275ce"});
        }
