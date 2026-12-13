#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include "sign.h"
#include "api.h"
#include "slh_dsa.h"
static int rbg(uint8_t*x,size_t n){for(size_t i=0;i<n;i++)x[i]=(uint8_t)(i*7+3);return 0;}
static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9;}
int main(void){
  uint8_t pk[1312],sk[2560],seed[32]={1},msg[64]={2},sig[2420];size_t sl;
  PQCLEAN_MLDSA44_CLEAN_crypto_sign_keypair_seed(pk,sk,seed);
  PQCLEAN_MLDSA44_CLEAN_crypto_sign_signature_ctx(sig,&sl,msg,64,NULL,0,sk);
  int n=5000; double a=now(); for(int i=0;i<n;i++) PQCLEAN_MLDSA44_CLEAN_crypto_sign_verify_ctx(sig,sl,msg,64,NULL,0,pk);
  printf("ML-DSA-44 verify: %.3f ms\n",(now()-a)/n*1000);
  static uint8_t spk[64],ssk[128],ssig[8000]; slh_keygen(ssk,spk,rbg,&slh_dsa_sha2_128s);
  size_t ss=slh_sign(ssig,msg,64,NULL,0,ssk,NULL,&slh_dsa_sha2_128s);
  n=200; a=now(); int ok=0; for(int i=0;i<n;i++) ok+=slh_verify(msg,64,ssig,ss,NULL,0,spk,&slh_dsa_sha2_128s);
  printf("SLH-DSA-SHA2-128s verify: %.3f ms (sig %zu bytes, ok %d)\n",(now()-a)/n*1000,ss,ok);
}
