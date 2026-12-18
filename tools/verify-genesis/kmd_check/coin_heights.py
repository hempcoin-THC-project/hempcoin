import sys, struct, collections
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), 'shims')); sys.path.insert(1, __import__('os').path.join(__import__('os').path.dirname(__file__), '..'))
import parse_chainstate as p
d = open(sys.argv[1], 'rb').read()
i = 0; buckets = collections.Counter(); notary = []; top = []
NOTARY = 'RXL3YXG2ceaB6C5hfJcN4fvmLH2C34knhA'
while i < len(d):
    (a,) = struct.unpack_from('<I', d, i); k = d[i+4:i+4+a]; i += 4 + a
    (b,) = struct.unpack_from('<I', d, i); v = d[i+4:i+4+b]; i += 4 + b
    if k[:1] != b'c' or len(k) != 33: continue
    r = p.Reader(v); r.varint(); code = r.varint()
    avail = [(code & 2) != 0, (code & 4) != 0]; mask = (code // 8) + (0 if (code & 6) else 1)
    while mask > 0:
        ch = r.byte(); avail += [bool(ch & (1 << q)) for q in range(8)]
        if ch: mask -= 1
    outs = []
    for j, av in enumerate(avail):
        if av: outs.append((p.decompress_amount(r.varint()), p.read_script(r)))
    h = r.varint()
    buckets[h // 50000] += 1
    for amt, (kind, data) in outs:
        if kind == 'raw': kind, data = p.classify_raw(data)
        addr = p.addr(p.PUBKEY_PREFIX, data) if kind == 'p2pkh' else (p.addr(p.PUBKEY_PREFIX, p.hash160(data)) if kind == 'p2pk' else None)
        if addr == NOTARY: notary.append(h)
    top.append(h)
top.sort()
print('coins created per 50,000 blocks (transactions with unspent outputs):')
for k in sorted(buckets): print(f'  {k*50000:>9,} to {k*50000+49999:>9,}: {buckets[k]:,}')
print('highest 12 creation heights:', top[-12:])
print('notary address coins:', len(notary), 'heights min/max', (min(notary), max(notary)) if notary else None)
print('notary coins above 3,031,172:', sum(1 for x in notary if x > 3031172))
import bisect
notary.sort()
def near(lo, hi): return [x for x in notary[bisect.bisect_left(notary, lo):bisect.bisect_right(notary, hi)]]
for lo, hi, label in [(3005340, 3005430, 'June 2025 KMD records 3,005,352 to 3,005,408'), (3025500, 3025530, 'Nov 2025 KMD records 3,025,508 to 3,025,512'), (3031160, 3031200, 'Jan 4 2026 KMD record 3,031,172'), (3093000, 3093600, 'last notary coins')]:
    print(label, '->', near(lo, hi)[:30])
print('notary coin heights above 3,030,000:', [x for x in notary if x > 3030000][:60])
