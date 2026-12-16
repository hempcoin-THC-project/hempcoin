#!/usr/bin/env python3
"""Jackpot draw tests (regtest, -thcjackpottest): odds 1 in 5 lucky, 1 in 20 wild, 1 in 50 mega, lookback 10,
caps 1 mega per 100 blocks and 3 wild per 50 blocks in the new draw.

J1 old draw: a block maker can grind its block hash so the block 10 later is a mega (shows the bug)
J2 new draw: blocks seeded by proof of work blocks never pay a jackpot
J3 new draw: the kind follows only from the seed block's stake modifier (checked against an independent
   Python copy of the rule for every staked block), so re-signing or reshuffling a block cannot change it
J4 new draw: caps hold in every period
J5 kinds are the same after a restart (cap counters rebuilt from disk)
Usage: HEMPCOIND=/path/to/new/hempcoind python3 thc_jackpot_tests.py
"""
import hashlib, os, struct, sys, time, importlib.util
import importlib.util, os as _os
spec = importlib.util.spec_from_file_location('t', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'thc_regtest.py')); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)

LOOK, MEGA, WILD, LUCKY = 10, 50, 20, 5
MEGA_CAP, MEGA_P, WILD_CAP, WILD_P, LUCKY_CAP, LUCKY_P = 1, 100, 3, 50, 10, 50


def ser_str(s):
    b = s.encode(); return bytes([len(b)]) + b


def kind_from(h):
    u = [struct.unpack_from('<Q', h, 8 * i)[0] for i in range(3)]
    if u[0] % MEGA == 0: return 'mega'
    if u[1] % WILD == 0: return 'wildcard'
    if u[2] % LUCKY == 0: return 'lucky'
    return 'normal'


def old_kind(seed_hash_hex, height):
    return kind_from(hashlib.sha256(ser_str('THC jackpot') + bytes.fromhex(seed_hash_hex)[::-1] + struct.pack('<i', height)).digest())


def new_raw_kind(modifier_hex, height):
    return kind_from(hashlib.sha256(ser_str('THC jackpot v2') + bytes.fromhex(modifier_hex)[::-1] + struct.pack('<i', height)).digest())


def kinds(n, lo, hi):
    return {h: n.rpc('getthcblockinfo', h)['kind'] for h in range(lo, hi + 1)}


def start(n, v2):
    n.extra = [f'-thcjackpottest={v2}']
    n.start(mock=int(time.time()))


def test_old_draw_grind():
    a, = t.fresh(['A'])
    start(a, 10**6)                      # new draw switched off: old block hash draw
    try:
        t.ensure_wallet(a)
        addrs = [a.rpc('getnewaddress', '', 'legacy', wallet='w') for _ in range(400)]
        a.rpc('generatetoaddress', 50, addrs[0], 10_000_000)
        forced = 0; tries = 0
        for _ in range(20):
            h = a.height() + 1
            for i, ad in enumerate(addrs):
                r = a.rpc('generateblock', ad, [], False)
                tries += 1
                if old_kind(r['hash'], h + LOOK) == 'mega':
                    a.rpc('submitblock', r['hex']); forced += 1; break
            else:
                a.rpc('generatetoaddress', 1, addrs[0], 10_000_000)
        a.rpc('generatetoaddress', LOOK + 1, addrs[0], 10_000_000)
        ks = kinds(a, 51 + LOOK, 50 + 20 + LOOK)
        megas = sum(1 for k in ks.values() if k == 'mega')
        t.check('J1 old draw can be rigged: block maker forces megas 10 blocks later', megas >= 18,
                f'{megas} of 20 blocks made mega (fair odds would give about 0.4), {tries} tries in all')
    finally:
        a.stop()


def test_new_draw():
    a, = t.fresh(['A'])
    start(a, 0)                           # new draw from block 0
    try:
        addr = t.base_chain(a, 2300)   # regtest coins wait 2,000 blocks; blocks pay 0.9 THC in this mode
        ks = kinds(a, 1, a.height())
        t.check('J2 new draw: proof of work seeds never pay a jackpot', all(k == 'normal' for k in ks.values()),
                f'{sum(1 for k in ks.values() if k != "normal")} jackpots in {len(ks)} proof of work seeded blocks')
        # many vault coins so staking can run for a long stretch
        v = a.rpc('createquantumvault')
        for _ in range(250):
            a.rpc('sendtoaddress', v['address'], 1, wallet='w')
            if a.rpc('getmempoolinfo')['size'] >= 60: a.rpc('generatetoaddress', 1, addr, 10_000_000)
        a.rpc("generatetoaddress", 2005, addr, 10_000_000)
        start_h = a.height()
        ok, n = t.stake_blocks(a, v['seed'], 230, timeout=2400)
        end_h = a.height()
        t.log('staked', n, 'blocks', start_h + 1, 'to', end_h)
        # J3: each block's kind must equal the rule computed from the seed block's stake modifier alone
        mism = 0; checked = 0; raw_hits = {'mega': 0, 'wildcard': 0}
        mega_used = {}; wild_used = {}; lucky_used = {}; capped = 0
        for h in range(start_h + 1 + LOOK, end_h + 1):
            seed = a.rpc('getblock', a.rpc('getblockhash', h - LOOK))
            got = a.rpc('getthcblockinfo', h)['kind']
            if seed['flags'] != 'proof-of-stake':
                exp = 'normal'
            else:
                exp = new_raw_kind(seed['modifier'], h)
            if exp in raw_hits: raw_hits[exp] += 1
            # apply the caps in Python
            mp, wp = h // MEGA_P, h // WILD_P
            if exp == 'mega':
                if mega_used.get(mp, 0) >= MEGA_CAP: exp = 'normal'; capped += 1
                else: mega_used[mp] = mega_used.get(mp, 0) + 1
            elif exp == 'wildcard':
                if wild_used.get(wp, 0) >= WILD_CAP: exp = 'normal'; capped += 1
                else: wild_used[wp] = wild_used.get(wp, 0) + 1
            elif exp == 'lucky':
                lp = h // LUCKY_P
                if lucky_used.get(lp, 0) >= LUCKY_CAP: exp = 'normal'; capped += 1
                else: lucky_used[lp] = lucky_used.get(lp, 0) + 1
            checked += 1
            if exp != got: mism += 1
        t.check('J3 new draw follows only from the seed block stake modifier (independent Python copy agrees)',
                checked > 150 and mism == 0, f'{checked} blocks checked, {mism} differ, raw hits {raw_hits}, {capped} capped')
        ks = kinds(a, start_h + 1, end_h)
        over = [p for p in set(h // MEGA_P for h in ks) if sum(1 for h, k in ks.items() if h // MEGA_P == p and k == 'mega') > MEGA_CAP]
        over += [p for p in set(h // WILD_P for h in ks) if sum(1 for h, k in ks.items() if h // WILD_P == p and k == 'wildcard') > WILD_CAP]
        over += [p for p in set(h // LUCKY_P for h in ks) if sum(1 for h, k in ks.items() if h // LUCKY_P == p and k == 'lucky') > LUCKY_CAP]
        t.check('J4 caps hold in every period', not over and capped > 0, f'periods over cap {over}; caps triggered {capped} times')
        before = kinds(a, 1, end_h)
        tt = a.tip_time()
        a.stop(); a.start(mock=tt + 60)
        after = kinds(a, 1, end_h)
        t.check('J5 every block kind is the same after a restart', before == after,
                f'{sum(1 for h in before if before[h] != after[h])} differ')
    finally:
        a.stop()



if __name__ == '__main__':
    try:
        test_old_draw_grind()
        test_new_draw()
    finally:
        t.log(f'{sum(1 for r in t.RESULTS if r[1])} passed, {sum(1 for r in t.RESULTS if not r[1])} failed')
