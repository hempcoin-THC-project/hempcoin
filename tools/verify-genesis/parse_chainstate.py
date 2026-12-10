#!/usr/bin/env python3
"""Read a Komodo (Zcash era, per txid CCoins) chainstate LevelDB and build a balance snapshot.

Usage: python3 -I parse_chainstate.py <chainstate_dir> <out_prefix>
Writes <out_prefix>_balances.csv, <out_prefix>_other.csv and prints a summary.
"""
import sys, hashlib, csv, collections
import plyvel, base58

PUBKEY_PREFIX = 60   # R addresses (from THC iguana config pubval)
P2SH_PREFIX = 85     # p2shval
P = 2**256 - 2**32 - 977  # secp256k1 field prime


def ripemd160(b):
    try:
        return hashlib.new('ripemd160', b).digest()
    except ValueError:
        from Crypto.Hash import RIPEMD160
        return RIPEMD160.new(b).digest()


def hash160(b):
    return ripemd160(hashlib.sha256(b).digest())


def addr(prefix, h20):
    return base58.b58encode_check(bytes([prefix]) + h20).decode()


class Reader:
    def __init__(self, b):
        self.b, self.i = b, 0

    def byte(self):
        v = self.b[self.i]; self.i += 1; return v

    def take(self, n):
        v = self.b[self.i:self.i + n]
        if len(v) != n:
            raise ValueError('short read')
        self.i += n; return v

    def varint(self):  # Bitcoin VARINT (MSB base 128, +1 continuation)
        n = 0
        while True:
            c = self.byte()
            n = (n << 7) | (c & 0x7F)
            if c & 0x80:
                n += 1
            else:
                return n


def decompress_amount(x):
    if x == 0:
        return 0
    x -= 1
    e = x % 10; x //= 10
    if e < 9:
        d = (x % 9) + 1; x //= 9; n = x * 10 + d
    else:
        n = x + 1
    while e > 0:
        n *= 10; e -= 1
    return n


def decompress_pubkey(code, x32):
    x = int.from_bytes(x32, 'big')
    y2 = (pow(x, 3, P) + 7) % P
    y = pow(y2, (P + 1) // 4, P)
    if (y & 1) != (code & 1):  # code 4 = even, 5 = odd
        y = P - y
    return b'\x04' + x32 + y.to_bytes(32, 'big')


def read_script(r):
    n = r.varint()
    if n == 0:
        return ('p2pkh', r.take(20))
    if n == 1:
        return ('p2sh', r.take(20))
    if n in (2, 3):
        return ('p2pk', bytes([n]) + r.take(32))
    if n in (4, 5):
        return ('p2pk', decompress_pubkey(n, r.take(32)))
    return ('raw', r.take(n - 6))


def classify_raw(s):
    # standard templates that the compressor did not catch
    if len(s) == 25 and s[0] == 0x76 and s[1] == 0xa9 and s[2] == 0x14 and s[23] == 0x88 and s[24] == 0xac:
        return 'p2pkh', s[3:23]
    if len(s) == 23 and s[0] == 0xa9 and s[1] == 0x14 and s[22] == 0x87:
        return 'p2sh', s[2:22]
    if len(s) in (35, 67) and s[0] == len(s) - 2 and s[-1] == 0xac:
        return 'p2pk', s[1:-1]
    if s and s[-1] == 0xcc:
        return 'cc', None
    if 0xcc in s:
        return 'cc', None
    return 'other', None


def main(path, out):
    db = plyvel.DB(path, create_if_missing=False)
    best = db.get(b'B')
    balances = collections.Counter()
    utxos = collections.Counter()
    other = []
    totals = collections.Counter()
    ntx = 0; nout = 0; errors = 0; max_height = 0
    for k, v in db.iterator(prefix=b'c'):
        if len(k) != 33:
            continue
        txid = k[1:][::-1].hex()
        ntx += 1
        try:
            r = Reader(v)
            r.varint()  # version
            code = r.varint()
            avail = [(code & 2) != 0, (code & 4) != 0]
            mask = (code // 8) + (0 if (code & 6) else 1)
            while mask > 0:
                ch = r.byte()
                avail += [bool(ch & (1 << p)) for p in range(8)]
                if ch:
                    mask -= 1
            outs = []
            for i, a in enumerate(avail):
                if a:
                    amt = decompress_amount(r.varint())
                    outs.append((i, amt, read_script(r)))
            height = r.varint()
            max_height = max(max_height, height)
        except Exception:
            errors += 1
            continue
        for i, amt, (kind, data) in outs:
            nout += 1
            if kind == 'raw':
                kind, data = classify_raw(data)
            if kind == 'p2pkh':
                a = addr(PUBKEY_PREFIX, data)
            elif kind == 'p2sh':
                a = addr(P2SH_PREFIX, data)
            elif kind == 'p2pk':
                a = addr(PUBKEY_PREFIX, hash160(data))
            else:
                a = None
            totals[kind] += amt
            if a:
                balances[a] += amt; utxos[a] += 1
            else:
                other.append((txid, i, kind, amt, height))
    db.close()

    rows = sorted(balances.items(), key=lambda x: -x[1])
    with open(out + '_balances.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['address', 'satoshis', 'thc', 'utxos'])
        for a, s in rows:
            w.writerow([a, s, f'{s/1e8:.8f}', utxos[a]])
    with open(out + '_other.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['txid', 'vout', 'kind', 'satoshis', 'thc', 'height'])
        for t in sorted(other, key=lambda x: -x[3]):
            w.writerow([t[0], t[1], t[2], t[3], f'{t[3]/1e8:.8f}', t[4]])

    total = sum(totals.values())
    print('best block      ', best[::-1].hex() if best else None)
    print('max coin height ', max_height)
    print('transactions    ', ntx, ' outputs', nout, ' parse errors', errors)
    print('addresses       ', len(balances))
    for kind, s in totals.most_common():
        print(f'  {kind:7s} {s/1e8:>20,.8f}')
    print(f'TOTAL transparent {total/1e8:,.8f}')
    print('top 15:')
    for a, s in rows[:15]:
        print(f'  {a} {s/1e8:>18,.8f}  ({s/total*100:.2f}%)')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
