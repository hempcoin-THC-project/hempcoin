// Minimal Snappy decoder (read only), per the public Snappy format description.
#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>
namespace snappy {
inline bool ReadVar(const char*& p, const char* e, size_t* out){ size_t r=0; int s=0; while(p<e){ uint8_t b=*p++; r|=size_t(b&127)<<s; if(!(b&128)){*out=r; return true;} s+=7; if(s>35) return false;} return false; }
inline bool GetUncompressedLength(const char* in, size_t n, size_t* res){ const char* p=in; return ReadVar(p,in+n,res); }
inline bool RawUncompress(const char* in, size_t n, char* out){
  const char* p=in; const char* e=in+n; size_t len; if(!ReadVar(p,e,&len)) return false; size_t o=0;
  while(p<e){ uint8_t t=*p++; int type=t&3;
    if(type==0){ size_t L=t>>2; if(L>=60){ int nb=L-59; if(p+nb>e) return false; L=0; for(int i=0;i<nb;i++) L|=size_t(uint8_t(p[i]))<<(8*i); p+=nb; } L+=1; if(p+L>e||o+L>len) return false; memcpy(out+o,p,L); p+=L; o+=L; continue; }
    size_t L, off;
    if(type==1){ if(p>=e) return false; L=4+((t>>2)&7); off=(size_t(t>>5)<<8)|uint8_t(*p++); }
    else if(type==2){ if(p+2>e) return false; L=1+(t>>2); off=uint8_t(p[0])|(size_t(uint8_t(p[1]))<<8); p+=2; }
    else { if(p+4>e) return false; L=1+(t>>2); off=0; for(int i=0;i<4;i++) off|=size_t(uint8_t(p[i]))<<(8*i); p+=4; }
    if(off==0||off>o||o+L>len) return false; for(size_t i=0;i<L;i++){ out[o]=out[o-off]; o++; } }
  return o==len; }
inline size_t MaxCompressedLength(size_t n){ return 32+n+n/6; }
inline void RawCompress(const char*, size_t, char*, size_t* outlen){ *outlen=0; }
}
