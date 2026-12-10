#!/usr/bin/env python3
"""Check every line of anchors.txt against Bitcoin and against your own THC node.

For each anchor it confirms that the Bitcoin transaction exists, has at least --min-conf
confirmations, carries the exact THCA OP_RETURN for that height and hash, and that your THC
node has the same block at that height. Only then is the line printed as VERIFIED.
Feed only verified lines to the node (-anchorfile or addanchor).

Bitcoin data comes from your own Bitcoin Core (--btc, with -txindex) or a public API (--esplora,
for example https://mempool.space/api). Using your own node means trusting nobody.
"""
import argparse, json, struct, sys, urllib.request
from anchor import rpc, MAGIC


def tx_from_esplora(base, txid):
    tx = json.load(urllib.request.urlopen(f'{base}/tx/{txid}', timeout=60))
    tip = int(urllib.request.urlopen(f'{base}/blocks/tip/height', timeout=60).read())
    conf = tip - tx['status']['block_height'] + 1 if tx['status'].get('confirmed') else 0
    datas = [bytes.fromhex(o['scriptpubkey'][4:]) for o in tx['vout'] if o['scriptpubkey'].startswith('6a28')]
    return conf, datas


def tx_from_core(url, txid):
    tx = rpc(url, 'getrawtransaction', txid, True)
    datas = [bytes.fromhex(o['scriptPubKey']['hex'][4:]) for o in tx['vout'] if o['scriptPubKey']['hex'].startswith('6a28')]
    return tx.get('confirmations', 0), datas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--thc', required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--btc')
    g.add_argument('--esplora')
    ap.add_argument('--file', default='anchors.txt')
    ap.add_argument('--min-conf', type=int, default=6)
    a = ap.parse_args()
    bad = 0
    for line in open(a.file):
        line = line.split('#')[0].strip()
        if not line: continue
        height, bh, txid = line.split()[:3]
        height = int(height)
        try:
            conf, datas = tx_from_core(a.btc, txid) if a.btc else tx_from_esplora(a.esplora, txid)
            want = MAGIC + struct.pack('<I', height) + bytes.fromhex(bh)[::-1]
            ok_btc = want in datas and conf >= a.min_conf
            ok_thc = rpc(a.thc, 'getblockhash', height) == bh
        except Exception as e:
            ok_btc = ok_thc = False; conf = 0; print('error', txid, e)
        status = 'VERIFIED' if ok_btc and ok_thc else 'FAILED'
        bad += status != 'VERIFIED'
        print(f'{status} {height} {bh} {txid} bitcoin_conf={conf} thc_match={ok_thc}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
