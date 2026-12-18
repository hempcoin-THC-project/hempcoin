import sys, struct, collections
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), 'shims')); sys.path.insert(1, __import__('os').path.join(__import__('os').path.dirname(__file__), '..'))
import parse_chainstate as p
d = open(sys.argv[1], 'rb').read()
i = 0
seg = {'2,700,001 to 3,031,500': (2700000, 3031500), 'above 3,031,500': (3031500, 10**9)}
miners = {k: collections.Counter() for k in seg}; blocks = {k: 0 for k in seg}
while i < len(d):
    (a,) = struct.unpack_from('<I', d, i); k = d[i+4:i+4+a]; i += 4 + a
    (b,) = struct.unpack_from('<I', d, i); v = d[i+4:i+4+b]; i += 4 + b
    if k[:1] != b'c' or len(k) != 33: continue
    r = p.Reader(v); r.varint(); code = r.varint()
    if not (code & 1): continue
    avail = [(code & 2) != 0, (code & 4) != 0]; mask = (code // 8) + (0 if (code & 6) else 1)
    while mask > 0:
        ch = r.byte(); avail += [bool(ch & (1 << q)) for q in range(8)]
        if ch: mask -= 1
    outs = [(p.decompress_amount(r.varint()), p.read_script(r)) for j, av in enumerate(avail) if av]
    h = r.varint()
    for name, (lo, hi) in seg.items():
        if lo < h <= hi:
            blocks[name] += 1
            amt, (kind, data) = outs[0]
            if kind == 'raw': kind, data = p.classify_raw(data)
            ad = p.addr(p.PUBKEY_PREFIX, data) if kind == 'p2pkh' else (p.addr(p.PUBKEY_PREFIX, p.hash160(data)) if kind == 'p2pk' else kind)
            miners[name][ad] += 1
for name in seg:
    print(f'{name}: {blocks[name]:,} unspent block rewards, {len(miners[name])} different receiving addresses')
    for ad, n in miners[name].most_common(6): print(f'   {ad}: {n:,} blocks ({100*n/blocks[name]:.1f}%)')
