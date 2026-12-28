#!/usr/bin/env python3
"""More stress checks on the new build (regtest).

P1-P3 prune mode with vault staked blocks: prune old blocks, restart, keep following and serving the chain
F1-F2 a staker whose clock runs 10 seconds fast: does an honest node follow its blocks
M1-M4 mempool flood: 300 vault transactions (3.7 KB signatures each), fees, block fill, every node agrees
"""
import os, sys, time, importlib.util
import importlib.util, os as _os
spec = importlib.util.spec_from_file_location('t', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'thc_regtest.py')); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)


def test_prune():
    a, b = t.fresh(['A', 'B'])
    now = int(time.time())
    b.extra = ['-prune=1', '-fastprune']         # manual pruning; small block files so pruning has something to drop
    a.start(mock=now); b.start(mock=now)
    try:
        addr = t.base_chain(a, 600)
        v = t.fund_vault(a, addr)
        # Build 21: pruned nodes keep at least 2,100 blocks (THC rewrite limit is 2,000), so make the chain long enough to prune.
        a.rpc('generatetoaddress', 2505, addr, 10_000_000)
        t.set_mock([a, b], a.tip_time() + 10); b.connect(a)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=300)
        ok, n = t.stake_blocks(a, v['seed'], 5, others=(b,))
        t.walk([a, b], lambda: b.height() == a.height(), timeout=120)
        pruned_to = b.rpc('pruneblockchain', b.height() - 50)
        info = b.rpc('getblockchaininfo')
        t.check('P1 pruned node drops old blocks and keeps the tip', info['pruned'] and info['pruneheight'] > 0 and b.height() == a.height(),
                f"prune height {info.get('pruneheight')} tip {b.height()}")
        t.check('P1b pruned node still keeps at least 2,100 blocks (above the 2,000 block rewrite limit)', b.height() - info['pruneheight'] >= 2100,
                f"{b.height() - info['pruneheight']} kept")
        tt = b.tip_time(); b.stop(); b.start(mock=tt + 60); b.connect(a)
        ok, n = t.stake_blocks(a, v['seed'], 7, others=(b,))
        ok2 = t.walk([a, b], lambda: b.rpc('getbestblockhash') == a.rpc('getbestblockhash'), timeout=200)
        t.check('P2 pruned node restarts and follows new vault staked blocks', ok2, f'A {a.height()} B {b.height()}')
        t.check('P3 pruned node logs no missing signature or block errors',
                b.log_count('could not read an offloaded block signature') == 0 and b.log_count('ReadBlock failed') == 0)
    finally:
        a.stop(); b.stop()


def test_fast_clock():
    a, b = t.fresh(['A', 'B'])
    now = int(time.time())
    for n_ in (a, b): n_.extra = ['-reduceblocktimeheight=0']     # real THC timing: 4 second stake steps, 3 second limit
    a.start(mock=now); b.start(mock=now)
    try:
        addr = t.base_chain(a, 2100)
        v = t.fund_vault(a, addr)
        a.rpc('generatetoaddress', 2005, addr, 10_000_000)
        t.set_mock([a, b], a.tip_time() + 10); b.connect(a)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=300)
        a.rpc('startvaultstaking', [v['seed']])
        h0 = a.height(); t0 = time.time(); mock = a.tip_time() + 4
        while time.time() - t0 < 300 and a.height() < h0 + 4:
            mock += 4
            a.rpc('setmocktime', mock + 10); b.rpc('setmocktime', mock)     # A's clock 10 seconds fast
            time.sleep(1)
        a.rpc('stopvaultstaking')
        for _ in range(10):
            mock += 4; b.rpc('setmocktime', mock); a.rpc('setmocktime', mock + 10); time.sleep(1)
        # A node never re-fetches blocks it refused as "too new" on its own; the next block on the network makes it
        # ask again. So: the staker's clock is fixed and it makes one more block, as any other staker would.
        a.rpc('startvaultstaking', [v['seed']])
        h1 = a.height(); t1 = time.time()
        while time.time() - t1 < 180 and a.height() < h1 + 1:
            mock += 4; t.set_mock([a, b], mock); time.sleep(1)
        a.rpc('stopvaultstaking')
        t1 = time.time()
        while time.time() - t1 < 60 and b.rpc('getbestblockhash') != a.rpc('getbestblockhash'):
            t.set_mock([a, b], mock); time.sleep(1)
        t.check('F1 fast clock staker: an honest node ends on the same chain once time catches up',
                b.rpc('getbestblockhash') == a.rpc('getbestblockhash'), f'A {a.height()} B {b.height()} time-too-new {b.log_count("time-too-new")}')
        t.check('F2 fast clock staker made blocks (they are not lost for good)', a.height() > h0, f'{a.height() - h0} blocks')
    finally:
        a.stop(); b.stop()


def test_mempool_flood():
    a, b = t.fresh(['A', 'B'])
    now = int(time.time())
    a.start(mock=now); b.start(mock=now)
    try:
        addr = t.base_chain(a, 700)
        vs = [a.rpc('createquantumvault') for _ in range(4)]
        for v in vs:
            for _ in range(80):
                a.rpc('sendtoaddress', v['address'], 3, wallet='w')
            a.rpc('generatetoaddress', 1, addr, 10_000_000)
        a.rpc('generatetoaddress', 510, addr, 10_000_000)
        t.set_mock([a, b], a.tip_time() + 10); b.connect(a)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=300)
        # spend every vault coin back out: one ML-DSA signature (2,420 bytes) plus public key (1,312 bytes) each
        dest = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        made = 0; last_err = ''
        for v in vs:
            utxos = a.rpc('scantxoutset', 'start', [f"addr({v['address']})"])['unspents']
            for u in utxos:
                raw = a.rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{dest: round(u['amount'] - 0.01, 8)}])
                try:
                    sg = a.rpc('signquantumtransaction', raw, [{'txid': u['txid'], 'vout': u['vout'], 'amount': u['amount'], 'seed': v['seed']}])
                    a.rpc('sendrawtransaction', sg['hex'] if isinstance(sg, dict) else sg); made += 1
                except RuntimeError as e:
                    last_err = str(e)
        t.log('vault spends sent', made)
        mp = a.rpc('getmempoolinfo')
        t.check('M1 300+ large vault transactions accepted into the mempool', made >= 300 and mp['size'] >= 300,
                f"sent {made}, mempool {mp['size']} txs {mp['bytes']} bytes" + ('' if made else f'; last error {last_err[:80]}'))
        t0 = time.time(); blocks = 0
        while a.rpc('getmempoolinfo')['size'] > 0 and blocks < 20:
            a.rpc('generatetoaddress', 1, addr, 10_000_000); blocks += 1
        dt = time.time() - t0
        t.walk([a, b], lambda: b.height() == a.height(), timeout=300)
        big = max(a.rpc('getblock', a.rpc('getblockhash', h))['weight'] for h in range(a.height() - blocks + 1, a.height() + 1))
        t.check('M2 the flood clears in a few blocks, blocks stay under the weight limit', a.rpc('getmempoolinfo')['size'] == 0 and big <= 8_000_000,
                f'{blocks} blocks in {dt:.1f} s, largest block weight {big}')
        t.check('M3 the second node validated every flooded block and agrees', b.rpc('getbestblockhash') == a.rpc('getbestblockhash'))
        info = a.rpc('getmempoolinfo')
        per_tx = mp['bytes'] / max(mp['size'], 1)
        t.check('M4 minimum fee for one vault spend stays small', info['minrelaytxfee'] * per_tx / 1000 < 0.01,
                f"min relay fee {info['minrelaytxfee']} THC per kB, vault spend {per_tx:.0f} bytes, minimum fee {info['minrelaytxfee'] * per_tx / 1000:.4f} THC")
    finally:
        a.stop(); b.stop()


if __name__ == '__main__':
    which = sys.argv[1:] or ['prune', 'clock', 'flood']
    try:
        if 'prune' in which: test_prune()
        if 'clock' in which: test_fast_clock()
        if 'flood' in which: test_mempool_flood()
    finally:
        t.log(f'{sum(1 for r in t.RESULTS if r[1])} passed, {sum(1 for r in t.RESULTS if not r[1])} failed')
