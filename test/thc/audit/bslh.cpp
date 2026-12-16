#include <crypto/slhdsa.h>
#include <chrono>
#include <cstdio>
#include <vector>
int main(){ std::vector<unsigned char> seed(32,7), pk, sk, sig, msg(32,9);
 slhdsa128s::KeyFromSeed(seed,pk,sk); auto t0=std::chrono::steady_clock::now(); slhdsa128s::Sign(sk,msg,sig); auto t1=std::chrono::steady_clock::now();
 int n=300, ok=0; for(int i=0;i<n;i++) ok+=slhdsa128s::Verify(sig,msg,pk); auto t2=std::chrono::steady_clock::now();
 printf("sign_ms %.1f verify_ms %.4f ok %d/%d\n", std::chrono::duration<double,std::milli>(t1-t0).count(), std::chrono::duration<double,std::milli>(t2-t1).count()/n, ok, n);}
