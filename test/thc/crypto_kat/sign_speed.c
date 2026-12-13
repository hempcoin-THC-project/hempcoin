#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include "sign.h"
#include "api.h"
int main(void){
  uint8_t pk[PQCLEAN_MLDSA44_CLEAN_CRYPTO_PUBLICKEYBYTES], sk[PQCLEAN_MLDSA44_CLEAN_CRYPTO_SECRETKEYBYTES], seed[32]={7};
  PQCLEAN_MLDSA44_CLEAN_crypto_sign_keypair_seed(pk, sk, seed);
  uint8_t msg[200]; memset(msg,1,sizeof msg); uint8_t sig[PQCLEAN_MLDSA44_CLEAN_CRYPTO_BYTES]; size_t sl;
  const int NS=3000; struct timespec a,b; clock_gettime(CLOCK_MONOTONIC,&a);
  for(int i=0;i<NS;i++){ memcpy(msg,&i,4); PQCLEAN_MLDSA44_CLEAN_crypto_sign_signature_ctx(sig,&sl,msg,sizeof msg,NULL,0,sk); }
  clock_gettime(CLOCK_MONOTONIC,&b);
  double s=(b.tv_sec-a.tv_sec)+(b.tv_nsec-a.tv_nsec)/1e9;
  printf("%d signatures in %.2f s = %.0f per second per core\n",NS,s,NS/s);
}
