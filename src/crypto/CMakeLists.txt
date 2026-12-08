# Copyright (c) 2023-present The Bitcoin Core developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://opensource.org/license/mit/.

# THC: ML-DSA-44 (FIPS 204) post quantum signatures, PQClean public domain code.
enable_language(C)
add_library(thc_mldsa44 STATIC EXCLUDE_FROM_ALL
  mldsa44/fips202.c
  mldsa44/ntt.c
  mldsa44/packing.c
  mldsa44/poly.c
  mldsa44/polyvec.c
  mldsa44/reduce.c
  mldsa44/rounding.c
  mldsa44/sign.c
  mldsa44/symmetric-shake.c
)
set_target_properties(thc_mldsa44 PROPERTIES POSITION_INDEPENDENT_CODE ON C_STANDARD 99)
target_compile_options(thc_mldsa44 PRIVATE -O2)

# THC: ML-KEM-768 (FIPS 203) key encapsulation for wallet messaging, PQClean public domain code.
# Shares the renamed SHA3/SHAKE code compiled into thc_mldsa44.
add_library(thc_mlkem768 STATIC EXCLUDE_FROM_ALL
  mlkem768/cbd.c
  mlkem768/indcpa.c
  mlkem768/kem.c
  mlkem768/ntt.c
  mlkem768/poly.c
  mlkem768/polyvec.c
  mlkem768/randombytes.c
  mlkem768/reduce.c
  mlkem768/symmetric-shake.c
  mlkem768/verify.c
)
set_target_properties(thc_mlkem768 PROPERTIES POSITION_INDEPENDENT_CODE ON C_STANDARD 99)
target_compile_options(thc_mlkem768 PRIVATE -O2)
target_link_libraries(thc_mlkem768 PUBLIC thc_mldsa44)

# THC: SLH-DSA (FIPS 205) hash based signatures, slhdsa-c (pq-code-package), ISC/MIT/Apache.
add_library(thc_slhdsa STATIC EXCLUDE_FROM_ALL
  slhdsa/slh_dsa.c
  slhdsa/slh_sha2.c
  slhdsa/sha2_256.c
  slhdsa/sha2_512.c
)
set_target_properties(thc_slhdsa PROPERTIES POSITION_INDEPENDENT_CODE ON C_STANDARD 99)
target_compile_options(thc_slhdsa PRIVATE -O2)
foreach(sym sha2_224 sha2_224_init sha2_256 sha2_256_compress sha2_256_copy sha2_256_final_len sha2_256_final_pad
            sha2_256_init sha2_256_update sha2_384 sha2_384_init sha2_512 sha2_512_224 sha2_512_224_init sha2_512_256
            sha2_512_256_init sha2_512_compress sha2_512_copy sha2_512_final_len sha2_512_final_pad sha2_512_init sha2_512_update)
  target_compile_definitions(thc_slhdsa PRIVATE ${sym}=thcslh_${sym})
endforeach()

add_library(bitcoin_crypto STATIC EXCLUDE_FROM_ALL
  aes.cpp
  mldsa.cpp
  mlkem.cpp
  slhdsa.cpp
  chacha20.cpp
  chacha20poly1305.cpp
  hex_base.cpp
  hkdf_sha256_32.cpp
  hmac_sha256.cpp
  hmac_sha512.cpp
  muhash.cpp
  poly1305.cpp
  ripemd160.cpp
  sha1.cpp
  sha256.cpp
  sha256_sse4.cpp
  sha3.cpp
  sha512.cpp
  siphash.cpp
  ../support/cleanse.cpp
)

target_link_libraries(bitcoin_crypto
  PRIVATE
    core_interface
  PUBLIC
    thc_mldsa44
    thc_mlkem768
    thc_slhdsa
)

if(HAVE_SSE41)
  target_compile_definitions(bitcoin_crypto PRIVATE ENABLE_SSE41)
  target_sources(bitcoin_crypto PRIVATE sha256_sse41.cpp)
  set_property(SOURCE sha256_sse41.cpp PROPERTY
    COMPILE_OPTIONS ${SSE41_CXXFLAGS}
  )
endif()

if(HAVE_AVX2)
  target_compile_definitions(bitcoin_crypto PRIVATE ENABLE_AVX2)
  target_sources(bitcoin_crypto PRIVATE sha256_avx2.cpp)
  set_property(SOURCE sha256_avx2.cpp PROPERTY
    COMPILE_OPTIONS ${AVX2_CXXFLAGS}
  )
endif()

if(HAVE_SSE41 AND HAVE_X86_SHANI)
  target_compile_definitions(bitcoin_crypto PRIVATE ENABLE_SSE41 ENABLE_X86_SHANI)
  target_sources(bitcoin_crypto PRIVATE sha256_x86_shani.cpp)
  set_property(SOURCE sha256_x86_shani.cpp PROPERTY
    COMPILE_OPTIONS ${SSE41_CXXFLAGS} ${X86_SHANI_CXXFLAGS}
  )
endif()

if(HAVE_ARM_SHANI)
  target_compile_definitions(bitcoin_crypto PRIVATE ENABLE_ARM_SHANI)
  target_sources(bitcoin_crypto PRIVATE sha256_arm_shani.cpp)
  set_property(SOURCE sha256_arm_shani.cpp PROPERTY
    COMPILE_OPTIONS ${ARM_SHANI_CXXFLAGS}
  )
endif()
