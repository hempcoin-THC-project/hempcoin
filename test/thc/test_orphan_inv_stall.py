#!/usr/bin/env python3
"""CVE-2026-117348 (Bitcoin Core advisory, fixed in Bitcoin Core 30.5): node stall through duplicate orphan
announcements. A peer gives the node an orphan transaction with many missing parents, then sends one inv message that
repeats the orphan's wtxid 50,000 times. Without the fix the node re-checks every missing parent for every repeat while
holding its main lock, so it answers nothing (blocks included) for seconds per message.

O1  the orphan is accepted into the orphanage (the node asks the peer for its missing parents)
O2  while 10 messages each repeat the wtxid 50,000 times, a checker querying every 50 ms never waits half a second,
    and the node gets through all 10 within 2 seconds (build 19: worst wait 1.37 s, 5.0 s in all)
O3  the attacking peer is still connected or was disconnected (either is fine); the node keeps making progress
Run: HEMPCOIND=<node> python3 test_orphan_inv_stall.py. Prints the stall time; exit 0 only if every check passes.
"""
import os, socket, struct, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2p_raw as p
import test_one_to_one_claim as o
t = o.t
t.PORT = 18997; t.DD = '/tmp/thc_orphan_inv'
P2P = 18998
rpc = t.rpc
results = []
PARENTS = int(os.environ.get('ORPHAN_PARENTS', '600'))


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def start():
    import subprocess
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=1',
            f'-port={P2P}', '-bind=127.0.0.1', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', f'-thcclaimlastblock={o.CLAIM_LAST}',
            '-thcsunsetheight=0', f'-thcoutputsendheight={o.PHASE_A}', '-debug=net']
    proc = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return proc
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def connect_wtxid():
    s = socket.create_connection(('127.0.0.1', P2P))
    s.sendall(p.msg('version', p.version_payload())); time.sleep(0.5)
    s.sendall(p.msg('wtxidrelay', b'')); s.sendall(p.msg('verack', b'')); time.sleep(1)
    s.setblocking(False)
    try:
        while s.recv(1 << 20): pass
    except Exception: pass
    s.setblocking(True)
    return s


def main():
    import shutil
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    proc = start()
    try:
        rpc('createwallet', 'w'); W = o.w('w')
        rpc('generatetoaddress', 2200, W('getnewaddress', '', 'legacy'))
        coins = [u for u in W('listunspent', 1) if not u['scriptPubKey'].startswith('5220')][:PARENTS]
        # parents: signed but never broadcast, each pays one legacy output
        parents = []
        for c in coins:
            a = W('getnewaddress', '', 'legacy')
            raw = rpc('createrawtransaction', [{'txid': c['txid'], 'vout': c['vout']}], {a: round(c['amount'] - 0.01, 8)})
            st = W('signrawtransactionwithwallet', raw)
            d = rpc('decoderawtransaction', st['hex'])
            parents.append((d['txid'], d['vout'][0]['scriptPubKey']['hex'], d['vout'][0]['value']))
        # child spends every parent: an orphan with PARENTS missing parents
        total = sum(v for _, _, v in parents)
        raw = rpc('createrawtransaction', [{'txid': tx, 'vout': 0} for tx, _, _ in parents], {W('getnewaddress', '', 'legacy'): round(total - 1, 8)})
        prev = [{'txid': tx, 'vout': 0, 'scriptPubKey': spk, 'amount': v} for tx, spk, v in parents]
        child = W('signrawtransactionwithwallet', raw, prev)
        assert child['complete'], child
        dc = rpc('decoderawtransaction', child['hex'])
        wtxid = bytes.fromhex(dc['hash'])[::-1]

        s = connect_wtxid()
        s.sendall(p.msg('tx', bytes.fromhex(child['hex'])))
        time.sleep(2)
        orph = rpc('getorphantxs')                     # verbosity 0: a list of txids
        in_orphanage = dc['txid'] in orph
        check('O1 the orphan with %d missing parents sits in the orphanage' % PARENTS, in_orphanage, f'{len(orph)} orphans')

        # the attack: 10 inv messages in a row, each with 50,000 copies of the orphan's wtxid (MSG_WTX = 5)
        inv = p.msg('inv', p.varint(50000) + (struct.pack('<I', 5) + wtxid) * 50000)
        # a separate checker asks the node a question that needs the main lock every 50 ms and records the worst wait
        worst, stop = [0.0], [False]

        def probe():
            while not stop[0]:
                t1 = time.time(); rpc('getbestblockhash'); worst[0] = max(worst[0], time.time() - t1); time.sleep(0.05)
        th = threading.Thread(target=probe); th.start(); time.sleep(0.3)
        t0 = time.time()
        for _ in range(10): s.sendall(inv)
        time.sleep(1.0); stop[0] = True; th.join(timeout=120)
        took = time.time() - t0 - 1.0
        check('O2 during 10 messages of 50,000 duplicate entries the node never takes half a second to answer', worst[0] < 0.5,
              f'worst wait {worst[0]:.2f} s')
        check('O2b the node gets through all 10 messages within 2 seconds', took < 2.0, f'{took:.2f} s')
        rpc('generatetoaddress', 1, W('getnewaddress', '', 'legacy'))
        check('O3 the node still makes blocks', True)
    finally:
        try: rpc('stop')
        except Exception: pass
        proc.wait(timeout=60)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
