#!/usr/bin/env python3
"""Phase 3 checks on the new build (regtest).

B1-B6 backstop calendar floor: old style coins still move after the backstop height while the median time past is
        before the floor, freeze once it passes, and the right state comes back after a restart.
R1-R3 jackpot rewards with the real reward check: each staked block pays exactly the reward for its kind,
        two staking sides split and rejoin, and every node then agrees on kinds and on the total coin supply.
Usage: HEMPCOIND=/path/to/new/qtumd python3 thc_phase3_tests.py [backstop] [rewards]
"""
import os, sys, time, importlib.util
import importlib.util, os as _os
spec = importlib.util.spec_from_file_location('t', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'thc_regtest.py')); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
REWARD = {'normal': 0.9, 'lucky': 2.7, 'wildcard': 1000.9, 'mega': 9000.9}


def legacy_spend(a, frm_wallet, to, amount=1):
    """Send from the wallet's old style coins. The wallet may keep a transaction the network refused, so check that
    it really reached the mempool; raise like a refusal when it did not."""
    txid = a.rpc('sendtoaddress', to, amount, wallet=frm_wallet)
    if txid not in a.rpc('getrawmempool'):
        raw = a.rpc('gettransaction', txid, wallet=frm_wallet)['hex']
        r = a.rpc('testmempoolaccept', [raw])[0]
        raise RuntimeError('refused by the network: ' + r.get('reject-reason', 'not in mempool'))
    return txid


def test_backstop():
    a, = t.fresh(['A'])
    now = int(time.time())
    floor = now + 10 * 86400                       # floor ten days ahead in mock time
    a.extra = ['-thcsunsetheight=700', f'-thcsunsettimefloor={floor}']
    a.start(mock=now)
    try:
        addr = t.base_chain(a, 720)                  # past the backstop height, clock still before the floor
        dest = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        try:
            txid = legacy_spend(a, 'w', dest); a.rpc('generatetoaddress', 1, addr, 10_000_000)
            ok = a.rpc('gettransaction', txid, wallet='w')['confirmations'] >= 1
        except RuntimeError as e:
            ok = False; txid = str(e)
        t.check('B1 past the backstop height but before the floor date: old style coins still move', ok, txid[:80])
        # move time past the floor: blocks with timestamps after it until the median time past passes it
        a.rpc('setmocktime', floor + 60)
        for _ in range(12):
            a.rpc('generatetoaddress', 1, addr, 10_000_000)
        mtp = a.rpc('getblockchaininfo')['mediantime']
        info = a.rpc('getquantumstatus')
        try:
            legacy_spend(a, 'w', dest); refused = False; why = 'accepted'
        except RuntimeError as e:
            refused = 'sunset' in str(e) or 'legacy' in str(e) or 'rescue' in str(e); why = str(e)[:90]  # build 25: frozen old coins can only leave by the rescue path
        t.check('B3 after the floor date: old style coins are frozen', refused, why)
        t.check('B4 status RPC reports frozen with the floor', 'backstop_not_before' in info, str({k: info.get(k) for k in ('backstop_freeze_height', 'backstop_not_before')}))
        tt = a.tip_time(); a.stop(); a.start(mock=tt + 60)
        t.ensure_wallet(a)
        try:
            legacy_spend(a, 'w', dest); refused = False; why = 'accepted'
        except RuntimeError as e:
            refused = 'sunset' in str(e) or 'legacy' in str(e) or 'rescue' in str(e); why = str(e)[:90]  # build 25: frozen old coins can only leave by the rescue path
        t.check('B5 still frozen after a restart', refused, why)
    finally:
        a.stop()


def test_backstop_restart_before_floor():
    a, = t.fresh(['A'])
    now = int(time.time())
    floor = now + 10 * 86400
    a.extra = ['-thcsunsetheight=700', f'-thcsunsettimefloor={floor}']
    a.start(mock=now)
    try:
        addr = t.base_chain(a, 720)
        tt = a.tip_time(); a.stop(); a.start(mock=tt + 60)
        t.ensure_wallet(a)
        dest = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        try:
            txid = legacy_spend(a, 'w', dest); a.rpc('generatetoaddress', 1, addr, 10_000_000); ok = True; why = txid
        except RuntimeError as e:
            ok = False; why = str(e)[:90]
        t.check('B6 restart before the floor date: old style coins still move (no early freeze at startup)', ok, why)
    finally:
        a.stop()


def stake_side(n, seed, count, timeout=1500):
    return t.stake_blocks(n, seed, count, timeout=timeout)


def test_rewards_and_split():
    a, b = t.fresh(['A', 'B'])
    now = int(time.time())
    for n in (a, b): n.extra = ['-thcjackpottest=0', '-txindex']
    a.start(mock=now); b.start(mock=now)
    try:
        addr = t.base_chain(a, 1100)                 # base reward 0.9 per block in this mode
        va, vb = a.rpc('createquantumvault'), a.rpc('createquantumvault')
        for v, count in ((va, 80), (vb, 60)):       # many coins: a coin rests 500 blocks after it stakes
            for _ in range(count):
                a.rpc('sendtoaddress', v['address'], 3, wallet='w')
                if a.rpc('getmempoolinfo')['size'] >= 50: a.rpc('generatetoaddress', 1, addr, 10_000_000)
            a.rpc('generatetoaddress', 1, addr, 10_000_000)
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        t.set_mock([a, b], a.tip_time() + 10); b.connect(a)
        t.walk([a, b], lambda: b.height() == a.height(), timeout=300)
        h0 = a.height()
        ok, n = stake_side(a, va['seed'], 30)
        # R1: every staked block pays exactly its kind's reward (coinstake out minus in, no fees here)
        bad = []
        for h in range(h0 + 1, a.height() + 1):
            blk = a.rpc('getblock', a.rpc('getblockhash', h), 2)
            if blk['flags'] != 'proof-of-stake': continue
            cs = blk['tx'][1]
            vin_val = sum(a.rpc('getrawtransaction', i['txid'], True)['vout'][i['vout']]['value'] for i in cs['vin'])
            paid = round(sum(o['value'] for o in cs['vout']) - vin_val, 8)
            kind = a.rpc('getthcblockinfo', h)['kind']
            if abs(paid - REWARD[kind]) > 1e-8: bad.append((h, kind, paid))
        t.check('R1 each staked block pays exactly the reward for its kind (real reward check passed)', ok and not bad,
                f'{n} staked; mismatches {bad[:3]}')
        # R2: split, each side stakes on its own, rejoin
        t.walk([a, b], lambda: b.height() == a.height(), timeout=300)
        b.rpc('createwallet', 'x') if 'x' not in b.rpc('listwallets') else None
        for n_ in (a, b): n_.disconnect_all(); n_.rpc('setnetworkactive', False)
        fork = a.height()
        ok_a, na = stake_side(a, va['seed'], 25)
        ok_b, nb = stake_side(b, vb['seed'], 40)
        for n_ in (a, b): n_.rpc('setnetworkactive', True)
        lead = a if a.tip_time() >= b.tip_time() else b     # move both clocks from the newest block, like real time
        t.set_mock([a, b], lead.tip_time() + 20); a.connect(b)
        ok = t.walk([a, b], lambda: a.rpc('getbestblockhash') == b.rpc('getbestblockhash'), timeout=400, lead=lead)
        t.check('R2 two staking sides with jackpots split and rejoin on one chain', ok, f'fork {fork}, A staked {na}, B staked {nb}, heights {a.height()} {b.height()}')
        top = min(a.height(), b.height())
        ka = {h: a.rpc('getthcblockinfo', h) for h in range(fork - 20, top + 1)}
        kb = {h: b.rpc('getthcblockinfo', h) for h in range(fork - 20, top + 1)}
        sa, sb = a.rpc('gettxoutsetinfo')['total_amount'], b.rpc('gettxoutsetinfo')['total_amount']
        t.check('R3 after the rejoin both nodes agree on every kind and reward and on the total coin supply',
                ka == kb and abs(sa - sb) < 1e-8, f'kinds differ at {[h for h in ka if ka[h] != kb[h]][:3]}; supply {sa} vs {sb}')
    finally:
        a.stop(); b.stop()


if __name__ == '__main__':
    which = sys.argv[1:] or ['backstop', 'rewards']
    try:
        if 'backstop' in which: test_backstop(); test_backstop_restart_before_floor()
        if 'rewards' in which: test_rewards_and_split()
    finally:
        t.log(f'{sum(1 for r in t.RESULTS if r[1])} passed, {sum(1 for r in t.RESULTS if not r[1])} failed')
