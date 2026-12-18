#!/usr/bin/env python3
"""Build the built in launch balance list of the Get Private Keys tool from genesis_balances.csv.
Format (read by tool_template.html): gzip( u32 n | n sorted 6 byte hash160 prefixes | n varint satoshi amounts ), base64."""
import sys, csv, gzip, base64, struct
from decimal import Decimal
B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
def h160(a):
    n = 0
    for c in a: n = n * 58 + B58.index(c)
    return n.to_bytes(25, 'big')[1:21]
rows = {}
for r in csv.DictReader(open(sys.argv[1])):
    k = int.from_bytes(h160(r['old_address'])[:6], 'big')
    rows[k] = rows.get(k, 0) + int(Decimal(r['new_balance']) * 100000000)
keys = sorted(rows)
out = bytearray(struct.pack('<I', len(keys)))
for k in keys: out += k.to_bytes(6, 'big')
for k in keys:
    v = rows[k]
    while True:
        b = v & 127; v >>= 7
        out.append(b | (128 if v else 0))
        if not v: break
open(sys.argv[2], 'w').write(base64.b64encode(gzip.compress(bytes(out), 9, mtime=0)).decode())
print(len(keys), 'entries', sum(rows.values()), 'sats')
