#!/usr/bin/env python3
"""Build the THC genesis snapshot from the old Komodo THC chainstate.

Usage:
  python3 -I build_snapshot.py <chainstate dir> <out dir> [--locks locks.json] [--prefix 65]

The chainstate must be the old THC chain (the chain Komodo notarized) at block 3,031,022, hash
01be54d10337c4516a081e999bf7be3b2e60ee61349b12951d9b325ce8b6de54, the last block notarized in KMD
transaction c7e2ef4a3efd9e0cce8296b3597d7d7ffcdbe99307ec5382d7937d01d597051b. A chainstate at block
3,031,030 (the dexstats bootstrap) is also accepted: the builder applies the published undo of the
last 8 blocks (rollback_3031030_to_3031022.json) first. Any other chainstate is refused.

Rules (agreed with the project owner):
  1:1 balances. Every normal address keeps exactly what it held.
  P2PK coins move to the P2PKH address of the same key, so the same private key spends them.
  Rewards contract locks go back to the address that locked them.
  Pool coins are split pro rata across every remaining holder:
    the old exchange wallet, the reserve wallet, undelivered founders coins,
    the unlocked rewards pool, and any other contract coins.
  Total supply is conserved to the satoshi.
"""
import sys, os, json, hashlib, collections, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse_chainstate as p
import plyvel, base58

REWARDS_CC = 'RTsRBYL1HSvMoE3qtBJkyiswdVaWkm8YTK'
POOL_ADDRESSES = {
    'RUnfj9pL61JP8vmutEMPhXbLuWKpc9tP4K': 'old exchange wallet',
    'RA6WdYZoMYtuB2sbdDxnYGdaVzZ5gCEdU4': 'Reserve wallet',
}
LOCK_MARKER_FEE = 10000
OUTPUTS_PER_BLOCK = 4500    # most outputs in one block: block sigop cost limit is 20000 (4 per P2PKH output), weight 2M
SNAPSHOT_BLOCKS = 229       # the snapshot always fills blocks 1 to 229, so the launch heights never change
SNAPSHOT_HEIGHT = 3031022
SNAPSHOT_HASH = '01be54d10337c4516a081e999bf7be3b2e60ee61349b12951d9b325ce8b6de54'
ROLLBACK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rollback_3031030_to_3031022.json')


def h160_from_old(addr):
    raw = base58.b58decode_check(addr)
    return raw[1:]


def sha256d(b):
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()


def varint(n):
    if n < 0xfd: return bytes([n])
    if n <= 0xffff: return b'\xfd' + n.to_bytes(2, 'little')
    if n <= 0xffffffff: return b'\xfe' + n.to_bytes(4, 'little')
    return b'\xff' + n.to_bytes(8, 'little')


def script_num(n):
    """CScript() << n, the way Bitcoin Core pushes an int64."""
    if n == 0: return b'\x00'
    if n == -1 or 1 <= n <= 16: return bytes([0x50 + n])
    neg = n < 0; a = abs(n); out = bytearray()
    while a: out.append(a & 0xff); a >>= 8
    if out[-1] & 0x80: out.append(0x80 if neg else 0)
    elif neg: out[-1] |= 0x80
    return bytes([len(out)]) + bytes(out)


def p2pkh(h): return b'\x76\xa9\x14' + h + b'\x88\xac'
def p2sh(h): return b'\xa9\x14' + h + b'\x87'


def coinbase_txid(height, outs):
    script_sig = script_num(height) + b'\x00'
    tx = (2).to_bytes(4, 'little') + varint(1) + b'\x00' * 32 + b'\xff\xff\xff\xff'
    tx += varint(len(script_sig)) + script_sig + (0xfffffffe).to_bytes(4, 'little')
    tx += varint(len(outs))
    for amt, spk in outs:
        tx += amt.to_bytes(8, 'little') + varint(len(spk)) + spk
    tx += (height - 1).to_bytes(4, 'little')
    return sha256d(tx)[::-1].hex()


def scan(path, any_tip=False):
    db = plyvel.DB(path, create_if_missing=False)
    best = (db.get(b'B') or b'')[::-1].hex()
    rollback = None
    if best != SNAPSHOT_HASH and not any_tip:
        rb = json.load(open(ROLLBACK_FILE))
        if best != rb['from_block']['hash']:
            db.close()
            raise SystemExit(f'This chainstate ends at block {best}. It must end at THC block {SNAPSHOT_HEIGHT} '
                             f'({SNAPSHOT_HASH}) or at the bootstrap tip {rb["from_block"]["hash"]}.')
        rollback = rb
        print(f'Chainstate is at block {rb["from_block"]["height"]}: undoing blocks back to {SNAPSHOT_HEIGHT}', file=sys.stderr)
    else:
        print(f'Chainstate best block {best}', file=sys.stderr)
    utxos = []
    for k, v in db.iterator(prefix=b'c'):
        if len(k) != 33: continue
        txid = k[1:][::-1].hex()
        r = p.Reader(v); r.varint(); code = r.varint()
        avail = [(code & 2) != 0, (code & 4) != 0]
        mask = (code // 8) + (0 if (code & 6) else 1)
        while mask > 0:
            ch = r.byte(); avail += [bool(ch & (1 << q)) for q in range(8)]
            if ch: mask -= 1
        outs = [(i, p.decompress_amount(r.varint()), p.read_script(r)) for i, a in enumerate(avail) if a]
        h = r.varint()
        for i, amt, (kind, data) in outs:
            if kind == 'raw':
                k2, d2 = p.classify_raw(data)
                kind, data = (k2, data if k2 in ('cc', 'other') else d2)
            utxos.append((txid, i, amt, kind, data, h))
    db.close()
    if rollback:
        gone = set(rollback['remove']); n0 = len(utxos)
        utxos = [u for u in utxos if f'{u[0]}:{u[1]}' not in gone]
        removed = n0 - len(utxos)
        for r in rollback['restore']:
            raw = bytes.fromhex(r['script'])
            k2, d2 = p.classify_raw(raw)
            utxos.append((r['txid'], r['vout'], r['amount'], k2, raw if k2 in ('cc', 'other') else d2, r['height']))
        print(f'Undo applied: {removed} outputs removed, {len(rollback["restore"])} restored', file=sys.stderr)
    return utxos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('chainstate'); ap.add_argument('out')
    ap.add_argument('--locks', help='json {"txid:vout": "old R address of the locker"} for locks without a marker')
    ap.add_argument('--prefix', type=int, default=65)
    ap.add_argument('--any-tip', action='store_true', help='analysis only: accept a chainstate at any block')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    extra_locks = json.load(open(a.locks)) if a.locks else {}

    utxos = scan(a.chainstate, a.any_tip)
    total_in = sum(u[2] for u in utxos)
    by_tx = collections.defaultdict(dict)
    for txid, i, amt, kind, data, h in utxos:
        by_tx[txid][i] = (amt, kind, data)

    bal = collections.Counter()      # ('pkh'|'sh', hash160) -> sats
    pool = collections.Counter()     # reason -> sats
    refunds = []
    unknown = []
    for txid, i, amt, kind, data, h in utxos:
        if kind == 'p2pkh':
            key = ('pkh', data)
        elif kind == 'p2pk':
            key = ('pkh', p.hash160(data))
        elif kind == 'p2sh':
            key = ('sh', data)
        elif kind == 'cc':
            cc_addr = p.addr(60, p.hash160(data))
            owner = None
            if cc_addr == REWARDS_CC:
                mk = by_tx[txid].get(i + 1)
                if i == 0 and mk and mk[1] == 'p2pk' and mk[0] == LOCK_MARKER_FEE:
                    owner = p.hash160(mk[2])
                if f'{txid}:{i}' in extra_locks:
                    owner = h160_from_old(extra_locks[f'{txid}:{i}'])
            if owner is not None and p.addr(60, owner) != 'RMgye9jeczNjQx9Uzq8no8pTLiCSwuHwkz':
                key = ('pkh', owner)
                refunds.append((txid, i, amt, p.addr(60, owner)))
            else:
                pool['rewards pool' if cc_addr == REWARDS_CC else 'contract ' + cc_addr] += amt
                continue
        else:
            unknown.append((txid, i, amt, kind))
            pool['nonstandard'] += amt
            continue
        bal[key] += amt

    for old, why in POOL_ADDRESSES.items():
        k = ('pkh', h160_from_old(old))
        pool[why] += bal.pop(k, 0)

    pool_total = sum(pool.values())
    holders_total = sum(bal.values())
    # Largest remainder split so the result is exact to the satoshi.
    keys = sorted(bal)
    shares = {}; rema = []
    given = 0
    for k in keys:
        num = bal[k] * pool_total
        q, r = divmod(num, holders_total)
        shares[k] = q; given += q; rema.append((r, k))
    left = pool_total - given
    rema.sort(key=lambda x: (-x[0], x[1]))
    for r, k in rema[:left]:
        shares[k] += 1
    final = {k: bal[k] + shares[k] for k in keys}
    total_out = sum(final.values())
    assert total_out == total_in, (total_out, total_in)

    # Outputs in a fixed order: largest first, ties by script.
    outs = []
    for k in keys:
        spk = p2pkh(k[1]) if k[0] == 'pkh' else p2sh(k[1])
        outs.append((final[k], spk, k))
    outs.sort(key=lambda o: (-o[0], o[1]))

    per_block = -(-len(outs) // SNAPSHOT_BLOCKS)
    assert per_block <= OUTPUTS_PER_BLOCK, per_block
    blocks = [outs[x:x + per_block] for x in range(0, len(outs), per_block)]
    assert len(blocks) == SNAPSHOT_BLOCKS, len(blocks)
    txids = []
    with open(os.path.join(a.out, 'thc_snapshot.txt'), 'w') as f:
        for n, chunk in enumerate(blocks, start=1):
            for amt, spk, k in chunk:
                f.write(f'{n} {amt} {spk.hex()}\n')
            txids.append(coinbase_txid(n, [(amt, spk) for amt, spk, k in chunk]))

    def new_addr(k):
        ver = a.prefix if k[0] == 'pkh' else 85
        return base58.b58encode_check(bytes([ver]) + k[1]).decode()

    with open(os.path.join(a.out, 'genesis_balances.csv'), 'w') as f:
        f.write('old_address,new_address,old_balance,migration_bonus,new_balance\n')
        for amt, spk, k in outs:
            oldv = 60 if k[0] == 'pkh' else 85
            old = base58.b58encode_check(bytes([oldv]) + k[1]).decode()
            f.write(f'{old},{new_addr(k)},{bal[k]/1e8:.8f},{shares[k]/1e8:.8f},{amt/1e8:.8f}\n')

    hdr = ['// Generated by the THC snapshot builder. Do not edit by hand.',
           '#ifndef THC_SNAPSHOT_H', '#define THC_SNAPSHOT_H',
           f'#define THC_PUBKEY_PREFIX {a.prefix}',
           '#ifndef THC_GENESIS_NONCE', '#define THC_GENESIS_NONCE 0', '#endif',
           f'#define THC_SNAPSHOT_LAST_BLOCK {len(blocks)}',
           '#define THC_SNAPSHOT_COINBASES std::vector<uint256>{ \\']
    hdr += [f'    uint256{{"{t}"}}, \\' for t in txids]
    hdr += ['}', '#endif', '']
    open(os.path.join(a.out, 'thc_snapshot.h'), 'w').write('\n'.join(hdr))

    snap_sha = hashlib.sha256(open(os.path.join(a.out, 'thc_snapshot.txt'), 'rb').read()).hexdigest()
    summary = {
        'old_chain_total_thc': total_in / 1e8,
        'new_genesis_total_thc': total_out / 1e8,
        'holder_addresses': len(final),
        'snapshot_blocks': len(blocks),
        'pool_thc': {k: v / 1e8 for k, v in pool.items()},
        'pool_total_thc': pool_total / 1e8,
        'holders_balance_before_bonus_thc': holders_total / 1e8,
        'bonus_multiplier': (holders_total + pool_total) / holders_total,
        'lock_refunds': [{'txid': t, 'vout': i, 'thc': amt / 1e8, 'to': o} for t, i, amt, o in refunds],
        'nonstandard_outputs': len(unknown),
        'snapshot_file_sha256': snap_sha,
        'address_prefix_byte': a.prefix,
    }
    json.dump(summary, open(os.path.join(a.out, 'summary.json'), 'w'), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != 'lock_refunds'}, indent=1))
    print('lock refunds:', len(refunds))


if __name__ == '__main__':
    main()
