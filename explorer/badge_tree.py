#!/usr/bin/env python3
"""Merkle tree for the HempCoin OG badges.

Leaf = keccak256(keccak256(abi.encode(address hash160, uint8 tier))), pairs hashed sorted.
Tier 1: every address in the THC genesis snapshot. Tier 2: addresses untouched since 2019.

Build:  python3 badge_tree.py build genesis_balances.csv dormant_since_2019.txt badge_tree.bin
Proof:  python3 badge_tree.py proof badge_tree.bin <T address>
"""
import csv, hashlib, struct, sys
from Crypto.Hash import keccak

B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def k256(b):
    return keccak.new(digest_bits=256, data=b).digest()


def h160_of(addr):
    n = 0
    for c in addr: n = n * 58 + B58.index(c)
    raw = n.to_bytes(25, 'big')
    if hashlib.sha256(hashlib.sha256(raw[:21]).digest()).digest()[:4] != raw[21:]:
        raise ValueError('bad address checksum')
    return raw[1:21]


def leaf(h160, tier):
    return k256(k256(b'\0' * 12 + h160 + b'\0' * 31 + bytes([tier])))


def pair(a, b):
    return k256(a + b) if a < b else k256(b + a)


def build(leaves):
    levels = [sorted(leaves)]
    while len(levels[-1]) > 1:
        cur, nxt = levels[-1], []
        for i in range(0, len(cur), 2):
            nxt.append(pair(cur[i], cur[i + 1]) if i + 1 < len(cur) else cur[i])
        levels.append(nxt)
    return levels


def save(levels, path):
    with open(path, 'wb') as f:
        f.write(struct.pack('<I', len(levels)))
        for lv in levels: f.write(struct.pack('<I', len(lv)))
        for lv in levels: f.write(b''.join(lv))


class Tree:
    """Reads the tree file into one buffer (about 66 MB) and slices on demand."""
    def __init__(self, path):
        self.data = open(path, 'rb').read()
        n = struct.unpack_from('<I', self.data)[0]
        self.sizes = struct.unpack_from(f'<{n}I', self.data, 4)
        self.offs, off = [], 4 + 4 * n
        for sz in self.sizes:
            self.offs.append(off); off += 32 * sz
        self.root = self.node(n - 1, 0)

    def node(self, lv, i):
        o = self.offs[lv] + 32 * i
        return self.data[o:o + 32]

    def proof(self, h160, tier):
        lf = leaf(h160, tier)
        lo, hi = 0, self.sizes[0]
        while lo < hi:
            mid = (lo + hi) // 2
            if self.node(0, mid) < lf: lo = mid + 1
            else: hi = mid
        if lo >= self.sizes[0] or self.node(0, lo) != lf:
            return None
        out, i = [], lo
        for lv in range(len(self.sizes) - 1):
            sib = i ^ 1
            if sib < self.sizes[lv]: out.append(self.node(lv, sib))
            i //= 2
        return out

    def verify(self, h160, tier, proof):
        h = leaf(h160, tier)
        for p in proof: h = pair(h, p)
        return h == self.root


def main():
    if len(sys.argv) >= 5 and sys.argv[1] == 'build':
        leaves = []
        with open(sys.argv[2]) as f:
            for r in csv.DictReader(f):
                leaves.append(leaf(h160_of(r['new_address']), 1))
        dormant = open(sys.argv[3]).read().split()
        for a in dormant: leaves.append(leaf(h160_of(a), 2))
        levels = build(leaves)
        save(levels, sys.argv[4])
        print(f'leaves {len(leaves)}  (tier 1: {len(leaves) - len(dormant)}, tier 2: {len(dormant)})')
        print('root 0x' + levels[-1][0].hex())
    elif len(sys.argv) >= 4 and sys.argv[1] == 'proof':
        t = Tree(sys.argv[2]); h = h160_of(sys.argv[3])
        for tier in (1, 2):
            p = t.proof(h, tier)
            print(f'tier {tier}:', 'not eligible' if p is None else '[' + ','.join('"0x' + x.hex() + '"' for x in p) + ']')
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
