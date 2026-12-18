# Stand-in for plyvel: serves records from a dump made by dump_snappy ([u32 klen][key][u32 vlen][value]...).
import struct
class DB:
    def __init__(self, path, create_if_missing=False):
        self.recs = {}
        with open(path, 'rb') as f:
            d = f.read()
        i = 0
        while i < len(d):
            (a,) = struct.unpack_from('<I', d, i); k = d[i+4:i+4+a]; i += 4 + a
            (b,) = struct.unpack_from('<I', d, i); v = d[i+4:i+4+b]; i += 4 + b
            self.recs[k] = v
    def get(self, k): return self.recs.get(k)
    def iterator(self, prefix=b''):
        for k in sorted(self.recs):
            if k.startswith(prefix): yield k, self.recs[k]
    def close(self): pass
