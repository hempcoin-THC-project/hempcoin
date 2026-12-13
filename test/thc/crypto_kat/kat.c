#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "sign.h"
#include "slh_dsa.h"
static size_t hex(const char*h,uint8_t**out){size_t n=strlen(h)/2;*out=malloc(n+1);for(size_t i=0;i<n;i++)sscanf(h+2*i,"%2hhx",&(*out)[i]);return n;}
int main(void){
  static char line[1<<22]; char a[16],c[600],m[1<<20],p[200000],s[200000];
  while(fgets(line,sizeof line,stdin)){
    if(sscanf(line,"%15s %599s %1048575s %199999s %199999s",a,c,m,p,s)!=5) continue;
    uint8_t *cb,*mb,*pb,*sb; size_t cn=strcmp(c,"-")?hex(c,&cb):(cb=malloc(1),0); size_t mn=strcmp(m,"-")?hex(m,&mb):(mb=malloc(1),0);
    size_t pn=hex(p,&pb), sn=hex(s,&sb); int ok=0;
    if(!strcmp(a,"mldsa")) ok = PQCLEAN_MLDSA44_CLEAN_crypto_sign_verify_ctx(sb,sn,mb,mn,cb,cn,pb)==0;
    else if(!strcmp(a,"slh")) ok = slh_verify(mb,mn,sb,sn,cb,cn,pb,&slh_dsa_sha2_128s)==1;
    else if(!strcmp(a,"slhi")) ok = slh_verify_internal(mb,mn,sb,sn,pb,&slh_dsa_sha2_128s)==1;
    printf("%d\n",ok); fflush(stdout);
  }
}
