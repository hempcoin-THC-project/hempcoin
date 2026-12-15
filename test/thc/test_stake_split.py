#!/usr/bin/env python3
"""Stake splitting (regtest). A big vault coin that wins is paid back as pieces of about -stakesplittarget THC.

K1  the first win of a 200,000 THC coin pays back 20 pieces of about 10,000, all to the same vault
K2  the pieces add up to exactly coin + reward (nothing created or lost), and the block is accepted
K3  a second node with splitting turned off (-stakesplittarget=0) accepts the split blocks too
K4  after the rest, the pieces stake on their own: several different pieces win, each win only rests that piece
K5  pieces near the target are not split again
K6  -stakesplitmax caps the pieces per win
"""
import os, sys, time, importlib.util
from decimal import Decimal
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)


def coinstake(n, h):
    b = n.rpc('getblock', n.rpc('getblockhash', h), 2)
    return b['tx'][1] if b['flags'] == 'proof-of-stake' else None


def outs_of(cs):
    return [o for o in cs['vout'] if Decimal(str(o['value'])) > 0]


def prev_value(n, cs):
    vin = cs['vin'][0]
    prev = n.rpc('getrawtransaction', vin['txid'], True)
    return Decimal(str(prev['vout'][vin['vout']]['value']))


def expected_pieces(total, target, cap):
    if total < 2 * target: return 1
    return min(int(total // target), cap)


def main():
    TARGET, CAP = Decimal(10000), 100
    a, b = t.fresh(['A', 'B'])
    a.extra = ['-txindex']
    b.extra = ['-txindex', '-stakesplittarget=0']
    now = int(time.time())
    a.start(mock=now)
    b.start(mock=now)
    b.connect(a)
    try:
        addr = t.base_chain(a, 600)
        while a.rpc('getbalance', wallet='w') < 260000 and a.height() < 3000:
            a.rpc('generatetoaddress', 100, addr, 10_000_000)
        v = a.rpc('createquantumvault')
        a.rpc('sendtoaddress', v['address'], 200000, wallet='w')
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        vault_spk = a.rpc('validateaddress', v['address'])['scriptPubKey']

        # K1, K2: the only vault coin is the 200,000 one, so it wins the first staked block
        ok, n = t.stake_blocks(a, v['seed'], 1, timeout=900, others=[b])
        cs = coinstake(a, a.height())
        val = prev_value(a, cs)
        outs = outs_of(cs)
        reward = Decimal(str(a.rpc('getthcblockinfo', a.height())['reward']))
        total = sum(Decimal(str(o['value'])) for o in outs)
        exp = expected_pieces(val + reward, TARGET, CAP)
        t.check('K1 the win paid back pieces of about 10,000, all to the same vault',
                val == 200000 and len(outs) == exp and all(o['scriptPubKey']['hex'] == vault_spk for o in outs),
                f'{val} + reward {reward} -> {len(outs)} pieces (expected {exp}), largest {max(Decimal(str(o["value"])) for o in outs)}')
        t.check('K2 the pieces add up to coin + reward exactly', total == val + reward, f'{total} vs {val + reward}')

        # K4/K5: the pieces rest, then stake on their own
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        start2 = a.height()
        ok, n2 = t.stake_blocks(a, v['seed'], 15, timeout=1200, others=[b])
        winners = set(); wrong = []
        for h in range(start2 + 1, a.height() + 1):
            cs = coinstake(a, h)
            if not cs: continue
            pv = prev_value(a, cs)
            winners.add((cs['vin'][0]['txid'], cs['vin'][0]['vout']))
            r = Decimal(str(a.rpc('getthcblockinfo', h)['reward']))
            got = len(outs_of(cs)); e = expected_pieces(pv + r, TARGET, CAP)
            if got != e or sum(Decimal(str(o['value'])) for o in outs_of(cs)) != pv + r: wrong.append((h, pv, got, e))
        t.check('K4 different pieces win on their own', len(winners) >= 5, f'{len(winners)} different pieces won {n2} blocks')
        t.check('K5 every later win splits exactly by the rule and keeps the total', not wrong, str(wrong[:3]))

        # K3: a node with splitting off follows and agrees
        tt = a.tip_time()
        t.set_mock([a, b], tt + 30)
        a.rpc('generatetoaddress', 1, addr, 10_000_000)   # a new block makes the lagging node ask again, as on a real network
        t.walk([a, b], lambda: b.height() == a.height(), timeout=300, lead=a)
        t.check('K3 a node with splitting off accepts the split blocks', b.rpc('getbestblockhash') == a.rpc('getbestblockhash'), f'B {b.height()} A {a.height()}')
        t.check('K3b same coin set on both nodes', a.rpc('gettxoutsetinfo', 'muhash')['muhash'] == b.rpc('gettxoutsetinfo', 'muhash')['muhash'])

        # K6: the cap on pieces per win
        a.stop()
        a.extra = ['-txindex', '-stakesplitmax=2']
        a.start(mock=tt + 60)
        a.connect(b)
        try: a.rpc('loadwallet', 'w')
        except RuntimeError: pass
        v2 = a.rpc('createquantumvault')
        a.rpc('sendtoaddress', v2['address'], 100000, wallet='w')
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        before = a.height()
        ok, n3 = t.stake_blocks(a, v2['seed'], 1, timeout=900)
        capped = None
        for h in range(before + 1, a.height() + 1):
            cs = coinstake(a, h)
            if cs and prev_value(a, cs) == 100000: capped = len(outs_of(cs))
        t.check('K6 -stakesplitmax=2 caps the pieces per win', capped == 2, f'{capped} pieces')
    finally:
        a.stop(); b.stop()
    print(f"\n{sum(1 for r in t.RESULTS if r[1])}/{len(t.RESULTS)} passed", flush=True)


if __name__ == '__main__':
    main()
