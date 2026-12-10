// Seedling testnet snapshot (worthless practice coins). Made by thc/seedling/make_seedling_snapshot.py.
#ifndef THC_SEEDLING_H
#define THC_SEEDLING_H
#ifndef THC_SEEDLING_GENESIS_NONCE
#define THC_SEEDLING_GENESIS_NONCE 33059
#define THC_SEEDLING_GENESIS_HASH "00002aa64c2365705c67077ff5475f5f50453d112ed1e378ca3324b6d5254f0e"
#endif
#define THC_SEEDLING_LAST_BLOCK 2
#define THC_SEEDLING_COINBASES std::vector<uint256>{ \
    uint256{"3e1d539c7a68b4735c64b1bfdf4445c0ccdcfe2f4fa7266aacfa092612d468ec"}, \
    uint256{"079109fd6df78c8c20a5543e01e75de213974c88f419fc6b84ed467a991e4fea"}, \
}
#endif
