#!/usr/bin/env python3
"""Check the HempCoin (THC) genesis yourself. Trust nobody, verify.

Two independent checks. Run either one or both.

1. Rebuild the snapshot from the old chain:
     python3 verify_genesis.py --chainstate /path/to/old/THC/chainstate
   Use a copy of the chainstate folder of the old THC chain that Komodo
   notarized, at block 3,031,022 (or the dexstats bootstrap, which ends at
   block 3,031,030: the script undoes its last 8 blocks with the published
   undo file). The script rebuilds every genesis payout and
   compares all 229 snapshot block coinbase txids with the ones the THC chain
   enforces. Any change to any balance anywhere changes a txid.

2. Check a live THC node:
     python3 verify_genesis.py --rpc http://127.0.0.1:36778 --user u --password p
   Reads blocks 1 to 229 from your own node and compares their coinbase txids
   with the same expected list.

Needs Python 3.9+, and for check 1: pip install plyvel base58
"""
import argparse, base64, hashlib, json, os, subprocess, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
GENESIS_HASH = '0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999'
SNAPSHOT_SHA256 = 'b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a'
TOTAL_SATS = 27334551407657541
OK, BAD = 'MATCH', 'MISMATCH'


def expected():
    with open(os.path.join(HERE, 'expected_coinbases.txt')) as f:
        return [l.strip() for l in f if l.strip()]


def check_chainstate(path):
    exp = expected()
    with tempfile.TemporaryDirectory() as out:
        cmd = [sys.executable, os.path.join(HERE, 'build_snapshot.py'), path, out,
               '--locks', os.path.join(HERE, 'locks.json'), '--prefix', '65']
        print('Rebuilding the snapshot (a few minutes)...')
        subprocess.run(cmd, check=True)
        sha = hashlib.sha256(open(os.path.join(out, 'thc_snapshot.txt'), 'rb').read()).hexdigest()
        total = 0
        for line in open(os.path.join(out, 'thc_snapshot.txt')):
            total += int(line.split()[1])
        hdr = open(os.path.join(out, 'thc_snapshot.h')).read()
        got = [x.split('"')[1] for x in hdr.split('uint256{')[1:]]
    good = True
    print(f'Snapshot file sha256  {sha}  {OK if sha == SNAPSHOT_SHA256 else BAD}')
    good &= sha == SNAPSHOT_SHA256
    print(f'Total supply sats     {total}  {OK if total == TOTAL_SATS else BAD}')
    good &= total == TOTAL_SATS
    same = sum(1 for a, b in zip(got, exp) if a == b)
    print(f'Coinbase txids        {same} of {len(exp)} match  {OK if same == len(exp) == len(got) else BAD}')
    good &= same == len(exp) == len(got)
    return good


def rpc(url, user, pw, method, params):
    req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 'v', 'method': method, 'params': params}).encode(),
                                 {'Content-Type': 'application/json'})
    req.add_header('Authorization', 'Basic ' + base64.b64encode(f'{user}:{pw}'.encode()).decode())
    return json.load(urllib.request.urlopen(req, timeout=60))['result']


def check_node(url, user, pw):
    exp = expected()
    g = rpc(url, user, pw, 'getblockhash', [0])
    print(f'Genesis hash          {g}  {OK if g == GENESIS_HASH else BAD}')
    good = g == GENESIS_HASH
    same = 0
    for h in range(1, len(exp) + 1):
        b = rpc(url, user, pw, 'getblock', [rpc(url, user, pw, 'getblockhash', [h]), 1])
        if b['tx'][0] == exp[h - 1]:
            same += 1
        else:
            print(f'  block {h}: coinbase {b["tx"][0]} expected {exp[h - 1]}')
    print(f'Snapshot blocks       {same} of {len(exp)} match  {OK if same == len(exp) else BAD}')
    return good and same == len(exp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--chainstate')
    ap.add_argument('--rpc')
    ap.add_argument('--user', default='')
    ap.add_argument('--password', default='')
    a = ap.parse_args()
    if not a.chainstate and not a.rpc:
        ap.print_help(); return 2
    good = True
    if a.chainstate: good &= check_chainstate(a.chainstate)
    if a.rpc: good &= check_node(a.rpc, a.user, a.password)
    print('\nRESULT: ' + ('Genesis verified. Every balance matches the old chain.' if good else 'Something does not match. Please report it publicly.'))
    return 0 if good else 1


if __name__ == '__main__':
    sys.exit(main())
