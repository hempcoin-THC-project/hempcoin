#!/usr/bin/env python3
"""Audit regression: a peer sends a block whose header names a stake coin but that carries only a coinbase with a
witness commitment. Before the fix, the mutation check that runs on every received block wrote past the end of a
buffer in BlockWitnessMerkleRoot (inherited from Qtum), which can crash the node.

B1 the node is still running and answering after the block (sent 20 times)
B2 the peer is dropped as having sent a bad block, and the chain tip is unchanged
Usage: HEMPCOIND=/path/to/qtumd python3 test_mutated_pos_block.py
"""
import os, sys, time, importlib.util
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('t', os.path.join(here, 'thc_regtest.py')); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
sp = importlib.util.spec_from_file_location('p2p', os.path.join(here, 'p2p_raw.py')); p2p = importlib.util.module_from_spec(sp); sp.loader.exec_module(p2p)


def main():
    (a,) = t.fresh(['A'])
    a.start()
    try:
        t.ensure_wallet(a)
        addr = a.rpc('getnewaddress', '', 'bech32', wallet='w')
        a.rpc('generatetoaddress', 120, addr, 10_000_000)
        tip = a.rpc('getbestblockhash')
        raw = bytearray(bytes.fromhex(a.rpc('getblock', tip, 0)))
        cb = a.rpc('getblock', tip, 2)['tx'][0]
        has_commit = any(o['scriptPubKey']['hex'].startswith('6a24aa21a9ed') for o in cb['vout'])
        # header: 80 bytes, hashStateRoot 32, hashUTXORoot 32, prevoutStake 36 (offset 144), then the signature
        raw[144:180] = bytes([0x11]) * 32 + bytes([1, 0, 0, 0])     # name a stake coin: IsProofOfStake() is now true
        s = p2p.connect(a.p2p)
        for _ in range(20):
            try: s.sendall(p2p.msg('block', bytes(raw)))
            except OSError: break
            time.sleep(0.1)
        time.sleep(3)
        try:
            alive = a.rpc('getblockcount') >= 120
        except Exception:
            alive = False
        t.check('B1 node still running after 20 staked header blocks with only a coinbase', alive, f'coinbase has witness commitment: {has_commit}')
        t.check('B2 chain tip unchanged and the peer was dropped', alive and a.rpc('getbestblockhash') == tip and len(a.rpc('getpeerinfo')) == 0)
    finally:
        try: a.stop()
        except Exception: pass
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
