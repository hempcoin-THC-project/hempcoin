// Dump every key/value of a LevelDB to a binary file: [u32 klen][key][u32 vlen][value]...
#include "leveldb/db.h"
#include <cstdio>
#include <cstdint>
int main(int c, char** v){ leveldb::Options o; o.create_if_missing=false; o.compression=leveldb::kNoCompression; leveldb::DB* db; auto s=leveldb::DB::Open(o, v[1], &db);
 if(!s.ok()){ fprintf(stderr,"%s\n", s.ToString().c_str()); return 1;}
 FILE* f=fopen(v[2],"wb"); auto it=db->NewIterator(leveldb::ReadOptions()); uint64_t n=0;
 for(it->SeekToFirst(); it->Valid(); it->Next()){ uint32_t a=it->key().size(), b=it->value().size(); fwrite(&a,4,1,f); fwrite(it->key().data(),1,a,f); fwrite(&b,4,1,f); fwrite(it->value().data(),1,b,f); n++; }
 fclose(f); fprintf(stderr,"records %llu status %s\n",(unsigned long long)n, it->status().ToString().c_str()); delete it; delete db; }
