// Time ML-DSA-44 verification (the PQClean code HempCoin ships) to size the worst case block.
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include "api.h"
int main(void){
  uint8_t pk[1312], sk[2560], seed[32], sig[2420], msg[32]; size_t sl;
  for (int i=0;i<32;i++){seed[i]=i;msg[i]=i*7;}
  PQCLEAN_MLDSA44_CLEAN_crypto_sign_keypair_seed(pk, sk, seed);
  const char* ctx="HempCoin test"; size_t cl=strlen(ctx);
  PQCLEAN_MLDSA44_CLEAN_crypto_sign_signature_ctx(sig,&sl,msg,32,(const uint8_t*)ctx,cl,sk);
  int n=3000, ok=0; struct timespec a,b; clock_gettime(CLOCK_MONOTONIC,&a);
  for(int i=0;i<n;i++) ok += PQCLEAN_MLDSA44_CLEAN_crypto_sign_verify_ctx(sig,sl,msg,32,(const uint8_t*)ctx,cl,pk)==0;
  clock_gettime(CLOCK_MONOTONIC,&b);
  double ms=((b.tv_sec-a.tv_sec)*1e3+(b.tv_nsec-a.tv_nsec)/1e6)/n;
  printf("verify_ms %.4f ok %d/%d\n", ms, ok, n); return 0; }
