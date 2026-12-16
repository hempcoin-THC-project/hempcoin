#!/usr/bin/env python3
"""Jackpot switch crossing (like testnet block 20,000) and a full supply audit (regtest, -thcjackpottest).

X1  below the switch every block follows the old draw, from the switch on the new draw with caps
    (cap counters include the jackpots paid just before the switch)
X2  every block creates exactly its reward: outputs minus inputs of the whole block = getthcblockinfo reward,
    and that reward matches its kind (0.9, 2.7, 1000.9, 9000.9)
X3  coins that exist (UTXO set) = all rewards minus coins burned in unspendable outputs
X4  a reorg back across the switch and forward again gives the same kinds and the same coins
X5  after a restart: same kinds, same coin set
X6  a second node syncing from scratch ends with the identical coin set (muhash) and kinds
"""
import hashlib, os, struct, sys, time, importlib.util
from decimal import Decimal
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
LOOK, MEGA, WILD, LUCKY = 10, 50, 20, 5
CAPS = {'mega': (1, 100), 'wildcard': (3, 50), 'lucky': (10, 50)}
SWITCH = 1200
REWARD = {'normal': Decimal('0.9'), 'lucky': Decimal('2.7'), 'wildcard': Decimal('1000.9'), 'mega': Decimal('9000.9')}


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


def check_rules(n, lo, hi):
    """Expected kind of every block lo..hi, computed independently, compared with the node."""
    used = {}
    bad = []
    got_all = {}
    for h in range(max(1, lo - 200), hi + 1):
        got = n.rpc('getthcblockinfo', h)['kind']
        got_all[h] = got
        if h <= LOOK:
            exp = 'normal' if h < SWITCH else got
        elif h < SWITCH:
            exp = old_kind(n.rpc('getblockhash', h - LOOK), h)
        else:
            seed = n.rpc('getblock', n.rpc('getblockhash', h - LOOK))
            exp = new_raw_kind(seed['modifier'], h) if seed['flags'] == 'proof-of-stake' else 'normal'
            if exp in CAPS:
                cap, per = CAPS[exp]
                if used.get((exp, h // per), 0) >= cap: exp = 'normal'
        if exp in CAPS:
            cap, per = CAPS[exp]
            used[(exp, h // per)] = used.get((exp, h // per), 0) + 1
        if h >= lo and exp != got: bad.append((h, exp, got))
    return bad, got_all


def audit(n, tip):
    total_reward = Decimal(0); burned = Decimal(0); bad = []
    for h in range(1, tip + 1):
        b = n.rpc('getblock', n.rpc('getblockhash', h), 3)
        outs = Decimal(0); ins = Decimal(0)
        for tx in b['tx']:
            for o in tx['vout']:
                v = Decimal(str(o['value'])); outs += v
                if o['scriptPubKey'].get('type') in ('nulldata', 'nonstandard') and v > 0: burned += v
            for i in tx['vin']:
                if 'prevout' in i: ins += Decimal(str(i['prevout']['value']))
        info = n.rpc('getthcblockinfo', h)
        r = Decimal(str(info['reward']))
        total_reward += r
        if outs - ins != r: bad.append((h, 'created', outs - ins, 'reward', r))
        if info['phase'] == 'staking' and r != REWARD[info['kind']]: bad.append((h, 'kind', info['kind'], r))
    return total_reward, burned, bad


def main():
    a, b = t.fresh(['A', 'B'])
    for n in (a, b): n.extra = [f'-thcjackpottest={SWITCH}', '-txindex']
    a.start(mock=int(time.time()))
    try:
        addr = t.base_chain(a, 600)
        bal = a.rpc('getbalance', wallet='w')
        t.log('spendable after 600 blocks', bal)
        # Random jackpots under the old draw make the balance vary per run; never fund past the point where staking
        # would start after the switch (start must stay below SWITCH - 20).
        while a.rpc('getbalance', wallet='w') < 13000 and a.height() < SWITCH - 20 - 505 - 20 - 50:
            a.rpc('generatetoaddress', 50, addr, 10_000_000)
        t.log('spendable now', a.rpc('getbalance', wallet='w'), 'height', a.height())
        v = a.rpc('createquantumvault')
        each = min(50, int(a.rpc('getbalance', wallet='w') / 260))
        for i in range(250):
            a.rpc('sendtoaddress', v['address'], each, wallet='w')
            if i % 20 == 19: a.rpc('generatetoaddress', 1, addr, 10_000_000)
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        start_h = a.height()
        t.log('staking from', start_h + 1, 'switch at', SWITCH)
        ok, n = t.stake_blocks(a, v['seed'], 235, timeout=3000)
        tip = a.height()
        t.log('staked', n, 'to', tip)
        t.check('X0 the chain crosses the switch with staked blocks on both sides', start_h < SWITCH - 20 and tip > SWITCH + 100, f'{start_h}..{tip}')

        bad, kinds_a = check_rules(a, 1, tip)
        js = {k: sum(1 for h, x in kinds_a.items() if x == k and h >= SWITCH) for k in ('lucky', 'wildcard', 'mega')}
        t.check('X1 old draw below the switch, new draw with caps from it', not bad, f'{len(bad)} differ {bad[:3]}; jackpots after switch {js}')

        total, burned, bad2 = audit(a, tip)
        t.check('X2 every block created exactly its reward, matching its kind', not bad2, f'{bad2[:3]}')
        us = a.rpc('gettxoutsetinfo', 'muhash')
        diff = Decimal(str(us['total_amount'])) - (total - burned)
        t.check('X3 coins in existence = all rewards minus burned', diff == 0, f"utxo {us['total_amount']} rewards {total} burned {burned} diff {diff}")

        # X4: reorg back across the switch
        fork = a.rpc('getblockhash', SWITCH - 3)
        best = a.rpc('getbestblockhash')
        best_time = a.tip_time()
        a.rpc('invalidateblock', fork)
        ok2, n2 = t.stake_blocks(a, v['seed'], 12, timeout=900)
        side_tip = a.height()
        bad3, _ = check_rules(a, SWITCH - 20, side_tip)
        tot2, bur2, bad4 = audit(a, side_tip)
        us2 = a.rpc('gettxoutsetinfo', 'muhash')
        t.check('X4a on the other branch the rules and supply still hold', not bad3 and not bad4 and Decimal(str(us2['total_amount'])) == tot2 - bur2,
                f'{side_tip} rules {bad3[:2]} audit {bad4[:2]}')
        t.set_mock([a], best_time + 60)   # a real clock only moves forward
        a.rpc('reconsiderblock', fork)
        t.walk([a], lambda: a.rpc('getbestblockhash') == best, timeout=120, ahead=60)
        _, kinds_back = check_rules(a, 1, tip)
        us3 = a.rpc('gettxoutsetinfo', 'muhash')
        t.check('X4b back on the original chain: same tip, kinds and coins', a.rpc('getbestblockhash') == best and kinds_back == kinds_a and us3['muhash'] == us['muhash'])

        # X5 restart
        tt = a.tip_time()
        a.stop(); a.start(mock=tt + 60)
        _, kinds_r = check_rules(a, 1, tip)
        t.check('X5 after a restart: same kinds and coin set', kinds_r == kinds_a and a.rpc('gettxoutsetinfo', 'muhash')['muhash'] == us['muhash'])

        # X6 fresh node syncs from scratch
        b.start(mock=tt + 60)
        b.connect(a)
        t.walk([a, b], lambda: b.height() == tip and b.rpc('getbestblockhash') == best, timeout=900, lead=a)
        same = b.height() == tip and b.rpc('gettxoutsetinfo', 'muhash')['muhash'] == us['muhash']
        kb = {h: b.rpc('getthcblockinfo', h)['kind'] for h in range(1, tip + 1)}
        t.check('X6 a node synced from scratch has the identical coin set and kinds', same and kb == kinds_a, f'B at {b.height()}')
    finally:
        a.stop(); b.stop()
    print(f"\n{sum(1 for r in t.RESULTS if r[1])}/{len(t.RESULTS)} passed", flush=True)


if __name__ == '__main__':
    main()
