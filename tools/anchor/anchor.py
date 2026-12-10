#!/usr/bin/env python3
"""Anchor THC to Bitcoin.

Every run takes a THC block that is already final (deeper than the 500 block sync checkpoint),
and writes its height and hash into a Bitcoin transaction as a 40 byte OP_RETURN:

    b'THCA' + height (4 bytes, little endian) + block hash (32 bytes, internal byte order)

Run it from cron every few hours. It needs a THC node and a funded Bitcoin Core wallet (a few
dollars of BTC covers years of anchors). Results are appended to anchors.txt in the format the
node reads with -anchorfile:  <height> <block hash> <bitcoin txid>

Usage: anchor.py --thc http://user:pass@127.0.0.1:36778 --btc http://user:pass@127.0.0.1:8332/wallet/anchor
"""
import argparse, base64, json, struct, sys, urllib.request
from urllib.parse import urlparse

MAGIC = b'THCA'
DEPTH = 600          # deeper than the node's 500 block sync checkpoint, so it can never be reorganized
FEE_RATE = 2         # sat/vB, raise when Bitcoin fees are high


def rpc(url, method, *params):
    u = urlparse(url)
    req = urllib.request.Request(f'{u.scheme}://{u.hostname}:{u.port}{u.path}',
                                 json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Content-Type': 'application/json',
                                  'Authorization': 'Basic ' + base64.b64encode(f'{u.username}:{u.password}'.encode()).decode()})
    try:
        out = json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        out = json.loads(e.read())
    if out.get('error'):
        raise RuntimeError(f"{method}: {out['error']['message']}")
    return out['result']


def payload(height, blockhash_hex):
    return MAGIC + struct.pack('<I', height) + bytes.fromhex(blockhash_hex)[::-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--thc', required=True)
    ap.add_argument('--btc', required=True, help='Bitcoin Core RPC URL including /wallet/<name>')
    ap.add_argument('--out', default='anchors.txt')
    ap.add_argument('--fee-rate', type=float, default=FEE_RATE, help='sat/vB')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    tip = rpc(a.thc, 'getblockcount')
    height = tip - DEPTH
    if height <= 0:
        sys.exit('chain too short to anchor yet')
    height -= height % 100   # round heights so anchors line up across operators
    bh = rpc(a.thc, 'getblockhash', height)
    data = payload(height, bh)
    if a.dry_run:
        print(height, bh, data.hex()); return
    raw = rpc(a.btc, 'createrawtransaction', [], [{'data': data.hex()}])
    funded = rpc(a.btc, 'fundrawtransaction', raw, {'fee_rate': a.fee_rate})
    signed = rpc(a.btc, 'signrawtransactionwithwallet', funded['hex'])
    if not signed.get('complete'):
        sys.exit('bitcoin signing failed')
    txid = rpc(a.btc, 'sendrawtransaction', signed['hex'])
    with open(a.out, 'a') as f:
        f.write(f'{height} {bh} {txid}\n')
    print(f'anchored THC block {height} {bh} in bitcoin tx {txid}')


if __name__ == '__main__':
    main()
