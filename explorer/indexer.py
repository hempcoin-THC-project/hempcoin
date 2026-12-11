#!/usr/bin/env python3
"""THC explorer indexer.

Reads blocks from a THC node over RPC and keeps a small SQLite index:
blocks, transactions, address balances and history, jackpots, and how many
migrated snapshot coins have been claimed (moved or staked).

Run next to the node:  python3 indexer.py --db thc.db --rpc http://user:pass@127.0.0.1:36778
It follows the tip forever and rolls back cleanly on a reorg.
"""
import argparse, base64, hashlib, json, sqlite3, sys, time, urllib.request
from decimal import Decimal

SNAPSHOT_LAST_BLOCK = 229
PUBKEY_PREFIX = 65
P2SH_PREFIX = 85
SATS = 100_000_000
B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'

SCHEMA = '''
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS blocks(height INTEGER PRIMARY KEY, hash TEXT UNIQUE, prev TEXT, time INTEGER,
  ntx INTEGER, size INTEGER, pos INTEGER, kind TEXT, reward INTEGER, minted INTEGER, staker TEXT);
CREATE TABLE IF NOT EXISTS txs(txid TEXT PRIMARY KEY, height INTEGER, idx INTEGER, vin INTEGER, vout INTEGER,
  value_out INTEGER, fee INTEGER, kind TEXT);
CREATE INDEX IF NOT EXISTS txs_h ON txs(height);
CREATE TABLE IF NOT EXISTS addr_tx(addr TEXT, txid TEXT, height INTEGER, delta INTEGER);
CREATE INDEX IF NOT EXISTS addr_tx_a ON addr_tx(addr, height);
CREATE INDEX IF NOT EXISTS addr_tx_h ON addr_tx(height);
CREATE TABLE IF NOT EXISTS addresses(addr TEXT PRIMARY KEY, balance INTEGER, received INTEGER, sent INTEGER,
  ntx INTEGER, first_h INTEGER, last_h INTEGER, snapshot INTEGER DEFAULT 0, genesis INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS addresses_bal ON addresses(balance);
CREATE TABLE IF NOT EXISTS claims(height INTEGER, addr TEXT, amount INTEGER);
CREATE INDEX IF NOT EXISTS claims_h ON claims(height);
CREATE INDEX IF NOT EXISTS claims_a ON claims(addr);
CREATE INDEX IF NOT EXISTS addresses_snap ON addresses(snapshot, genesis);
CREATE TABLE IF NOT EXISTS utxos(txid TEXT, vout INTEGER, addr TEXT, value INTEGER, height INTEGER, cb INTEGER, script TEXT, spent_height INTEGER, PRIMARY KEY(txid, vout));
CREATE INDEX IF NOT EXISTS utxos_a ON utxos(addr, spent_height);
'''


def b58check(payload):
    data = payload + hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    n = int.from_bytes(data, 'big'); s = ''
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return '1' * (len(data) - len(data.lstrip(b'\0'))) + s


def b58decode_check(s):
    n = 0
    for c in s: n = n * 58 + B58.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, 'big')
    raw = b'\0' * (len(s) - len(s.lstrip('1'))) + raw
    body, chk = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] != chk: raise ValueError('bad checksum')
    return body


def hash160(b): return hashlib.new('ripemd160', hashlib.sha256(b).digest()).digest()


def old_to_new(addr):
    """Old Komodo era R (or b) address to the new T address of the same key."""
    body = b58decode_check(addr)
    ver = {60: PUBKEY_PREFIX, 85: P2SH_PREFIX}.get(body[0])
    if ver is None or len(body) != 21: raise ValueError('not an old THC address')
    return b58check(bytes([ver]) + body[1:])


def spk_address(spk):
    if 'address' in spk: return spk['address']
    if spk.get('type') == 'pubkey':
        pub = bytes.fromhex(spk['asm'].split()[0])
        return b58check(bytes([PUBKEY_PREFIX]) + hash160(pub))
    return None


def sats(v): return int((Decimal(str(v)) * SATS).to_integral_value())


class RPC:
    def __init__(self, url):
        u = urllib.parse.urlparse(url)
        self.url = f'{u.scheme}://{u.hostname}:{u.port}{u.path or "/"}'
        self.auth = 'Basic ' + base64.b64encode(f'{u.username}:{u.password}'.encode()).decode()

    def __call__(self, method, *params):
        req = urllib.request.Request(self.url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                     {'Authorization': self.auth, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=600) as r:
            res = json.loads(r.read(), parse_float=Decimal)
        if res.get('error'): raise RuntimeError(res['error'])
        return res['result']


def connect(path):
    db = sqlite3.connect(path)
    db.execute('PRAGMA journal_mode=WAL'); db.execute('PRAGMA synchronous=NORMAL')
    db.executescript(SCHEMA)
    return db


def add_delta(cur, deltas, addr, txid, height, d):
    key = (addr, txid)
    deltas[key] = deltas.get(key, 0) + d


def index_block(db, rpc, height):
    bh = rpc('getblockhash', height)
    blk = rpc('getblock', bh, 3)
    info = rpc('getthcblockinfo', height)
    cur = db.cursor()
    deltas = {}
    minted = 0
    staker = None
    pos = 1 if blk.get('flags', '').startswith('proof-of-stake') else 0
    for idx, tx in enumerate(blk['tx']):
        vin_sum = 0; vout_sum = 0
        coinbase = 'coinbase' in tx['vin'][0]
        for vi in tx['vin']:
            if 'coinbase' in vi: continue
            po = vi.get('prevout')
            if not po: continue
            v = sats(po['value']); vin_sum += v
            a = spk_address(po['scriptPubKey'])
            cur.execute('UPDATE utxos SET spent_height=? WHERE txid=? AND vout=?', (height, vi['txid'], vi['vout']))
            if a:
                add_delta(cur, deltas, a, tx['txid'], height, -v)
                if po.get('height', 10**9) <= SNAPSHOT_LAST_BLOCK:
                    cur.execute('INSERT INTO claims VALUES(?,?,?)', (height, a, v))
        for vo in tx['vout']:
            v = sats(vo['value']); vout_sum += v
            a = spk_address(vo['scriptPubKey'])
            if a and v:
                cur.execute('INSERT OR REPLACE INTO utxos VALUES(?,?,?,?,?,?,?,NULL)',
                            (tx['txid'], vo['n'], a, v, height, 1 if (coinbase or (pos and idx == 1)) else 0, vo['scriptPubKey']['hex']))
            if a and v:
                add_delta(cur, deltas, a, tx['txid'], height, v)
                if pos and idx == 1 and staker is None: staker = a
            elif a and coinbase and height <= SNAPSHOT_LAST_BLOCK:
                pass
        if coinbase or (pos and idx == 1):
            kind = 'coinbase' if coinbase else 'coinstake'
            fee = 0
        else:
            kind = 'tx'; fee = vin_sum - vout_sum
        minted += vout_sum - vin_sum if kind != 'tx' else 0
        cur.execute('INSERT OR REPLACE INTO txs VALUES(?,?,?,?,?,?,?,?)',
                    (tx['txid'], height, idx, len(tx['vin']), len(tx['vout']), vout_sum, fee, kind))
    # Fees are moved, not minted: take them back out of the coinbase or coinstake total.
    fees = sum(r[0] for r in cur.execute('SELECT fee FROM txs WHERE height=?', (height,)))
    minted -= fees
    for (a, txid), d in deltas.items():
        cur.execute('INSERT INTO addr_tx VALUES(?,?,?,?)', (a, txid, height, d))
        r = cur.execute('SELECT balance FROM addresses WHERE addr=?', (a,)).fetchone()
        rec, snt = (d, 0) if d > 0 else (0, -d)
        if r is None:
            snap = height <= SNAPSHOT_LAST_BLOCK
            cur.execute('INSERT INTO addresses VALUES(?,?,?,?,?,?,?,?,?)', (a, d, rec, snt, 1, height, height, 1 if snap else 0, d if snap else 0))
        else:
            cur.execute('UPDATE addresses SET balance=balance+?, received=received+?, sent=sent+?, ntx=ntx+1, last_h=? WHERE addr=?',
                        (d, rec, snt, height, a))
            if height <= SNAPSHOT_LAST_BLOCK:
                cur.execute('UPDATE addresses SET snapshot=1, genesis=genesis+? WHERE addr=?', (d, a))
    cur.execute('INSERT OR REPLACE INTO blocks VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                (height, bh, blk.get('previousblockhash'), blk['time'], len(blk['tx']), blk['size'], pos,
                 info['kind'], sats(info['reward']), minted, staker))
    db.commit()


def rollback(db, height):
    """Undo every block above height."""
    cur = db.cursor()
    for a, d, cnt in cur.execute('SELECT addr, SUM(delta), COUNT(*) FROM addr_tx WHERE height>? GROUP BY addr', (height,)).fetchall():
        rec = sum(x[0] for x in cur.execute('SELECT delta FROM addr_tx WHERE addr=? AND height>? AND delta>0', (a, height)))
        cur.execute('UPDATE addresses SET balance=balance-?, received=received-?, sent=sent-(?), ntx=ntx-? WHERE addr=?',
                    (d, rec, rec - d, cnt, a))
    cur.execute('DELETE FROM addr_tx WHERE height>?', (height,))
    cur.execute('DELETE FROM addresses WHERE first_h>?', (height,))
    cur.execute('UPDATE addresses SET last_h=(SELECT MAX(height) FROM addr_tx WHERE addr_tx.addr=addresses.addr) WHERE last_h>?', (height,))
    cur.execute('DELETE FROM claims WHERE height>?', (height,))
    cur.execute('DELETE FROM utxos WHERE height>?', (height,))
    cur.execute('UPDATE utxos SET spent_height=NULL WHERE spent_height>?', (height,))
    cur.execute('DELETE FROM txs WHERE height>?', (height,))
    cur.execute('DELETE FROM blocks WHERE height>?', (height,))
    db.commit()


def sync(db, rpc, once=False):
    while True:
        tip = rpc('getblockcount')
        last = db.execute('SELECT MAX(height) FROM blocks').fetchone()[0]
        last = 0 if last is None else last
        # Reorg check: walk back until our stored hash matches the node.
        while last >= 1:
            ours = db.execute('SELECT hash FROM blocks WHERE height=?', (last,)).fetchone()[0]
            if last <= tip and rpc('getblockhash', last) == ours: break
            print('reorg, rolling back block', last, flush=True)
            rollback(db, last - 1); last -= 1
        for h in range(last + 1, tip + 1):
            index_block(db, rpc, h)
            if h % 50 == 0 or h == tip: print('indexed', h, flush=True)
        if once: return
        time.sleep(5)


if __name__ == '__main__':
    import urllib.parse
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default='thc.db')
    ap.add_argument('--rpc', default='http://thc:thc@127.0.0.1:36778')
    ap.add_argument('--once', action='store_true', help='index to the tip and exit')
    ap.add_argument('--snapshot-last', type=int, default=None, help='last snapshot block (default 229, or 2 on the testnet)')
    ap.add_argument('--network', choices=['main', 'test'], default='main', help='test = Seedling public testnet')
    a = ap.parse_args()
    if a.network == 'test':
        PUBKEY_PREFIX = 127; SNAPSHOT_LAST_BLOCK = 2
    if a.snapshot_last is not None:
        SNAPSHOT_LAST_BLOCK = a.snapshot_last
    sync(connect(a.db), RPC(a.rpc), once=a.once)
