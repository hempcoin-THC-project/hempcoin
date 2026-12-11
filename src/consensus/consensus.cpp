#include <algorithm>
#include <consensus/consensus.h>
#include <primitives/transaction.h>
#include <policy/policy.h>

/** The maximum allowed size for a serialized block, in bytes (only for buffer size limits) */
unsigned int dgpMaxBlockSerSize = 8000000;
/** The maximum allowed weight for a block, see BIP 141 (network rule) */
unsigned int dgpMaxBlockWeight = 8000000;

unsigned int dgpMaxBlockSize = 2000000; // qtum

/** The maximum allowed number of signature check operations in a block (network rule) */
int64_t dgpMaxBlockSigOps = 80000;

unsigned int dgpMaxProtoMsgLength = 8000000;

unsigned int dgpMaxTxSigOps = 16000;

void updateBlockSizeParams(unsigned int newBlockSize){
    unsigned int newSizeForParams=WITNESS_SCALE_FACTOR*newBlockSize;
    dgpMaxBlockSerSize=newSizeForParams;
    dgpMaxBlockWeight=newSizeForParams;
    dgpMaxBlockSigOps=(int64_t)(newSizeForParams/100);
    dgpMaxTxSigOps = (unsigned int)(dgpMaxBlockSigOps/5);
    // THC: the message limit is only a memory bound per connection. Never let it drop below 8 MB:
    // with 32 second blocks the DGP block size is 500 KB, which would cap messages at 2 MB and refuse
    // a batch of headers carrying post quantum block signatures.
    dgpMaxProtoMsgLength=std::max<unsigned int>(newSizeForParams, 8000000);
}
