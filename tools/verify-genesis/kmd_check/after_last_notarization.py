import sys, struct, collections
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), 'shims')); sys.path.insert(1, __import__('os').path.join(__import__('os').path.dirname(__file__), '..'))
import parse_chainstate as p
d = open(sys.argv[1], 'rb').read()
i = 0
CUT = 3031500
after_val = 0; after_cb_val = 0; after_n = 0; after_cb_n = 0
who = collections.Counter(); who_n = collections.Counter(); amounts = collections.Counter()
before_val = 0
while i < len(d):
    (a,) = struct.unpack_from('<I', d, i); k = d[i+4:i+4+a]; i += 4 + a
    (b,) = struct.unpack_from('<I', d, i); v = d[i+4:i+4+b]; i += 4 + b
    if k[:1] != b'c' or len(k) != 33: continue
    r = p.Reader(v); r.varint(); code = r.varint(); cb = code & 1
    avail = [(code & 2) != 0, (code & 4) != 0]; mask = (code // 8) + (0 if (code & 6) else 1)
    while mask > 0:
        ch = r.byte(); avail += [bool(ch & (1 << q)) for q in range(8)]
        if ch: mask -= 1
    outs = [(p.decompress_amount(r.varint()), p.read_script(r)) for j, av in enumerate(avail) if av]
    h = r.varint()
    tot = sum(x[0] for x in outs)
    if h > CUT:
        after_val += tot; after_n += 1
        if cb: after_cb_val += tot; after_cb_n += 1
        for amt, (kind, data) in outs:
            if kind == 'raw': kind, data = p.classify_raw(data)
            ad = p.addr(p.PUBKEY_PREFIX, data) if kind == 'p2pkh' else (p.addr(p.PUBKEY_PREFIX, p.hash160(data)) if kind == 'p2pk' else kind)
            who[ad] += amt; who_n[ad] += 1
            if cb: amounts[amt] += 1
    else:
        before_val += tot
print(f'unspent coins created above block {CUT:,}: {after_n:,} transactions, {after_val/1e8:,.8f} THC')
print(f'  of which block rewards (coinbase): {after_cb_n:,} transactions, {after_cb_val/1e8:,.8f} THC')
print(f'unspent coins created at or below {CUT:,}: {before_val/1e8:,.8f} THC')
print('top receivers above the cut:')
for ad, s in who.most_common(8): print(f'  {ad} {s/1e8:,.8f} THC in {who_n[ad]:,} outputs')
print('most common block reward amounts:', [(a/1e8, n) for a, n in amounts.most_common(5)])
